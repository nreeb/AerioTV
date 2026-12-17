// Draws a 1280x720 blackout slate: make-slate.swift OUT.png GRAY "line" "line"...
import AppKit

let args = CommandLine.arguments
let size = NSSize(width: 1280, height: 720)
let gray = CGFloat(Double(args[2]) ?? 0.15)
let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: 1280, pixelsHigh: 720,
                           bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
                           colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)
NSColor(red: gray, green: gray, blue: gray + 0.1, alpha: 1).setFill()
NSRect(origin: .zero, size: size).fill()
var y: CGFloat = 420
for line in args.dropFirst(3) {
    let text = NSAttributedString(string: line, attributes: [
        .font: NSFont.boldSystemFont(ofSize: 54), .foregroundColor: NSColor.white,
    ])
    text.draw(at: NSPoint(x: (size.width - text.size().width) / 2, y: y))
    y -= 90
}
try rep.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: args[1]))
