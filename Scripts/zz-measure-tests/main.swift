import Foundation
import SwiftData

// CI-only measurement: bytes one stored program takes, and the text it carries.
let words = ["news", "live", "the", "tonight", "season", "match", "world", "report", "movie", "kitchen"]
func text(_ n: Int, _ seed: Int) -> String {
    var s = ""; var i = seed
    while s.utf8.count < n { s += words[i % words.count] + " "; i = i &* 31 &+ 7; if i < 0 { i = -i } }
    return String(s.prefix(n))
}
for (label, title, desc, poster) in [("short", 16, 0, 0), ("typical", 24, 160, 0), ("art", 28, 260, 80)] {
    let dir = FileManager.default.temporaryDirectory.appendingPathComponent("epg-\(label)-\(UUID().uuidString)")
    try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
    let rows = 100_000
    let server = UUID().uuidString
    var textBytes = 0
    do {
        let container = try ModelContainer(for: EPGProgram.self,
            configurations: ModelConfiguration(url: dir.appendingPathComponent("epg.store")))
        for chunk in 0..<50 {
            let ctx = ModelContext(container)
            ctx.autosaveEnabled = false
            for i in 0..<(rows / 50) {
                let n = chunk * (rows / 50) + i
                let p = EPGProgram(channelID: String(10_000 + n % 2000), title: text(title, n),
                                   description: text(desc, n + 1),
                                   startTime: Date(timeIntervalSince1970: 1_800_000_000 + Double(n % 48) * 1800),
                                   endTime: Date(timeIntervalSince1970: 1_800_001_800 + Double(n % 48) * 1800),
                                   posterURL: text(poster, n + 2), serverID: server, programID: n)
                textBytes += p.serverID.utf8.count * 5 + p.channelID.utf8.count * 3 + p.title.utf8.count
                    + p.programDescription.utf8.count + p.posterURL.utf8.count
                ctx.insert(p)
            }
            try ctx.save()
        }
    }
    let files = try FileManager.default.contentsOfDirectory(at: dir, includingPropertiesForKeys: [.fileSizeKey])
    let sizes = files.map { ($0.lastPathComponent, (try? $0.resourceValues(forKeys: [.fileSizeKey]).fileSize) ?? 0) }
    let total = sizes.reduce(0) { $0 + $1.1 }
    print("MEASURE \(label): avgText=\(textBytes / rows) bytesPerRow=\(total / rows) files=\(sizes)")
}
