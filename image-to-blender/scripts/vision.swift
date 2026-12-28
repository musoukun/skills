// 画像から顔の点・頭の向き・切り抜きを取る (macOS の Vision)。使い方: vision <切り抜きの出力フォルダ> a.png b.png …
// 1 行に 1 点「画像 部位 番号 x y」(px, 左上が原点)。向きは「画像 pose 0 yaw pitch roll」(度)
import Vision
import AppKit
import CoreImage
let out = CommandLine.arguments[1]
func save(_ b: CVPixelBuffer, _ w: Int, _ h: Int, _ to: String) {
    var im = CIImage(cvPixelBuffer: b); im = im.transformed(by: CGAffineTransform(scaleX: CGFloat(w) / im.extent.width, y: CGFloat(h) / im.extent.height))
    let c = CIContext(); try? c.writePNGRepresentation(of: im, to: URL(fileURLWithPath: to), format: .L8, colorSpace: CGColorSpace(name: CGColorSpace.linearGray)!)
}
for path in CommandLine.arguments.dropFirst(2) {
    guard let im = NSImage(contentsOfFile: path), let cg = im.cgImage(forProposedRect: nil, context: nil, hints: nil) else { print("ERR 読めない", path); continue }
    let name = (path as NSString).lastPathComponent, mask = out + "/mask_" + name, size = CGSize(width: cg.width, height: cg.height)
    let rq = VNDetectFaceLandmarksRequest(), rr = VNDetectFaceRectanglesRequest(); let hd = VNImageRequestHandler(cgImage: cg); try? hd.perform([rq, rr])
    let face = (rq.results ?? []).max(by: { $0.boundingBox.width < $1.boundingBox.width })
    if let f = face, let l = f.landmarks {
        let parts: [(String, VNFaceLandmarkRegion2D?)] = [("contour", l.faceContour), ("eyeL", l.leftEye), ("eyeR", l.rightEye), ("browL", l.leftEyebrow), ("browR", l.rightEyebrow), ("nose", l.nose), ("crest", l.noseCrest), ("lipsO", l.outerLips), ("lipsI", l.innerLips), ("pupL", l.leftPupil), ("pupR", l.rightPupil)]
        for (n, r) in parts { for (i, p) in (r?.pointsInImage(imageSize: size) ?? []).enumerated() { print(name, n, i, p.x, size.height - p.y) } }
        let p = (rr.results ?? []).max(by: { $0.boundingBox.width < $1.boundingBox.width }) ?? f, d = { (v: NSNumber?) in (v?.doubleValue ?? 0) * 180 / Double.pi }
        print(name, "pose", 0, d(p.yaw), d(p.pitch), d(p.roll))
        let s = VNGeneratePersonSegmentationRequest(); s.qualityLevel = .accurate; s.outputPixelFormat = kCVPixelFormatType_OneComponent8; try? hd.perform([s])
        if let b = s.results?.first?.pixelBuffer { save(b, cg.width, cg.height, mask) }
    } else {
        print("ERR 顔なし", path)
        let s = VNGenerateForegroundInstanceMaskRequest(); try? hd.perform([s])
        if let r = s.results?.first, let b = try? r.generateScaledMaskForImage(forInstances: r.allInstances, from: hd) { save(b, cg.width, cg.height, mask) }
    }
}
