// OCR page images with the macOS Vision framework (no external dependencies).
// Usage: ocr_vision page1.png page2.png ...  -> JSON array of pages on stdout.
// Coordinates are image pixels with a top-left origin; lines are sorted top-to-bottom, left-to-right.
import Foundation
import Vision
import CoreGraphics
import ImageIO

struct Line: Codable { let text: String; let conf: Float; let x: Double; let y: Double; let w: Double; let h: Double; let xs: [Double] }
struct Page: Codable { let file: String; let width: Int; let height: Int; let lines: [Line] }

var pages: [Page] = []
for path in CommandLine.arguments.dropFirst() {
    guard let src = CGImageSourceCreateWithURL(URL(fileURLWithPath: path) as CFURL, nil),
          let img = CGImageSourceCreateImageAtIndex(src, 0, nil) else {
        FileHandle.standardError.write("cannot read \(path)\n".data(using: .utf8)!); continue
    }
    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.recognitionLanguages = ["zh-Hant", "en"]
    request.usesLanguageCorrection = true
    let handler = VNImageRequestHandler(cgImage: img, options: [:])
    do { try handler.perform([request]) } catch {
        FileHandle.standardError.write("ocr failed \(path): \(error)\n".data(using: .utf8)!); continue
    }
    let W = Double(img.width), H = Double(img.height)
    var lines: [Line] = []
    for obs in request.results ?? [] {
        guard let c = obs.topCandidates(1).first else { continue }
        let b = obs.boundingBox
        // left edge of every UTF-16 unit (per-character boxes) so callers can split merged columns by gaps
        var xs: [Double] = []
        var idx = c.string.startIndex
        while idx < c.string.endIndex {
            let next = c.string.index(after: idx)
            if let r = try? c.boundingBox(for: idx..<next) {
                xs.append(r.boundingBox.minX * W)
            } else {
                xs.append(-1)
            }
            idx = next
        }
        lines.append(Line(text: c.string, conf: c.confidence, x: b.minX * W, y: (1 - b.maxY) * H, w: b.width * W, h: b.height * H, xs: xs))
    }
    lines.sort { abs($0.y - $1.y) > 4 ? $0.y < $1.y : $0.x < $1.x }
    pages.append(Page(file: path, width: img.width, height: img.height, lines: lines))
}
let data = try JSONEncoder().encode(pages)
FileHandle.standardOutput.write(data)
