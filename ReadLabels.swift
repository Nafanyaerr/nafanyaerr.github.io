import Foundation
import Vision
import ImageIO

guard let src = CGImageSourceCreateWithURL(URL(fileURLWithPath: CommandLine.arguments[1]) as CFURL, nil),
      let image = CGImageSourceCreateImageAtIndex(src, 0, nil) else { exit(2) }
let req = VNRecognizeTextRequest()
req.recognitionLevel = .accurate
try VNImageRequestHandler(cgImage: image).perform([req])
let items: [[String: Any]] = (req.results ?? []).compactMap { item in
    guard let str = item.topCandidates(1).first?.string else { return nil }
    return ["text": str, "x": Double(image.width) * item.boundingBox.midX,
            "y": Double(image.height) * (1.0 - item.boundingBox.midY)]
}
let value = try JSONSerialization.data(withJSONObject: ["items": items, "labels": items.map { $0["text"]! }])
print(String(decoding: value, as: UTF8.self))
