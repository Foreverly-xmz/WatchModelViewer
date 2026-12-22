// ModelViewer.swift
// The full-screen 3D view.
//   • Drag with one finger: rotate (left/right spins it, up/down tilts it).
//   • Turn the Digital Crown: zoom in and out.
//   • Double-tap: reset the angle and zoom.

import SceneKit
import SwiftUI

struct ModelViewer: View {
    // @State keeps the same scene alive while SwiftUI redraws this view.
    @State private var modelScene: ModelScene
    /// Crown position, 0 = zoomed all the way out, 1 = all the way in.
    @State private var zoom: Double = ModelViewer.startZoom
    /// Finger position at the previous drag update, to work out how far it moved.
    @State private var lastDrag: CGSize = .zero

    /// How many radians the model turns per point of finger movement.
    /// The 40mm screen is about 162 points wide, so one full swipe ≈ half a turn.
    private let dragSensitivity: Float = 0.02

    init(model: WatchModel) {
        _modelScene = State(initialValue: ModelScene(model: model))
    }

    var body: some View {
        SceneView(
            scene: modelScene.scene,
            pointOfView: modelScene.cameraNode,
            options: [],                           // our own gestures, not SceneKit's
            preferredFramesPerSecond: 60,
            antialiasingMode: .multisampling4X     // smooth edges; cheap for low-poly models
        )
        .ignoresSafeArea()
        // A clear layer on top catches touches reliably on every watchOS version.
        // (Future circle/markup tool: draw it in another overlay here.)
        .overlay {
            Color.clear
                .contentShape(Rectangle())
                .gesture(rotateGesture)
                .onTapGesture(count: 2, perform: reset)
        }
        // The Digital Crown needs a focusable view to send its turns to.
        .focusable()
        .focusEffectDisabled()
        .digitalCrownRotation($zoom, from: 0, through: 1, sensitivity: .medium,
                              isContinuous: false, isHapticFeedbackEnabled: true)
        .onChange(of: zoom) { _, newValue in
            modelScene.setDistance(Self.distance(forZoom: newValue))
        }
    }

    private var rotateGesture: some Gesture {
        DragGesture(minimumDistance: 2)
            .onChanged { value in
                let dx = Float(value.translation.width - lastDrag.width)
                let dy = Float(value.translation.height - lastDrag.height)
                lastDrag = value.translation
                modelScene.rotate(dx: dx * dragSensitivity, dy: dy * dragSensitivity)
            }
            .onEnded { value in
                lastDrag = .zero
                // Keep turning a little after a quick flick, then ease to a stop.
                let maxGlide: Float = .pi / 2
                let gx = Float(value.predictedEndTranslation.width - value.translation.width) * dragSensitivity * 0.35
                let gy = Float(value.predictedEndTranslation.height - value.translation.height) * dragSensitivity * 0.35
                modelScene.rotate(dx: min(max(gx, -maxGlide), maxGlide),
                                  dy: min(max(gy, -maxGlide), maxGlide),
                                  animated: true)
            }
    }

    private func reset() {
        modelScene.resetRotation()
        zoom = Self.startZoom
    }

    // MARK: Zoom math
    // The crown value (0...1) is mapped to camera distance on a curve, so each click
    // of the crown zooms by the same percentage. That feels even at both ends.

    static func distance(forZoom t: Double) -> Float {
        let far = Double(ModelScene.maxDistance), near = Double(ModelScene.minDistance)
        return Float(far * pow(near / far, t))
    }

    /// The crown position that puts the camera at "model just fills the screen".
    static let startZoom: Double = {
        let far = Double(ModelScene.maxDistance), near = Double(ModelScene.minDistance)
        return log(Double(ModelScene.fitDistance) / far) / log(near / far)
    }()
}
