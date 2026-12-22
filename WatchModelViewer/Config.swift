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

    /// Shown when nothing has been downloaded yet, so Phase 1 works with no internet.
    /// Set to false to see the "no model yet" screen instead.
    static let useBundledSampleAsFallback = true

    /// Give up on a slow connection after this many seconds and keep showing the cached model.
    static let requestTimeout: TimeInterval = 20
}
