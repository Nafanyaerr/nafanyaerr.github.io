import AppKit
import CoreGraphics
import ImageIO
import Vision
import Foundation

guard CommandLine.arguments.count == 2,
      let src = CGImageSourceCreateWithURL(URL(fileURLWithPath: CommandLine.arguments[1]) as CFURL, nil),
      let image = CGImageSourceCreateImageAtIndex(src, 0, nil) else { exit(2) }
let ocr = VNRecognizeTextRequest()
ocr.recognitionLevel = .accurate
try VNImageRequestHandler(cgImage: image, options: [:]).perform([ocr])
let labels = ocr.results?.compactMap { $0.topCandidates(1).first?.string } ?? []
let stride = image.width * 4
var pixels = [UInt8](repeating: 0, count: stride * image.height)
let flags = CGImageAlphaInfo.noneSkipLast.rawValue | CGBitmapInfo.byteOrder32Big.rawValue
let cyan = pixels.withUnsafeMutableBytes { memory -> Int in
    let ctx = CGContext(data: memory.baseAddress, width: image.width, height: image.height, bitsPerComponent: 8, bytesPerRow: stride, space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: flags)!
    ctx.draw(image, in: CGRect(x: 0, y: 0, width: image.width, height: image.height))
    let buf=memory.bindMemory(to: UInt8.self)
    var sum=0
    for i in 0..<(image.width*image.height) {
        let k=i*4
        if abs(Int(buf[k])-72)<5 && abs(Int(buf[k+1])-175)<5 && abs(Int(buf[k+2])-192)<5 { sum += 1 }
    }
    return sum
}
let json = try JSONSerialization.data(withJSONObject: ["labels":labels,"cyan":cyan,"width":image.width,"height":image.height])
print(String(decoding:json,as:UTF8.self))
