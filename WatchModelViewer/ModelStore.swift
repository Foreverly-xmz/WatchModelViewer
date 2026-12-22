// ModelStore.swift
// Decides which model to show, and keeps it up to date:
//   1. Show the model cached on the watch (or the bundled sample) right away.
//   2. Download latest.json. If its version differs from the cached one,
//      download the new model, check it, save it, and show it.
//   3. If anything fails, keep showing what we have and display a short message.
//   4. While the app is on screen, quietly repeat step 2 every few seconds, so a
//      newly published model appears without reopening the app.

import Foundation
import SwiftUI

/// A model plus the version it came from. The version is used as the view's
/// identity, so the 3D scene is rebuilt only when the model really changes.
struct LoadedModel {
    let model: WatchModel
    let version: String
}

@MainActor
final class ModelStore: ObservableObject {
    @Published private(set) var current: LoadedModel?
    @Published private(set) var isChecking = false
    @Published var errorMessage: String?
    /// True once we have looked in the cache, so the UI can tell "loading" from "empty".
    @Published private(set) var didLoadCache = false
    /// Name of a model that just arrived; the UI shows it briefly ("New: Librarian hat").
    @Published var justArrived: String?

    /// The GitHub commit (a save point with its own ID) we last finished checking.
    /// While the newest commit is still this one, there is nothing to download.
    private var checkedCommit: String?
    /// The version currently on screen, kept in memory so polling doesn't read the disk.
    private var shownVersion: String?
    private var pollTask: Task<Void, Never>?

    // MARK: Cache location
    // Files live in the app's private Application Support folder on the watch.
    // watchOS keeps them between launches; they are deleted only if the app is removed.

    private let cacheDir: URL = {
        let base = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        return base.appendingPathComponent("Models", isDirectory: true)
    }()
    private var cachedModelURL: URL { cacheDir.appendingPathComponent("current.watchmodel.json") }
    private var cachedManifestURL: URL { cacheDir.appendingPathComponent("manifest.json") }

    private let session: URLSession = {
        let config = URLSessionConfiguration.default
        config.requestCachePolicy = .reloadIgnoringLocalCacheData  // always ask the server
        config.timeoutIntervalForRequest = Config.requestTimeout
        config.waitsForConnectivity = false                        // fail fast when offline
        return URLSession(configuration: config)
    }()

    // MARK: Startup

    /// Called when the app opens or comes back to the screen.
    func refresh() {
        if !didLoadCache {
            loadCachedOrSample()
            didLoadCache = true
        }
        guard !isChecking else { return }  // one check at a time
        isChecking = true
        Task { await checkForUpdate(quiet: false) }
    }

    /// Keep checking every `Config.pollInterval` seconds while the app is on screen.
    /// These checks are "quiet": no spinner, and no error message every few seconds.
    func startPolling() {
        guard pollTask == nil else { return }
        pollTask = Task { [weak self] in
            while !Task.isCancelled {
                try? await Task.sleep(for: .seconds(Config.pollInterval))
                guard let self, !Task.isCancelled else { return }
                if !self.isChecking {
                    self.isChecking = true
                    await self.checkForUpdate(quiet: true)
                }
            }
        }
    }

    /// Stop checking when the app leaves the screen (saves battery).
    func stopPolling() {
        pollTask?.cancel()
        pollTask = nil
    }

    private func loadCachedOrSample() {
        if let data = try? Data(contentsOf: cachedModelURL),
           let model = try? WatchModel.decode(from: data) {
            let version = cachedManifest()?.version ?? "cached"
            current = LoadedModel(model: model, version: version)
            shownVersion = version
            return
        }
        if Config.useBundledSampleAsFallback,
           let url = Bundle.main.url(forResource: "SampleModel.watchmodel", withExtension: "json"),
           let data = try? Data(contentsOf: url),
           let model = try? WatchModel.decode(from: data) {
            current = LoadedModel(model: model, version: "bundled-sample")
        }
    }

    private func cachedManifest() -> Manifest? {
        guard let data = try? Data(contentsOf: cachedManifestURL) else { return nil }
        return try? JSONDecoder().decode(Manifest.self, from: data)
    }

    // MARK: Update check

