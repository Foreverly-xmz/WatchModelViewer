// WatchModel.swift
// The model file format the Mac script writes (".watchmodel.json") and the
// "latest.json" manifest. Both are plain JSON, decoded with Swift's Codable.

import Foundation

/// One 3D model, ready for SceneKit.
/// The Mac script (tools/publish_model.py) builds this from a Blockbench OBJ export.
struct WatchModel: Codable {
    let format: String          // always "watchmodel"
    let formatVersion: Int      // bump if the file layout ever changes
    let name: String

    /// x, y, z for every vertex, one after another: [x0, y0, z0, x1, y1, z1, ...]
    let positions: [Float]
    /// One normal (the direction a face points) per vertex, same layout as positions.
    let normals: [Float]
    /// u, v texture coordinate per vertex. (0, 0) is the TOP-left of the texture.
    let uvs: [Float]

    let materials: [Material]
    /// Each part is a list of triangles that share one material.
    let parts: [Part]

    struct Material: Codable {
        let name: String
        /// The texture as a base64-encoded PNG, or nil for a plain color.
        let texturePNG: String?
        /// RGBA, 0...1. Used when there is no texture.
        let color: [Float]?
    }

    struct Part: Codable {
        let material: Int       // index into `materials`
        let indices: [UInt32]   // three vertex indices per triangle
    }

    static let supportedFormatVersion = 1

    var vertexCount: Int { positions.count / 3 }

    /// Decodes and sanity-checks a model so a broken download can never crash the viewer.
    static func decode(from data: Data) throws -> WatchModel {
        let model = try JSONDecoder().decode(WatchModel.self, from: data)
        guard model.format == "watchmodel" else { throw ModelError.invalidFile("not a watch model file") }
        guard model.formatVersion <= supportedFormatVersion else {
            throw ModelError.invalidFile("made by a newer publish script; update the app")
        }
        let count = model.vertexCount
        guard count > 0,
              model.positions.count == count * 3,
              model.normals.count == count * 3,
              model.uvs.count == count * 2 else {
            throw ModelError.invalidFile("vertex lists do not match")
        }
        for part in model.parts {
            guard model.materials.indices.contains(part.material),
                  part.indices.count % 3 == 0,
                  part.indices.allSatisfy({ Int($0) < count }) else {
                throw ModelError.invalidFile("triangle list is damaged")
            }
        }
        return model
    }
}

/// latest.json: tells the watch which model is newest and where to download it.
struct Manifest: Codable, Equatable {
    let name: String
    /// Changes every time a different model is published (it is a hash of the file).
    let version: String
    /// Where the model file is. Usually relative to latest.json, e.g. "models/robot-1a2b.watchmodel.json".
    let url: String
    /// File size in bytes, used to check the download arrived complete.
    let size: Int?
    let publishedAt: String?
}

enum ModelError: LocalizedError {
    case invalidFile(String)
    case badResponse(Int)
    case sizeMismatch

    var errorDescription: String? {
        switch self {
        case .invalidFile(let why): return "The model file is invalid (\(why))."
        case .badResponse(let code): return "The server answered with error \(code)."
        case .sizeMismatch: return "The download was incomplete."
        }
    }
}
