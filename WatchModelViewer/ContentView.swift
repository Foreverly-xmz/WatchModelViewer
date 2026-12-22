// ContentView.swift
// Picks what to show: the 3D model, a "loading" spinner, or a friendly empty screen.
// A tiny spinner and a short message float on top while checking for updates.

import SwiftUI

struct ContentView: View {
    @EnvironmentObject private var store: ModelStore

    var body: some View {
        ZStack {
            if let loaded = store.current {
                ModelViewer(model: loaded.model)
                    // A new version gets a brand-new viewer; the same version keeps
                    // the current one (and your rotation/zoom).
                    .id(loaded.version)
            } else if store.isChecking || !store.didLoadCache {
                ProgressView("Loading model…")
            } else {
                EmptyStateView(message: store.errorMessage)
            }
        }
        .overlay(alignment: .bottom) { statusBadge }
        .overlay(alignment: .top) { arrivalBanner }
        .task {  // first launch
            store.refresh()
            store.startPolling()
        }
    }

    /// Small status line at the bottom: spinner while checking, text if it failed.
    @ViewBuilder
    private var statusBadge: some View {
        if store.current != nil {
            if store.isChecking {
                ProgressView()
                    .controlSize(.mini)
                    .padding(.bottom, 2)
            } else if let message = store.errorMessage {
                Text(message)
                    .font(.system(size: 10))
                    .multilineTextAlignment(.center)
                    .padding(.horizontal, 8)
                    .padding(.vertical, 3)
                    .background(.ultraThinMaterial, in: Capsule())
                    .padding(.bottom, 0)
                    .onTapGesture { store.errorMessage = nil }  // tap to dismiss
                    // Hide the message by itself after 4 seconds so it doesn't cover
                    // the model. A new message restarts the timer.
                    .task(id: message) {
                        try? await Task.sleep(for: .seconds(4))
                        if !Task.isCancelled { store.errorMessage = nil }
                    }
            }
        }
    }
}

extension ContentView {
    /// "New: Librarian hat" at the top for 2 seconds when a new model arrives.
    @ViewBuilder
    fileprivate var arrivalBanner: some View {
        if let name = store.justArrived {
            Text("New: \(name)")
                .font(.system(size: 11, weight: .semibold))
                .padding(.horizontal, 8)
                .padding(.vertical, 3)
                .background(.green.opacity(0.85), in: Capsule())
                .transition(.opacity)
                .task(id: name) {
                    try? await Task.sleep(for: .seconds(2))
                    if !Task.isCancelled { store.justArrived = nil }
                }
        }
    }
}

private struct EmptyStateView: View {
    @EnvironmentObject private var store: ModelStore
    let message: String?

    var body: some View {
        VStack(spacing: 8) {
            Image(systemName: "cube.transparent")
                .font(.system(size: 34))
                .foregroundStyle(.secondary)
            Text("No model yet")
                .font(.headline)
            Text(message ?? "Publish one from your Mac, then open this app again.")
                .font(.footnote)
                .foregroundStyle(.secondary)
                .multilineTextAlignment(.center)
            Button("Try again") { store.refresh() }
        }
        .padding()
    }
}
