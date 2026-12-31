import Foundation

// Top-level variables in main.swift belong to the main actor, so whatever
// touches them has to as well.
var failures = 0
@MainActor func check(_ ok: Bool, _ name: String) {
    if !ok { failures += 1; print("FAIL: \(name)") }
}

// MARK: The saved value

let suite = "audio-sync-tests-\(ProcessInfo.processInfo.processIdentifier)"
let defaults = UserDefaults(suiteName: suite)!
defaults.removePersistentDomain(forName: suite)
let memory = AudioSyncMemory(defaults)
check(memory.load("a") == 0, "a channel without a value is at 0")
memory.save(1500, channelID: "a")
memory.save(-200, channelID: "b")
check(memory.load("a") == 1500 && memory.load("b") == -200, "each channel keeps its own value")
check(AudioSyncMemory(defaults).load("a") == 1500, "the value is still there for the next launch")
memory.save(9000, channelID: "a")
memory.save(-9000, channelID: "b")
check(memory.load("a") == 3000 && memory.load("b") == -3000, "values stop at 3000 ms either way")
memory.save(0, channelID: "a")
check((defaults.dictionary(forKey: AudioSyncMemory.defaultsKey) as? [String: Int]) == ["b": -3000],
      "back at 0 the entry is removed")
memory.save(100, channelID: "")
check(memory.load("") == 0, "no channel, nothing saved")
defaults.removePersistentDomain(forName: suite)

// MARK: Which segments

typealias Slot = AudioSyncShift.Slot
let slots = (0..<8).map { Slot(seq: $0, start: Double($0) * 2.5, end: Double($0 + 1) * 2.5, newSource: false) }
check(AudioSyncShift.sources(for: 5, slots: slots, offsetMs: 0).contains(5), "a segment is one of its own sources")
check(AudioSyncShift.sources(for: 5, slots: slots, offsetMs: 100).last == 5, "sound moved later needs no later segment")
check(AudioSyncShift.sources(for: 5, slots: slots, offsetMs: 3000).first == 3, "3 s later reaches back")
check(AudioSyncShift.sources(for: 5, slots: slots, offsetMs: -3000).last == 7, "3 s earlier reaches ahead")
check(AudioSyncShift.sources(for: 9, slots: slots, offsetMs: 100) == [9], "an unknown segment stands alone")

let twoSources = slots.map { Slot(seq: $0.seq, start: $0.start, end: $0.end, newSource: $0.seq == 5) }
check(AudioSyncShift.sources(for: 5, slots: twoSources, offsetMs: 3000).first == 5, "never back over a new source")
check(AudioSyncShift.sources(for: 4, slots: twoSources, offsetMs: -3000).last == 4, "never ahead over a new source")

func listed(_ ms: Int, _ s: [Slot]) -> [Int] { s.map(\.seq).filter { AudioSyncShift.isListable($0, slots: s, offsetMs: ms) } }
check(listed(0, slots) == Array(0..<8), "at 0 every segment is listed")
check(listed(3000, slots) == Array(2..<8), "3 s later: the start of the tune without sound is passed over, the edge stays")
check(listed(-3000, slots) == Array(0..<6), "3 s earlier: the edge waits for the sound")
check(listed(-100, slots) == Array(0..<7), "0.1 s earlier: one segment back")
check(listed(-3000, twoSources) == [0, 1, 2, 3, 4, 5], "the end of an old source is listed, its sound is complete")

for ms in [0, 100, -100, 3000, -3000] {
    check(AudioSyncShift.listable(slots, offsetMs: ms).map(Array.init) == listed(ms, slots), "\(ms) ms: first to last is the same list")
}
check(AudioSyncShift.listable([], offsetMs: 100) == nil && AudioSyncShift.listable([slots[0]], offsetMs: 3000) == nil, "nothing to list yet")

// MARK: MPEG-TS

let videoPID = 256, audioPID = 257
func ticksBytes(_ prefix: UInt8, _ t: Int64) -> [UInt8] {
    [prefix << 4 | UInt8((t >> 30) & 7) << 1 | 1, UInt8((t >> 22) & 255), UInt8((t >> 15) & 127) << 1 | 1,
     UInt8((t >> 7) & 255), UInt8(t & 127) << 1 | 1]
}
/// One packet; `tag` marks the payload so it can be recognized afterwards.
func packet(_ pid: Int, _ counter: Int, pts: Int64? = nil, dts: Int64? = nil, tag: UInt8) -> [UInt8] {
    var p: [UInt8] = [0x47, UInt8(pid >> 8) | (pts == nil ? 0 : 0x40), UInt8(pid & 255), 0x10 | UInt8(counter & 15)]
    if let pts {
        p += [0, 0, 1, pid == videoPID ? 0xE0 : 0xBD, 0, 0, 0x80, dts == nil ? 0x80 : 0xC0, dts == nil ? 5 : 10]
        p += ticksBytes(dts == nil ? 2 : 3, pts)
        if let dts { p += ticksBytes(1, dts) }
    }
    return p + Array(repeating: tag, count: 188 - p.count)
}
func pts(_ p: ArraySlice<UInt8>) -> Int64 {
    let b = Array(p)
    return Int64((b[13] >> 1) & 7) << 30 | Int64(b[14]) << 22 | Int64(b[15] >> 1) << 15 | Int64(b[16]) << 7 | Int64(b[17] >> 1)
}

