import Foundation

/// Audio Sync for the normal player (AVPlayer over the TS remuxer).
///
/// A feed whose sound is off is off on every device, so the value belongs to
/// the channel: it is kept per channel on this device, as on Android. AVPlayer
/// has no audio delay of its own, so the remuxer moves the sound inside the
/// segments it hands to the player on this device. What is stored (the memory
/// ring, the Live Rewind window, the AirPlay copy) stays as it came in, so a
/// new value also applies to what was already received and needs no new request
/// to the server.
enum AudioSyncOffset {
    static let minMs = -3000
    static let maxMs = 3000
    static func clamp(_ ms: Int) -> Int { min(maxMs, max(minMs, ms)) }
}

/// The saved value per channel. Only values other than 0 are kept.
struct AudioSyncMemory {
    static let defaultsKey = "playback.audioSyncChannels"
    let defaults: UserDefaults

    init(_ defaults: UserDefaults = .standard) { self.defaults = defaults }

    func load(_ channelID: String) -> Int {
        let map = defaults.dictionary(forKey: Self.defaultsKey) as? [String: Int]
        return AudioSyncOffset.clamp(map?[channelID] ?? 0)
    }

    func save(_ ms: Int, channelID: String) {
        guard !channelID.isEmpty else { return }
        var map = (defaults.dictionary(forKey: Self.defaultsKey) as? [String: Int]) ?? [:]
        let value = AudioSyncOffset.clamp(ms)
        map[channelID] = value == 0 ? nil : value
        defaults.set(map, forKey: Self.defaultsKey)
    }
}

/// Builds the segment the player gets: the picture of one stored segment with
/// the sound that belongs to it once the offset is applied, taken whole from
/// the stored segments around it. Moving only the timestamps would leave the
/// sound for a picture up to 3 s away in another segment.
enum AudioSyncShift {
    /// Broadcasters send the sound up to about a second after the picture it
    /// goes with, so a stored segment holds the sound from up to a second
    /// before its first picture. The rebuilt segments keep that spacing, which
    /// also means an offset of 0 or later never needs a segment that has not
    /// arrived yet.
    static let lagSeconds = 1.0

    /// One stored segment on the playlist's timeline (0 = start of the tune).
    struct Slot {
        let seq: Int
        let start: Double
        let end: Double
        /// First segment of a new source: timestamps do not carry over it.
        let newSource: Bool
    }

    /// The stored segments that can hold sound for `seq`, oldest first. Always
    /// includes `seq` itself; stays inside one source.
    static func sources(for seq: Int, slots: [Slot], offsetMs: Int) -> [Int] {
        guard let i = slots.firstIndex(where: { $0.seq == seq }) else { return [seq] }
        let offset = Double(offsetMs) / 1000
        let from = slots[i].start - lagSeconds - offset - 0.5
        let to = slots[i].end - offset
        var low = i, high = i
        while low > 0, !slots[low].newSource, slots[low].start > from { low -= 1 }
        while high + 1 < slots.count, !slots[high + 1].newSource, slots[high + 1].start < to { high += 1 }
        return slots[low...high].map(\.seq)
    }

    /// May the playlist list `seq` yet? Sound moved earlier comes from later
    /// segments, which must have arrived. Sound moved later leaves the start
    /// of a tune without any, so those first segments are passed over.
    static func isListable(_ seq: Int, slots: [Slot], offsetMs: Int) -> Bool {
        guard let i = slots.firstIndex(where: { $0.seq == seq }) else { return false }
        return offsetMs == 0 || isListable(i, in: slots, offsetMs: offsetMs)
    }

    private static func isListable(_ i: Int, in slots: [Slot], offsetMs: Int) -> Bool {
        let offset = Double(offsetMs) / 1000
        if offset > 0 { return slots[i].start >= offset - 0.001 }
        let need = slots[i].end - offset
        if let last = slots.last, last.end >= need - 0.001 { return true }
        return slots[(i + 1)...].contains(where: \.newSource)
    }

