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

    /// ETag from GitHub's API for latest.json. Sending it back lets GitHub answer
    /// "304 Not Modified" (no body, and free) when nothing changed.
    private var manifestETag: String?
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
            // nil means GitHub said "nothing changed since last time".
            guard let manifest = try await fetchManifest() else {
                if !quiet { errorMessage = nil }
                return
            }

            // Same version as the one on the watch: nothing to download.
            if manifest.version == shownVersion {
                if !quiet { errorMessage = nil }
                return
            }

            let modelURL = URL(string: manifest.url, relativeTo: Config.manifestURL)!.absoluteURL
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
            errorMessage = nil
            if isUpdate { justArrived = manifest.name }
        } catch {
            // A quiet background check stays quiet; the next one will try again.
            if !quiet {
                errorMessage = Self.friendlyMessage(for: error, haveModel: current != nil)
            }
        }
    }

    /// When we last asked GitHub's API. Without a login GitHub allows about 60 API
    /// questions an hour (even "nothing changed" answers count), so we ask the API at
    /// most once every `Config.apiInterval` seconds and use the raw file in between.
    private var lastAPICheck: Date = .distantPast
    /// If GitHub says we've used up the hourly limit, don't ask the API again until this time.
    private var apiBlockedUntil: Date = .distantPast
    /// publishedAt of the newest manifest seen, so an old copy never replaces a newer model.
    private var newestPublishedAt: String?

    /// Gets latest.json. Returns nil if it hasn't changed (or is older than what we have).
    private func fetchManifest() async throws -> Manifest? {
        let now = Date()
        if now >= apiBlockedUntil, now.timeIntervalSince(lastAPICheck) >= Config.apiInterval {
            lastAPICheck = now
            // 1. GitHub's API: always up to date.
            var request = URLRequest(url: Config.manifestAPIURL)
            request.setValue("application/vnd.github.raw+json", forHTTPHeaderField: "Accept")
            if let etag = manifestETag { request.setValue(etag, forHTTPHeaderField: "If-None-Match") }
            do {
                let (data, response) = try await session.data(for: request)
                if let http = response as? HTTPURLResponse {
                    noteRateLimit(http)
                    if http.statusCode == 304 { return nil }
                    if (200..<300).contains(http.statusCode) {
                        let manifest = try JSONDecoder().decode(Manifest.self, from: data)
                        manifestETag = http.value(forHTTPHeaderField: "ETag")
                        return accept(manifest)
                    }
                }
                // Any other answer (for example the hourly limit): fall through to plan B.
            } catch let error as URLError {
                throw error  // offline or timed out: plan B would fail too
            } catch {
                // Unexpected reply from the API: try plan B.
            }
        }

        // 2. Plan B: the raw file. Can be up to 5 minutes old, but has no hourly limit.
        let data = try await download(Config.manifestURL)
        return accept(try JSONDecoder().decode(Manifest.self, from: data))
    }

    /// Ignore a manifest that is older than one we've already seen (the raw file can lag).
    private func accept(_ manifest: Manifest) -> Manifest? {
        if let seen = newestPublishedAt, let new = manifest.publishedAt, new < seen { return nil }
        if let new = manifest.publishedAt { newestPublishedAt = new }
        return manifest
    }

    /// If GitHub says the hourly limit is (nearly) used up, pause API checks until it resets.
    private func noteRateLimit(_ http: HTTPURLResponse) {
        let remaining = http.value(forHTTPHeaderField: "X-RateLimit-Remaining").flatMap(Int.init)
        let limited = http.statusCode == 403 || http.statusCode == 429 || (remaining ?? 99) <= 2
        guard limited else { return }
        if let reset = http.value(forHTTPHeaderField: "X-RateLimit-Reset").flatMap(TimeInterval.init) {
            apiBlockedUntil = Date(timeIntervalSince1970: reset)
        } else {
            apiBlockedUntil = Date().addingTimeInterval(15 * 60)
        }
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
