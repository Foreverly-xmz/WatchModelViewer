// ModelScene.swift
// Turns a WatchModel into a SceneKit scene and owns the "handles" the viewer moves:
//
//   scene root
//   ├── camera  (with a light attached, so the side you look at is always lit)
//   ├── ambient light (soft fill, so nothing is ever pitch black)
//   └── tiltNode     <- rotated up/down by vertical drags   (x axis)
//       └── spinNode <- rotated around by horizontal drags   (y axis)
//           └── modelNode (centered and scaled so the model fits in a sphere of radius 1)
//
// Because the model is always scaled to radius 1, the camera numbers below work for
// any model, tiny or huge.

import SceneKit
import UIKit
import simd

final class ModelScene {
    let scene = SCNScene()
    let cameraNode = SCNNode()
    private let tiltNode = SCNNode()
    private let spinNode = SCNNode()

    // MARK: Zoom limits (distance from the camera to the model's center)
    // The model fits inside a sphere of radius 1, and the camera's near clipping
    // plane is 0.05, so 1.25 is as close as we go without cutting into the model.
    static let minDistance: Float = 1.25
    static let maxDistance: Float = 7.0
    /// Distance at which a radius-1 sphere just fills the screen width (see fitDistance).
    static let fitDistance: Float = {
        let halfFOV = Float(fieldOfViewDegrees / 2) * .pi / 180
        return 1.0 / sin(halfFOV) * 1.02
    }()
    private static let fieldOfViewDegrees: CGFloat = 45

    // MARK: Current rotation (radians)
    private(set) var spin: Float = -.pi / 6     // start turned a bit, so it looks 3D
    private(set) var tilt: Float = .pi / 10     // and looking slightly down on it
    private let maxTilt: Float = .pi / 2         // straight above / straight below

    init(model: WatchModel) {
        scene.background.contents = UIColor.black

        // Camera: 45° field of view measured across the (narrow) width of the watch.
        let camera = SCNCamera()
        camera.fieldOfView = Self.fieldOfViewDegrees
        camera.projectionDirection = .horizontal
        camera.zNear = 0.05
        camera.zFar = 50
        cameraNode.camera = camera
        cameraNode.position = SCNVector3(0, 0, Self.fitDistance)
        scene.rootNode.addChildNode(cameraNode)

        // Light from the camera's direction: whatever side faces you is lit, and side
        // faces come out a bit darker, which keeps blocky shapes readable.
        let key = SCNLight()
        key.type = .directional
        key.intensity = 650
        let keyNode = SCNNode()
        keyNode.light = key
        keyNode.eulerAngles = SCNVector3(-0.35, -0.25, 0)  // from slightly above and left
        cameraNode.addChildNode(keyNode)

        let ambient = SCNLight()
        ambient.type = .ambient
        ambient.intensity = 450
        let ambientNode = SCNNode()
        ambientNode.light = ambient
        scene.rootNode.addChildNode(ambientNode)

        // Model hierarchy.
        scene.rootNode.addChildNode(tiltNode)
        tiltNode.addChildNode(spinNode)
        let modelNode = SCNNode(geometry: Self.makeGeometry(from: model))
        Self.centerAndFit(modelNode, model: model)
        spinNode.addChildNode(modelNode)

        applyRotation()
    }

    // MARK: Interaction

    /// Rotate by a drag. `dx`/`dy` are in radians.
    func rotate(dx: Float, dy: Float, animated: Bool = false) {
        spin = remainder(spin + dx, 2 * .pi)   // keep it in -180°...180°
        tilt = min(max(tilt + dy, -maxTilt), maxTilt)
        if animated {
            // A short glide that slows down, so a flick feels natural.
            animateRotation(duration: 0.45)
        } else {
            // Follow the finger exactly, with no delay.
            tiltNode.removeAllActions()
            spinNode.removeAllActions()
            SCNTransaction.begin()
            SCNTransaction.animationDuration = 0
            applyRotation()
            SCNTransaction.commit()
        }
    }

    /// Move the camera closer or further. `distance` is clamped to the zoom limits.
    func setDistance(_ distance: Float) {
        SCNTransaction.begin()
        SCNTransaction.animationDuration = 0
        cameraNode.position.z = min(max(distance, Self.minDistance), Self.maxDistance)
        SCNTransaction.commit()
    }

    /// Back to the starting angle (zoom is reset by the view).
    func resetRotation() {
        spin = -.pi / 6
        tilt = .pi / 10
        animateRotation(duration: 0.35)
    }

