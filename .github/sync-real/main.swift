import Foundation
// usage: tool <dir> <offset ms> <audio pid>; reads <dir>/list.csv (file,start,end), writes <dir>/out<ms>/segN.ts
let a = CommandLine.arguments, dir = a[1], ms = Int(a[2])!, pid = Int(a[3])!
let rows = try! String(contentsOfFile: dir + "/list.csv", encoding: .utf8).split(separator: "\n").map { $0.split(separator: ",").map(String.init) }
let data = rows.map { try! Data(contentsOf: URL(fileURLWithPath: dir + "/" + $0[0])) }
let start = rows.map { Double($0[1])! }, end = rows.map { Double($0[2])! }
let slots = rows.indices.map { AudioSyncShift.Slot(seq: $0, start: start[$0] - start[0], end: end[$0] - start[0], newSource: false) }
let out = dir + "/out\(ms)"
try? FileManager.default.createDirectory(atPath: out, withIntermediateDirectories: true)
var all = Data()
let t0 = Date()
var n = 0
for s in rows.indices where AudioSyncShift.isListable(s, slots: slots, offsetMs: ms) {
    let from = AudioSyncShift.sources(for: s, slots: slots, offsetMs: ms)
    all.append(AudioSyncShift.tsSegment(target: data[s], sources: from.map { data[$0] }, start: start[s],
                                        duration: end[s] - start[s], offsetMs: ms, audioPIDs: [pid]))
    n += 1
}
print("offset \(ms): \(n) of \(rows.count) segments, \(Int(Date().timeIntervalSince(t0) * 1000 / Double(max(1, n)))) ms each")
try! all.write(to: URL(fileURLWithPath: out + "/all.ts"))