    /// First and last segment the playlist may list, or nil when none.
    static func listable(_ slots: [Slot], offsetMs: Int) -> ClosedRange<Int>? {
        guard var low = slots.indices.first, var high = slots.indices.last else { return nil }
        if offsetMs != 0 {
            while low <= high, !isListable(low, in: slots, offsetMs: offsetMs) { low += 1 }
            while high >= low, !isListable(high, in: slots, offsetMs: offsetMs) { high -= 1 }
        }
        return low <= high ? slots[low].seq...slots[high].seq : nil
    }

    // MARK: MPEG-TS

    private static let wrap: Int64 = 1 << 33
    private static let packetSize = 188

    /// `sources`: the stored segments named by `sources(for:)`, oldest first.
    /// `start`: the first picture's timestamp of the target, in seconds.
    static func tsSegment(target: Data, sources: [Data], start: Double, duration: Double,
                          offsetMs: Int, audioPIDs: Set<Int>) -> Data {
        guard offsetMs != 0, !audioPIDs.isEmpty, duration > 0 else { return target }
        let startTicks = Int64((start * 90_000).rounded())
        let length = Int64((duration * 90_000).rounded())
        let lag = Int64(lagSeconds * 90_000)
        let offset = Int64(offsetMs) * 90

        var units: [(at: Int64, bytes: [UInt8])] = []
        for source in sources {
            let bytes = [UInt8](source)
            var open: [Int: Int] = [:]   // PID -> index in `units`
            var i = 0
            while i + packetSize <= bytes.count {
                defer { i += packetSize }
                let pid = Int(bytes[i + 1] & 0x1F) << 8 | Int(bytes[i + 2])
                guard audioPIDs.contains(pid) else { continue }
                if bytes[i + 1] & 0x40 != 0 {
                    open[pid] = nil
                    var packet = Array(bytes[i..<(i + packetSize)])
                    guard let pts = moveTimestamps(&packet, by: offset) else { continue }
                    let at = signed(pts - startTicks) + lag
                    guard at >= 0, at < length else { continue }
                    units.append((at, packet))
                    open[pid] = units.count - 1
                } else if let index = open[pid] {
                    units[index].bytes.append(contentsOf: bytes[i..<(i + packetSize)])
                }
            }
        }
        // Stable: packets of one PID keep their order, and so their counters.
        let ordered = units.enumerated().sorted { ($0.element.at, $0.offset) < ($1.element.at, $1.offset) }.map(\.element)

        let bytes = [UInt8](target)
        var rest: [Int] = []
        var i = 0
        while i + packetSize <= bytes.count {
            let pid = Int(bytes[i + 1] & 0x1F) << 8 | Int(bytes[i + 2])
            if !audioPIDs.contains(pid) { rest.append(i) }
            i += packetSize
        }
        var out = Data(capacity: target.count + ordered.reduce(0) { $0 + $1.bytes.count })
        var next = 0
        for (index, position) in rest.enumerated() {
            // The PAT and PMT lead every segment.
            while index >= 2, next < ordered.count,
                  Int64(index) * length >= ordered[next].at * Int64(rest.count) {
                out.append(contentsOf: ordered[next].bytes)
                next += 1
            }
            out.append(contentsOf: bytes[position..<(position + packetSize)])
        }
        while next < ordered.count { out.append(contentsOf: ordered[next].bytes); next += 1 }
        return out
    }

    private static func signed(_ ticks: Int64) -> Int64 {
        let r = ((ticks % wrap) + wrap) % wrap
        return r >= wrap / 2 ? r - wrap : r
    }

    /// Moves the PTS (and DTS) in a PES start packet. Returns the new PTS, or
    /// nil when the packet carries none.
    static func moveTimestamps(_ p: inout [UInt8], by offset: Int64) -> Int64? {
        let control = (p[3] >> 4) & 3
        guard control == 1 || control == 3 else { return nil }
        let base = control == 1 ? 4 : 5 + Int(p[4])
        guard base + 14 <= p.count, p[base] == 0, p[base + 1] == 0, p[base + 2] == 1,
              p[base + 7] & 0x80 != 0 else { return nil }
        let pts = ((readTicks(p, base + 9) + offset) % wrap + wrap) % wrap
        writeTicks(&p, base + 9, pts)
        if p[base + 7] & 0x40 != 0, base + 19 <= p.count {
            writeTicks(&p, base + 14, ((readTicks(p, base + 14) + offset) % wrap + wrap) % wrap)
        }
        return pts
    }