    private func animateRotation(duration: TimeInterval) {
        // SceneKit may report angles wrapped into -180°...180°, so take the shortest way
        // round. (The view limits a flick to well under half a turn.)
        let tiltAction = SCNAction.rotateTo(x: CGFloat(tilt), y: 0, z: 0, duration: duration,
                                            usesShortestUnitArc: true)
        let spinAction = SCNAction.rotateTo(x: 0, y: CGFloat(spin), z: 0, duration: duration,
                                            usesShortestUnitArc: true)
        tiltAction.timingMode = .easeOut
        spinAction.timingMode = .easeOut
        tiltNode.removeAllActions()
        spinNode.removeAllActions()
        tiltNode.runAction(tiltAction)
        spinNode.runAction(spinAction)
    }

    private func applyRotation() {
        tiltNode.eulerAngles = SCNVector3(tilt, 0, 0)
        spinNode.eulerAngles = SCNVector3(0, spin, 0)
    }

    // MARK: Building geometry

    private static func makeGeometry(from model: WatchModel) -> SCNGeometry {
        let count = model.vertexCount
        let sources = [
            floatSource(model.positions, semantic: .vertex, components: 3, count: count),
            floatSource(model.normals, semantic: .normal, components: 3, count: count),
            floatSource(model.uvs, semantic: .texcoord, components: 2, count: count),
        ]
        let elements = model.parts.map { part -> SCNGeometryElement in
            let data = part.indices.withUnsafeBufferPointer { Data(buffer: $0) }
            return SCNGeometryElement(data: data, primitiveType: .triangles,
                                      primitiveCount: part.indices.count / 3,
                                      bytesPerIndex: MemoryLayout<UInt32>.size)
        }
        let geometry = SCNGeometry(sources: sources, elements: elements)
        // SceneKit uses materials[i] for elements[i].
        geometry.materials = model.parts.map { makeMaterial(model.materials[$0.material]) }
        return geometry
    }

    private static func floatSource(_ values: [Float], semantic: SCNGeometrySource.Semantic,
                                    components: Int, count: Int) -> SCNGeometrySource {
        let data = values.withUnsafeBufferPointer { Data(buffer: $0) }
        let stride = MemoryLayout<Float>.size * components
        return SCNGeometrySource(data: data, semantic: semantic, vectorCount: count,
                                 usesFloatComponents: true, componentsPerVector: components,
                                 bytesPerComponent: MemoryLayout<Float>.size,
                                 dataOffset: 0, dataStride: stride)
    }

    private static func makeMaterial(_ info: WatchModel.Material) -> SCNMaterial {
        let material = SCNMaterial()
        material.lightingModel = .lambert   // simple, matte, cheap: right for pixel art
        material.isDoubleSided = true       // Blockbench often uses flat one-sided planes

        if let base64 = info.texturePNG,
           let data = Data(base64Encoded: base64),
           let image = UIImage(data: data) {
            material.diffuse.contents = image
            // THE pixel-art setting: pick the nearest texel instead of blending, and
            // skip mipmaps, so textures stay crisp at every zoom level.
            material.diffuse.magnificationFilter = .nearest
            material.diffuse.minificationFilter = .nearest
            material.diffuse.mipFilter = .none
            material.diffuse.wrapS = .clamp
            material.diffuse.wrapT = .clamp
        } else {
            let c = info.color ?? [1, 1, 1, 1]
            material.diffuse.contents = UIColor(red: CGFloat(c[0]), green: CGFloat(c[1]),
                                                blue: CGFloat(c[2]), alpha: CGFloat(c.count > 3 ? c[3] : 1))
        }
        return material
    }

    /// Moves the model so its center is at the origin and scales it so the
    /// furthest vertex is exactly 1 unit away. That is the "auto-center, auto-fit".
    private static func centerAndFit(_ node: SCNNode, model: WatchModel) {
        let p = model.positions
        var minV = SIMD3<Float>(repeating: .greatestFiniteMagnitude)
        var maxV = SIMD3<Float>(repeating: -.greatestFiniteMagnitude)
        for i in Swift.stride(from: 0, to: p.count, by: 3) {
            let v = SIMD3(p[i], p[i + 1], p[i + 2])
            minV = simd_min(minV, v)
            maxV = simd_max(maxV, v)
        }
        let center = (minV + maxV) / 2
        var radius: Float = 0
        for i in Swift.stride(from: 0, to: p.count, by: 3) {
            radius = max(radius, simd_length(SIMD3(p[i], p[i + 1], p[i + 2]) - center))
        }
        let scale = radius > 0 ? 1 / radius : 1
        node.scale = SCNVector3(scale, scale, scale)
        node.position = SCNVector3(-center.x * scale, -center.y * scale, -center.z * scale)
    }
}