/// A stream cut into 2.5 s segments: pictures every 0.1 s, sound every 0.1 s
/// in two packets, the sound arriving `lag` seconds after its picture.
func stream(from first: Int64, segments: Int, lag: Double) -> [Data] {
    var out: [Data] = []
    var vc = 0, ac = 0
    for s in 0..<segments {
        var d = packet(0, 0, tag: 0xAA) + packet(4096, 0, tag: 0xBB)
        for i in 0..<25 {
            let n = Int64(s * 25 + i)
            let at = (first + n * 9000) % (1 << 33)
            d += packet(videoPID, vc, pts: at, tag: 1); vc += 1
            let sound = first + n * 9000 - Int64((lag * 90_000).rounded())
            if sound >= first {
                d += packet(audioPID, ac, pts: sound % (1 << 33), tag: UInt8(((sound - first) / 9000) % 200)); ac += 1
                d += packet(audioPID, ac, tag: UInt8(((sound - first) / 9000) % 200)); ac += 1
            }
        }
        out.append(Data(d))
    }
    return out
}
func packets(_ d: Data) -> [ArraySlice<UInt8>] {
    let b = [UInt8](d)
    return stride(from: 0, to: b.count, by: 188).map { b[$0..<($0 + 188)] }
}
func pid(_ p: ArraySlice<UInt8>) -> Int { Int(p[p.startIndex + 1] & 0x1F) << 8 | Int(p[p.startIndex + 2]) }

for (name, first) in [("plain clock", Int64(900_000)), ("clock that wraps", Int64(1 << 33) - 9 * 90_000)] {
    for lag in [0.0, 0.7] {
        let source = stream(from: first, segments: 8, lag: lag)
        for ms in [100, -100, 1500, -1500, 3000, -3000] {
            let label = "\(name), lag \(lag), \(ms) ms"
            var heard: [(at: Int64, tag: UInt8)] = []
            var lastCounter: Int?
            for s in 2..<6 where AudioSyncShift.isListable(s, slots: slots, offsetMs: ms) {
                let from = AudioSyncShift.sources(for: s, slots: slots, offsetMs: ms)
                let startTicks = (first + Int64(s) * 225_000) % (1 << 33)
                let made = AudioSyncShift.tsSegment(target: source[s], sources: from.map { source[$0] },
                                                    start: Double(startTicks) / 90_000, duration: 2.5,
                                                    offsetMs: ms, audioPIDs: [audioPID])
                let all = packets(made)
                check(made.count % 188 == 0 && all.allSatisfy { $0.first == 0x47 }, "\(label): whole packets")
                check(pid(all[0]) == 0 && pid(all[1]) == 4096, "\(label): PAT and PMT lead")
                check(all.filter { pid($0) != audioPID }.flatMap { $0 }
                        == packets(source[s]).filter { pid($0) != audioPID }.flatMap { $0 }, "\(label): the picture is untouched")
                let sound = all.filter { pid($0) == audioPID }
                for p in sound {
                    let counter = Int(p[p.startIndex + 3] & 15)
                    if let last = lastCounter { check(counter == (last + 1) & 15, "\(label): no sound packet lost or doubled") }
                    lastCounter = counter
                    if p[p.startIndex + 1] & 0x40 != 0 {
                        let at = pts(p)
                        heard.append((at, p.last!))
                        var rel = (at - startTicks) % (1 << 33)
                        if rel < -(1 << 32) { rel += 1 << 33 } else if rel > 1 << 32 { rel -= 1 << 33 }
                        check(rel >= -90_000 && rel < 135_000, "\(label): the sound sits with its picture")
                    }
                }
            }
            check(heard.count >= 90, "\(label): sound throughout (\(heard.count))")
            for h in heard {
                let source = ((Int64(h.tag) * 9000 + first + Int64(ms) * 90) % (1 << 33) + (1 << 33)) % (1 << 33)
                check(h.at == source, "\(label): moved by exactly the offset")
            }
        }
        check(AudioSyncShift.tsSegment(target: source[3], sources: [source[3]], start: 0, duration: 2.5,
                                       offsetMs: 0, audioPIDs: [audioPID]) == source[3], "at 0 the bytes are the same")
    }
}