    private static func readTicks(_ p: [UInt8], _ i: Int) -> Int64 {
        Int64((p[i] >> 1) & 7) << 30 | Int64(p[i + 1]) << 22 | Int64(p[i + 2] >> 1) << 15
            | Int64(p[i + 3]) << 7 | Int64(p[i + 4] >> 1)
    }

    private static func writeTicks(_ p: inout [UInt8], _ i: Int, _ t: Int64) {
        p[i] = (p[i] & 0xF1) | UInt8((t >> 30) & 7) << 1
        p[i + 1] = UInt8((t >> 22) & 0xFF)
        p[i + 2] = UInt8((t >> 15) & 0x7F) << 1 | 1
        p[i + 3] = UInt8((t >> 7) & 0xFF)
        p[i + 4] = UInt8(t & 0x7F) << 1 | 1
    }

    // MARK: fMP4 (the HEVC arm)

    private struct AudioSample { var at: Int64; let duration: Int; let bytes: ArraySlice<UInt8> }

    private struct Fragment {
        let mfhd: ArraySlice<UInt8>
        let videoStart: Int64
        let videoTraf: ArraySlice<UInt8>
        /// Offset of the video run's data offset inside `videoTraf`.
        let videoDataOffsetAt: Int
        let videoBytes: ArraySlice<UInt8>
        var audio: [AudioSample] = []
    }

    /// Same as `tsSegment`, for the fragments `LiveFMP4Remuxer` writes: one
    /// `moof` with a video run (track 1) and an audio run (track 2), then the
    /// `mdat` with the two in that order. Anything else goes out unchanged.
    static func fmp4Segment(target: Data, sources: [Data], duration: Double, offsetMs: Int) -> Data {
        guard offsetMs != 0, duration > 0, let base = parse([UInt8](target)) else { return target }
        let length = Int64((duration * 90_000).rounded())
        let from = base.videoStart - Int64(lagSeconds * 90_000)
        let offset = Int64(offsetMs) * 90
        var picked: [AudioSample] = []
        for source in sources {
            guard let fragment = parse([UInt8](source)) else { continue }
            for var sample in fragment.audio {
                sample.at += offset
                if sample.at >= max(0, from), sample.at < from + length { picked.append(sample) }
            }
        }
        picked.sort { $0.at < $1.at }

        var audioTraf: [UInt8] = []
        if let first = picked.first {
            var run = u32(picked.count) + u32(0)
            for (i, s) in picked.enumerated() {
                var ticks = s.duration
                if i + 1 < picked.count {
                    let gap = Int(picked[i + 1].at - s.at)
                    if gap > 0, gap <= s.duration * 8 { ticks = gap }
                }
                run += u32(ticks) + u32(s.bytes.count)
            }
            var parts: [UInt8] = box("tfhd", [0, 2, 0, 0] + u32(2))
            parts += box("tfdt", [1, 0, 0, 0] + u32(Int(first.at >> 32)) + u32(Int(first.at & 0xFFFF_FFFF)))
            parts += box("trun", [0, 0, 3, 1] + run)
            audioTraf = box("traf", parts)
        }
        var videoTraf = Array(base.videoTraf)
        let moofSize = 8 + base.mfhd.count + videoTraf.count + audioTraf.count
        videoTraf.replaceSubrange(base.videoDataOffsetAt..<(base.videoDataOffsetAt + 4), with: u32(moofSize + 8))
        if !audioTraf.isEmpty {
            // traf header 8, tfhd 16, tfdt 20, trun header 12, sample count 4.
            let at = 60
            audioTraf.replaceSubrange(at..<(at + 4), with: u32(moofSize + 8 + base.videoBytes.count))
        }
        let mdat = 8 + base.videoBytes.count + picked.reduce(0) { $0 + $1.bytes.count }
        var out = Data(capacity: moofSize + mdat)
        out.append(contentsOf: u32(moofSize) + Array("moof".utf8))
        out.append(contentsOf: base.mfhd)
        out.append(contentsOf: videoTraf)
        out.append(contentsOf: audioTraf)
        out.append(contentsOf: u32(mdat) + Array("mdat".utf8))
        out.append(contentsOf: base.videoBytes)
        for s in picked { out.append(contentsOf: s.bytes) }
        return out
    }

