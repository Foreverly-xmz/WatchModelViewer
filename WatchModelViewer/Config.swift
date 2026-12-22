// Config.swift
// The one setting you may need to change: where the watch looks for new models.

import Foundation

enum Config {
    /// The manifest the Mac publish script updates.
    ///
    /// This points at the `published/latest.json` file inside a PUBLIC GitHub repo
    /// called "WatchModelViewer" on the GitHub account "Foreverly-xmz".
    /// If you name the repo something else, change it here:
    ///   https://raw.githubusercontent.com/<github user>/<repo name>/main/published/latest.json
    ///
    /// No password or token is needed because the repo is public.
    static let manifestURL = URL(string:
        "https://raw.githubusercontent.com/Foreverly-xmz/WatchModelViewer/main/published/latest.json")!

    /// GitHub's list of branches and their newest commit IDs. This is what `git` itself asks
    /// for before a pull, so it is always up to date and only about 400 bytes.
    ///
    /// Why not just read `manifestURL`? That address can be up to 5 minutes old. And GitHub's
    /// API allows only 60 questions an hour without a login. So the app asks here "is there a
    /// new commit?", and if so reads latest.json from that exact commit, which is never old.
    static let branchListURL = URL(string:
        "https://github.com/Foreverly-xmz/WatchModelViewer.git/info/refs?service=git-upload-pack")!

    /// latest.json exactly as it was in one commit.
    static func manifestURL(atCommit commit: String) -> URL {
        URL(string: "https://raw.githubusercontent.com/Foreverly-xmz/WatchModelViewer/\(commit)/published/latest.json")!
    }

    /// While the app is on screen, check for a new model this often (seconds).
    /// Each check is a tiny request; a new model downloads only when the version changes.
    static let pollInterval: TimeInterval = 5

    /// Shown when nothing has been downloaded yet, so Phase 1 works with no internet.
    /// Set to false to see the "no model yet" screen instead.
    static let useBundledSampleAsFallback = true

    /// Give up on a slow connection after this many seconds and keep showing the cached model.
    static let requestTimeout: TimeInterval = 10
}