var both = packet(audioPID, 0, pts: 90_000, dts: 88_000, tag: 0)
check(AudioSyncShift.moveTimestamps(&both, by: 9000) == 99_000, "PTS moved")
check(Array(both[18..<23]) == ticksBytes(1, 97_000), "DTS moves with it")
var none = packet(audioPID, 0, tag: 0)
check(AudioSyncShift.moveTimestamps(&none, by: 9000) == nil, "a packet without a time is left alone")

// MARK: fMP4

func u32(_ v: Int) -> [UInt8] { [UInt8(v >> 24 & 255), UInt8(v >> 16 & 255), UInt8(v >> 8 & 255), UInt8(v & 255)] }
func box(_ type: String, _ body: [UInt8]) -> [UInt8] { u32(8 + body.count) + Array(type.utf8) + body }
/// The layout `LiveFMP4Remuxer` writes: 25 pictures and 25 sounds of 0.1 s.
func fragment(_ n: Int, audio: Bool = true) -> Data {
    let start = n * 225_000
    func traf(_ track: Int, _ offset: Int) -> [UInt8] {
        var run = u32(25) + u32(offset)
        for _ in 0..<25 { run += track == 1 ? u32(9000) + u32(40) + u32(0) + u32(0) : u32(9000) + u32(10) }
        return box("traf", box("tfhd", [0, 2, 0, 0] + u32(track)) + box("tfdt", [1, 0, 0, 0] + u32(0) + u32(start))
            + box("trun", (track == 1 ? [1, 0, 15, 1] : [0, 0, 3, 1]) + run))
    }
    func moof(_ v: Int, _ a: Int) -> [UInt8] {
        box("moof", box("mfhd", [0, 0, 0, 0] + u32(n + 1)) + traf(1, v) + (audio ? traf(2, a) : []))
    }
    let size = moof(0, 0).count
    var media = [UInt8](repeating: 1, count: 1000)
    if audio { for i in 0..<25 { media += [UInt8](repeating: UInt8(n * 25 + i), count: 10) } }
    return Data(moof(size + 8, size + 8 + 1000) + box("mdat", media))
}
func r32(_ b: [UInt8], _ i: Int) -> Int { Int(b[i]) << 24 | Int(b[i + 1]) << 16 | Int(b[i + 2]) << 8 | Int(b[i + 3]) }
func find(_ b: [UInt8], _ type: String, after: Int = 0) -> Int? {
    let t = Array(type.utf8)
    return (after..<(b.count - 4)).first { Array(b[$0..<($0 + 4)]) == t }
}
let fragments = (0..<8).map { fragment($0) }
for ms in [100, -100, 3000, -3000] {
    var expected: Int?
    for s in 2..<6 where AudioSyncShift.isListable(s, slots: slots, offsetMs: ms) {
        let from = AudioSyncShift.sources(for: s, slots: slots, offsetMs: ms)
        let b = [UInt8](AudioSyncShift.fmp4Segment(target: fragments[s], sources: from.map { fragments[$0] },
                                                   duration: 2.5, offsetMs: ms))
        let moofSize = r32(b, 0), mdat = moofSize + 4
        check(Array(b[mdat..<(mdat + 4)]) == Array("mdat".utf8) && r32(b, moofSize) == b.count - moofSize, "fMP4 \(ms): sizes add up")
        let videoRun = find(b, "trun")!, audioTraf = find(b, "traf", after: videoRun)!, audioRun = find(b, "trun", after: videoRun + 4)!
        check(r32(b, videoRun + 12) == moofSize + 8, "fMP4 \(ms): the picture's data offset")
        let count = r32(b, audioRun + 8), data = r32(b, audioRun + 12)
        check(data == moofSize + 8 + 1000 && data + count * 10 == b.count, "fMP4 \(ms): the sound's data offset")
        let at = r32(b, find(b, "tfdt", after: audioTraf)! + 12)
        check(at == Int(b[data]) * 9000 + ms * 90, "fMP4 \(ms): moved by exactly the offset")
        check(count == 25, "fMP4 \(ms): as much sound as picture")
        if let expected { check(Int(b[data]) == expected, "fMP4 \(ms): the sound runs on without a gap") }
        expected = Int(b[data]) + count
    }
}
check(AudioSyncShift.fmp4Segment(target: fragments[3], sources: [fragments[3]], duration: 2.5, offsetMs: 0) == fragments[3],
      "fMP4: at 0 the bytes are the same")
let silent = fragment(3, audio: false)
check(AudioSyncShift.fmp4Segment(target: silent, sources: [silent], duration: 2.5, offsetMs: 500) == silent, "fMP4: no sound, nothing to do")
check(AudioSyncShift.fmp4Segment(target: Data([1, 2, 3]), sources: [], duration: 2.5, offsetMs: 500) == Data([1, 2, 3]),
      "fMP4: anything else goes out unchanged")

if failures == 0 { print("ALL TESTS PASSED") } else { print("\(failures) FAILED"); exit(1) }
