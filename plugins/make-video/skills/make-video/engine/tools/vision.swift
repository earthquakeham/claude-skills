// macOS 내장 Vision 으로 그림을 읽는다 — 설치·과금 없음(맥 전용).
//
// 쓰는 법(컴파일은 lib.mjs 가 처음 한 번 해 둔다):
//   vision focus  <그림>            → {"x":0.5,"y":0.4,"w":..,"h":..,"by":"face|subject|center"}  초점(확대 중심)
//   vision cutout <그림> <출력.png>  → 배경을 지운 투명 PNG(피사체 오려내기 · macOS 14+)
//   vision boxes  <그림>...          → 그림마다 초점 상자 한 줄씩(영상 프레임 묶음용)
//   vision text   <그림>...          → 그림마다 화면 글 한 줄씩 {"n":글 덩이 수,"chars":글자 수,"area":글 면적 비율,"boxes":[{x,y,w,h,t}]}(참고 영상 분석용)
//   vision read   <그림>...          → text 와 같되 읽은 글(boxes[].s)도 준다 — 우리 완성본에 적은 글이 실제로 보이는지 볼 때만(참고 영상에는 쓰지 않는다)
// ★ 좌표는 0~1 비율, 원점은 왼쪽 위(웹과 같다). Vision 의 원점(왼쪽 아래)을 여기서 뒤집는다.
import Foundation
import Vision
import CoreImage
import AppKit

func load(_ path: String) -> CGImage? {
  guard let img = NSImage(contentsOfFile: path) else { return nil }
  var r = CGRect(origin: .zero, size: img.size)
  return img.cgImage(forProposedRect: &r, context: nil, hints: nil)
}
func flip(_ b: CGRect) -> CGRect { CGRect(x: b.minX, y: 1 - b.maxY, width: b.width, height: b.height) }
func json(_ d: [String: Any]) -> String {
  String(data: try! JSONSerialization.data(withJSONObject: d, options: [.sortedKeys]), encoding: .utf8)!
}

/// 얼굴이 있으면 얼굴들을 감싸는 상자, 없으면 «눈이 가는 곳»(주목 영역), 그것도 없으면 가운데
func focus(_ cg: CGImage) -> [String: Any] {
  let h = VNImageRequestHandler(cgImage: cg, options: [:])
  let faces = VNDetectFaceRectanglesRequest()
  let sal = VNGenerateAttentionBasedSaliencyImageRequest()
  try? h.perform([faces, sal])
  if let f = faces.results, !f.isEmpty {
    let u = f.map { $0.boundingBox }.reduce(f[0].boundingBox) { $0.union($1) }
    let b = flip(u)
    return ["x": b.midX, "y": b.midY, "w": b.width, "h": b.height, "by": "face", "count": f.count]
  }
  if let s = sal.results?.first?.salientObjects, !s.isEmpty {
    let u = s.map { $0.boundingBox }.reduce(s[0].boundingBox) { $0.union($1) }
    let b = flip(u)
    return ["x": b.midX, "y": b.midY, "w": b.width, "h": b.height, "by": "subject"]
  }
  return ["x": 0.5, "y": 0.5, "w": 1, "h": 1, "by": "center"]
}

func cutout(_ cg: CGImage, _ out: String) -> Bool {
  if #available(macOS 14.0, *) {
    let h = VNImageRequestHandler(cgImage: cg, options: [:])
    let req = VNGenerateForegroundInstanceMaskRequest()
    try? h.perform([req])
    guard let r = req.results?.first,
          let buf = try? r.generateMaskedImage(ofInstances: r.allInstances, from: h, croppedToInstancesExtent: false) else { return false }
    let ci = CIImage(cvPixelBuffer: buf)
    let ctx = CIContext()
    guard let png = ctx.pngRepresentation(of: ci, format: .RGBA8, colorSpace: CGColorSpace(name: CGColorSpace.sRGB)!) else { return false }
    return (try? png.write(to: URL(fileURLWithPath: out))) != nil
  }
  return false
}

/// 화면 글 — 위치·양만 본다(문구를 가져다 쓰지 않는다 · 모방 금지)
func text(_ cg: CGImage, read: Bool = false) -> [String: Any] {
  let h = VNImageRequestHandler(cgImage: cg, options: [:])
  let r = VNRecognizeTextRequest()
  r.recognitionLevel = read ? .accurate : .fast
  r.recognitionLanguages = ["ko-KR", "en-US", "ja-JP", "zh-Hans"]
  try? h.perform([r])
  var boxes: [[String: Any]] = []
  var chars = 0
  var area = 0.0
  for o in r.results ?? [] {
    guard let c = o.topCandidates(1).first else { continue }
    let b = flip(o.boundingBox)
    chars += c.string.count
    area += Double(b.width * b.height)
    var row: [String: Any] = ["x": b.minX, "y": b.minY, "w": b.width, "h": b.height, "t": c.string.count]
    if read { row["s"] = c.string }
    boxes.append(row)
  }
  return ["n": boxes.count, "chars": chars, "area": area, "boxes": boxes]
}

let a = CommandLine.arguments
guard a.count >= 3 else { FileHandle.standardError.write("쓰는 법: vision focus|cutout|boxes|text <그림> [출력]\n".data(using: .utf8)!); exit(1) }
switch a[1] {
case "focus":
  guard let cg = load(a[2]) else { exit(1) }
  print(json(focus(cg)))
case "boxes":
  for p in a.dropFirst(2) { if let cg = load(p) { print(json(focus(cg))) } else { print("{}") } }
case "text":
  for p in a.dropFirst(2) { if let cg = load(p) { print(json(text(cg))) } else { print("{}") } }
case "read":
  for p in a.dropFirst(2) { if let cg = load(p) { print(json(text(cg, read: true))) } else { print("{}") } }
case "cutout":
  guard a.count >= 4, let cg = load(a[2]) else { exit(1) }
  exit(cutout(cg, a[3]) ? 0 : 3)   // 3 = 이 맥에서는 못 한다(macOS 14 미만 등) — 실패가 아니라 «모름»
default:
  exit(1)
}
