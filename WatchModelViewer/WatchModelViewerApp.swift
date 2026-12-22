// WatchModelViewerApp.swift
// App entry point. Every time the app comes to the screen it checks for a newer
// model. It only downloads when the published version actually changed.

import SwiftUI

@main
struct WatchModelViewerApp: App {
    @StateObject private var store = ModelStore()
    @Environment(\.scenePhase) private var scenePhase

    var body: some Scene {
        WindowGroup {
            ContentView()
                .environmentObject(store)
        }
        .onChange(of: scenePhase) { _, phase in
            if phase == .active { store.refresh() }
        }
    }
}
