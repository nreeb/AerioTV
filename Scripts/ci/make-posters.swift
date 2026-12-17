// CI only: plain labelled posters for the Top Shelf screenshots.
import AppKit

let titles = ["NIGHT\nSHIFT", "OPENED\nONLY", "LONG\nROAD", "HARBOR\nLIGHTS"]
let colors: [NSColor] = [.systemBlue, .systemRed, .systemGreen, .systemOrange]
try FileManager.default.createDirectory(atPath: "posters", withIntermediateDirectories: true)
for (i, title) in titles.enumerated() {
    let size = NSSize(width: 600, height: 900)
    let image = NSImage(size: size)
    image.lockFocus()
    colors[i].setFill()
    NSRect(origin: .zero, size: size).fill()
    title.draw(in: NSRect(x: 40, y: 250, width: 540, height: 300), withAttributes: [
        .font: NSFont.boldSystemFont(ofSize: 110), .foregroundColor: NSColor.white])
    image.unlockFocus()
    let rep = NSBitmapImageRep(data: image.tiffRepresentation!)!
    try rep.representation(using: .png, properties: [:])!
        .write(to: URL(fileURLWithPath: "posters/\(i + 1).png"))
}
