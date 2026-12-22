// ModelStore.swift
// Decides which model to show, and keeps it up to date:
//   1. Show the model cached on the watch (or the bundled sample) right away.
//   2. Download latest.json. If its version differs from the cached one,
//      download the new model, check it, save it, and show it.
//   3. If anything fails, keep showing what we have and display a short message.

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
        Task { await checkForUpdate() }
    }

    private func loadCachedOrSample() {
        if let data = try? Data(contentsOf: cachedModelURL),
           let model = try? WatchModel.decode(from: data) {
            current = LoadedModel(model: model, version: cachedManifest()?.version ?? "cached")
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

    private func checkForUpdate() async {
        defer { isChecking = false }

        do {
            let manifest = try await fetchManifest()

            // Same version as the one on the watch: nothing to download.
            if manifest.version == cachedManifest()?.version {
                errorMessage = nil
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

            current = LoadedModel(model: model, version: manifest.version)
            errorMessage = nil
        } catch {
            errorMessage = Self.friendlyMessage(for: error, haveModel: current != nil)
        }
    }

    private func fetchManifest() async throws -> Manifest {
        // The "?t=" part makes GitHub's cache hand us a fresh copy.
        var components = URLComponents(url: Config.manifestURL, resolvingAgainstBaseURL: false)!
        components.queryItems = [URLQueryItem(name: "t", value: String(Int(Date().timeIntervalSince1970)))]
        let data = try await download(components.url!)
        return try JSONDecoder().decode(Manifest.self, from: data)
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