    private func checkForUpdate(quiet: Bool) async {
        defer { isChecking = false }

        do {
            // nil means nothing was pushed to GitHub since the last check.
            guard let latest = try await fetchLatest() else {
                if !quiet { errorMessage = nil }
                return
            }
            let manifest = latest.manifest

            // Same version as the one on the watch: nothing to download.
            if manifest.version == shownVersion {
                checkedCommit = latest.commit
                if !quiet { errorMessage = nil }
                return
            }

            let modelURL = URL(string: manifest.url, relativeTo: latest.source)!.absoluteURL
            let data = try await download(modelURL)
            if let expected = manifest.size, expected != data.count { throw ModelError.sizeMismatch }
            let model = try WatchModel.decode(from: data)  // never cache a broken file

            // Save the model first, then the manifest. If the watch dies in between,
            // the next launch just downloads again.
            try FileManager.default.createDirectory(at: cacheDir, withIntermediateDirectories: true)
            try data.write(to: cachedModelURL, options: .atomic)
            try JSONEncoder().encode(manifest).write(to: cachedManifestURL, options: .atomic)

            let isUpdate = current != nil  // something was already on screen
            current = LoadedModel(model: model, version: manifest.version)
            shownVersion = manifest.version
            // Only now, after everything worked. If a step above fails, the next check retries it.
            checkedCommit = latest.commit
            errorMessage = nil
            if isUpdate { justArrived = manifest.name }
        } catch {
            // A quiet background check stays quiet; the next one will try again.
            if !quiet {
                errorMessage = Self.friendlyMessage(for: error, haveModel: current != nil)
            }
        }
    }

    /// latest.json, plus where it came from.
    private struct Latest {
        let manifest: Manifest
        let source: URL       // model links in the manifest are relative to this
        let commit: String?   // nil when it came from the backup address
    }

    /// Gets latest.json. Returns nil if nothing was pushed since the last check.
    private func fetchLatest() async throws -> Latest? {
        // 1. Ask for the newest commit ID, then read latest.json from exactly that commit.
        do {
            let commit = try await newestCommit()
            if commit == checkedCommit { return nil }
            let source = Config.manifestURL(atCommit: commit)
            let data = try await download(source)
            let manifest = try JSONDecoder().decode(Manifest.self, from: data)
            return Latest(manifest: manifest, source: source, commit: commit)
        } catch let error as URLError {
            throw error  // offline or timed out: the backup would fail too
        } catch {
            // Unexpected answer: use the backup below.
        }

        // 2. Backup: the plain address. It can be up to 5 minutes old, so ignore it if
        //    it is older than the model we already have.
        let data = try await download(Config.manifestURL)
        let manifest = try JSONDecoder().decode(Manifest.self, from: data)
        if let have = cachedManifest()?.publishedAt, let new = manifest.publishedAt, new < have {
            return nil
        }
        return Latest(manifest: manifest, source: Config.manifestURL, commit: nil)
    }

    /// The ID of the newest commit on the main branch.
    /// GitHub answers with a few lines of text; the one we want looks like
    ///   003d<40-character commit ID> refs/heads/main
    private func newestCommit() async throws -> String {
        let data = try await download(Config.branchListURL)
        let text = String(decoding: data, as: UTF8.self)
        guard let end = text.range(of: " refs/heads/main")?.lowerBound else {
            throw ModelError.invalidFile("GitHub did not list the main branch")
        }
        let commit = String(text[..<end].suffix(40))
        guard commit.count == 40, commit.allSatisfy(\.isHexDigit) else {
            throw ModelError.invalidFile("GitHub sent an unreadable commit ID")
        }
        return commit
    }

    private func download(_ url: URL) async throws -> Data {
        let (data, response) = try await session.data(from: url)
        if let http = response as? HTTPURLResponse, !(200..<300).contains(http.statusCode) {
            throw ModelError.badResponse(http.statusCode)
        }
        return data
    }

    private static func friendlyMessage(for error: Error, haveModel: Bool) -> String {
        let suffix = haveModel ? " Showing the saved model." : ""
        if let urlError = error as? URLError {
            switch urlError.code {
            case .notConnectedToInternet, .networkConnectionLost, .timedOut, .cannotFindHost, .cannotConnectToHost:
                return "Offline." + suffix
            default:
                return "Download failed." + suffix
            }
        }
        if case ModelError.badResponse(404) = error {
            return "Nothing published yet." + suffix
        }
        return (error as? LocalizedError)?.errorDescription.map { $0 + suffix } ?? "Update failed." + suffix
    }
}
