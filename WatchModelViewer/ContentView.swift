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
        .task { store.refresh() }  // first launch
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