    private static func parse(_ b: [UInt8]) -> Fragment? {
        let top = boxes(b, 0..<b.count)
        guard let moof = top.first(where: { $0.type == "moof" }),
              let mdat = top.first(where: { $0.type == "mdat" }) else { return nil }
        let inner = boxes(b, moof.body)
        guard let mfhd = inner.first(where: { $0.type == "mfhd" }) else { return nil }
        var result: Fragment?
        for traf in inner where traf.type == "traf" {
            let parts = boxes(b, traf.body)
            guard let tfhd = parts.first(where: { $0.type == "tfhd" }), tfhd.body.count >= 8,
                  let tfdt = parts.first(where: { $0.type == "tfdt" }), tfdt.body.count >= 12, b[tfdt.body.lowerBound] == 1,
                  let trun = parts.first(where: { $0.type == "trun" }), trun.body.count >= 12 else { return nil }
            let track = read32(b, tfhd.body.lowerBound + 4)
            let start = Int64(read32(b, tfdt.body.lowerBound + 4)) << 32 | Int64(read32(b, tfdt.body.lowerBound + 8))
            let count = read32(b, trun.body.lowerBound + 4)
            let dataAt = moof.whole.lowerBound + read32(b, trun.body.lowerBound + 8)
            let entry = track == 1 ? 16 : 8
            guard trun.body.count == 12 + count * entry, dataAt >= mdat.body.lowerBound else { return nil }
            var entries: [(duration: Int, size: Int)] = []
            entries.reserveCapacity(count)
            for i in 0..<count {
                let at = trun.body.lowerBound + 12 + i * entry
                entries.append((read32(b, at), read32(b, at + 4)))
            }
            guard dataAt + entries.reduce(0, { $0 + $1.size }) <= mdat.body.upperBound else { return nil }
            if track == 1 {
                let total = entries.reduce(0) { $0 + $1.size }
                result = Fragment(mfhd: b[mfhd.whole], videoStart: start, videoTraf: b[traf.whole],
                                  videoDataOffsetAt: trun.body.lowerBound + 8 - traf.whole.lowerBound,
                                  videoBytes: b[dataAt..<(dataAt + total)])
            } else if track == 2 {
                var at = start, data = dataAt
                for e in entries {
                    result?.audio.append(AudioSample(at: at, duration: e.duration, bytes: b[data..<(data + e.size)]))
                    at += Int64(e.duration)
                    data += e.size
                }
            }
        }
        return result
    }

    private static func boxes(_ b: [UInt8], _ range: Range<Int>) -> [(type: String, whole: Range<Int>, body: Range<Int>)] {
        var out: [(type: String, whole: Range<Int>, body: Range<Int>)] = []
        var i = range.lowerBound
        while i + 8 <= range.upperBound {
            let size = read32(b, i)
            guard size >= 8, i + size <= range.upperBound else { break }
            out.append((String(decoding: b[(i + 4)..<(i + 8)], as: UTF8.self), i..<(i + size), (i + 8)..<(i + size)))
            i += size
        }
        return out
    }

    private static func box(_ type: String, _ body: [UInt8]) -> [UInt8] {
        u32(8 + body.count) + Array(type.utf8) + body
    }

    private static func read32(_ b: [UInt8], _ i: Int) -> Int {
        Int(b[i]) << 24 | Int(b[i + 1]) << 16 | Int(b[i + 2]) << 8 | Int(b[i + 3])
    }

    private static func u32(_ v: Int) -> [UInt8] {
        let u = UInt32(truncatingIfNeeded: v)
        return [UInt8(u >> 24), UInt8((u >> 16) & 0xFF), UInt8((u >> 8) & 0xFF), UInt8(u & 0xFF)]
    }
}
