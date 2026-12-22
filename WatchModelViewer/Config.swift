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

    /// The same latest.json, read through GitHub's API instead of raw.githubusercontent.com.
    ///
    /// Why: raw.githubusercontent.com is cached for up to 5 minutes (and ignores "?t=" tricks),
    /// so a freshly published model could take 5 minutes to show up. The API is up to date
    /// within a second or two, but without a login GitHub allows only about 60 API questions an
    /// hour (tested: even "no change" answers count). So the app asks the API at most once every
    /// `apiInterval` seconds and checks the raw file in between. If the API ever refuses, the app
    /// uses `manifestURL` until the limit resets.
    static let manifestAPIURL = URL(string:
        "https://api.github.com/repos/Foreverly-xmz/WatchModelViewer/contents/published/latest.json?ref=main")!

    /// While the app is on screen, check for a new model this often (seconds).
    /// Each check is a tiny request; a new model downloads only when the version changes.
    static let pollInterval: TimeInterval = 3

    /// Ask GitHub's API (the always-fresh source) at most this often (seconds).
    /// 65 s keeps the watch under GitHub's 60-an-hour limit, so a new model shows up within about a minute.
    static let apiInterval: TimeInterval = 65

    /// Shown when nothing has been downloaded yet, so Phase 1 works with no internet.
    /// Set to false to see the "no model yet" screen instead.
    static let useBundledSampleAsFallback = true

    /// Give up on a slow connection after this many seconds and keep showing the cached model.
    static let requestTimeout: TimeInterval = 10
}
