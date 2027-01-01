import Foundation

// MARK: - Blackout check, the pure rules
//
// A channel can carry several feeds, and one of them may show a "not
// available in your region" slate while another has the game. The server
// cannot tell: a slate is a healthy stream. These rules decide which picture
// is a blackout and walk the other feeds. Foundation only, so
// Scripts/blackout-tests compiles this file as it ships. Parity with the
// Android app's core/playback/blackout.

/// A small grayscale picture, one byte of brightness per pixel.
struct LumaFrame: Sendable {
    let width: Int
    let height: Int
    let luma: [UInt8]

    /// Average brightness, 0 (black) to 255 (white).
    var mean: Double {
        guard !luma.isEmpty else { return 0 }
        return Double(luma.reduce(0) { $0 + Int($1) }) / Double(luma.count)
    }

    /// How much the picture varies from its own average (0 = one flat color).
    var spread: Double {
        guard !luma.isEmpty else { return 0 }
        let m = mean
        let acc = luma.reduce(0.0) { $0 + (Double($1) - m) * (Double($1) - m) }
        return (acc / Double(luma.count)).squareRoot()
    }
}

enum BlackoutReason: Equatable, Sendable {
    /// The still picture matches the blackout screen we started from.
    case sameAsBlackout
    /// Flat black (or one flat color) that does not change.
    case blank
}

enum FrameVerdict: Equatable, Sendable {
    case blackout(BlackoutReason)
    /// The picture is moving: real programming.
    case live
    /// Still, but nothing says it is a blackout. Treated as playable.
    case stillUnknown
    case unreadable
}

enum BlackoutJudge {
    /// Consecutive frames this close count as "not moving". Measured on a real
    /// slate (0.26) against a live game (4.4).
    static let stillMaxDiff = 1.5
    /// Looser, for notices with a slowly drifting background: on one real feed
    /// consecutive frames differed by up to 1.73.
    static let nearStillMaxDiff = 3.0
    static let sameSlateMaxDiff = 12.0
    static let blankMaxMean = 12.0
    static let blankMaxSpread = 6.0

    static func meanAbsDiff(_ a: LumaFrame, _ b: LumaFrame) -> Double {
        guard a.width == b.width, a.height == b.height, a.luma.count == b.luma.count, !a.luma.isEmpty else {
            return .greatestFiniteMagnitude
        }
        var sum = 0
        for i in 0..<a.luma.count { sum += abs(Int(a.luma[i]) - Int(b.luma[i])) }
        return Double(sum) / Double(a.luma.count)
    }

    static func isStill(_ frames: [LumaFrame]) -> Bool { quiet(frames, within: stillMaxDiff) }

    /// Still, or a slate whose background drifts.
    static func isNearlyStill(_ frames: [LumaFrame]) -> Bool { quiet(frames, within: nearStillMaxDiff) }

    private static func quiet(_ frames: [LumaFrame], within limit: Double) -> Bool {
        guard frames.count >= 2 else { return false }
        for i in 1..<frames.count where meanAbsDiff(frames[i - 1], frames[i]) > limit { return false }
        return true
    }

    /// `reference` is a frame of the blackout screen the viewer started from.
    static func judge(_ frames: [LumaFrame], reference: LumaFrame) -> FrameVerdict {
        guard frames.count >= 2 else { return .unreadable }
        guard isNearlyStill(frames) else { return .live }
        let first = frames[0]
        if meanAbsDiff(first, reference) <= sameSlateMaxDiff { return .blackout(.sameAsBlackout) }
        // Nearly but not truly still, and another picture: a slow live shot.
        guard isStill(frames) else { return .live }
        if first.mean <= blankMaxMean && first.spread <= blankMaxSpread { return .blackout(.blank) }
        return .stillUnknown
    }
}

/// Decides, look by look, when the automatic check tries a channel's other
/// feeds. It cannot tell a notice from any other still picture, so the picture
/// has to stay the same over several looks, and the walk it starts only takes a
/// feed whose picture moves. A slow live shot can look like a drifting notice
/// for a while, so a drifting picture needs more looks.
struct BlackoutAutoWatch {
    /// Seconds between looks.
    static let interval: TimeInterval = 10
    /// About 20 seconds for a still picture, about a minute for a drifting one.
    static let stillLooks = 3
    static let driftingLooks = 7
    /// After a walk that found a feed: let it play before judging again.
    static let foundWait: TimeInterval = 60
    /// After one that found nothing better: the program may start there later.
    static let noneFoundWait: TimeInterval = 10 * 60

    private var quietUntil: Date?
    /// The picture that has not changed since the first of `looks` looks.
    private var since: LumaFrame?
    private var looks = 0
    private var drifted = false

    /// Another feed started, or the picture could not be read.
    mutating func reset() {
        since = nil
        looks = 0
        drifted = false
    }

    /// One look. True when the other feeds should be tried.
    mutating func observe(_ frames: [LumaFrame], now: Date) -> Bool {
        if let quietUntil, now < quietUntil { reset(); return false }
        guard let first = frames.first, BlackoutJudge.isNearlyStill(frames) else { reset(); return false }
        if since.map({ BlackoutJudge.meanAbsDiff($0, first) <= BlackoutJudge.sameSlateMaxDiff }) != true {
            reset()
            since = first
        }
        looks += 1
        if !BlackoutJudge.isStill(frames) { drifted = true }
        guard looks >= (drifted ? Self.driftingLooks : Self.stillLooks) else { return false }
        reset()
        return true
    }

    /// A walk ended, by itself or from the menu; `found` = it switched feeds.
    mutating func walkDone(found: Bool, now: Date) {
        reset()
        quietUntil = now.addingTimeInterval(found ? Self.foundWait : Self.noneFoundWait)
    }
}

/// What to do when the feed the check picked stops playing.
///
/// On a normal channel the server moves to another stream after about 15 s
/// without data. A feed played directly has no other stream there, and the
/// failover walk stands down for it (BlackoutPin), so the viewer was left with
/// a frozen picture (a real server's log, Android, 2026-12-31). Same rule and
/// times as the Android PinnedFeedWatch. Asked once a second.
struct PinnedFeedWatch {
    enum Action { case none, tryOthers, backToChannel }

    /// Longer than a hiccup, for the menu row while the feed is stopped.
    static let stands: TimeInterval = 3
    /// A picture that stands still this long is a stopped feed.
    static let stall: TimeInterval = 20
    /// A feed that does not come back in this time is given up.
    static let leaveAfter: TimeInterval = 60
    /// Between two looks at the other feeds, so a shaky feed is not left every minute.
    static let tryAgain: TimeInterval = 5 * 60

    private var stoppedAt: Date?
    private var triedAt: Date?

    /// The picture on screen is a stopped one and says nothing about the feed.
    func standsStill(_ now: Date) -> Bool {
        stoppedAt.map { now.timeIntervalSince($0) >= Self.stands } ?? false
    }

    /// The minute starts again, after the other feeds were looked at.
    mutating func restart() { stoppedAt = nil }

    /// `playing` = the picture moves on, or is meant to stand still (paused, rewound).
    mutating func observe(playing: Bool, failed: Bool, now: Date) -> Action {
        if playing { stoppedAt = nil; return .none }
        let since = stoppedAt ?? now
        stoppedAt = since
        let stoppedFor = now.timeIntervalSince(since)
        if stoppedFor >= Self.leaveAfter { stoppedAt = nil; return .backToChannel }
        if !failed, stoppedFor < Self.stall { return .none }
        if let triedAt, now.timeIntervalSince(triedAt) < Self.tryAgain { return .none }
        triedAt = now
        return .tryOthers
    }
}

/// Which feeds were found blacked out, per channel. In memory only; a
/// blackout ends with the game, so every mark expires.
struct BlackoutFeedTracker {
    static let defaultTTL: TimeInterval = 3 * 60 * 60

    var clock: () -> Date = { Date() }
    var ttl: TimeInterval = defaultTTL
    private var marks: [String: [Int: Date]] = [:]

    mutating func markBlackedOut(_ channelID: String, _ feedID: Int) {
        marks[channelID, default: [:]][feedID] = clock()
    }

    mutating func markGood(_ channelID: String, _ feedID: Int) {
        marks[channelID]?[feedID] = nil
    }

    func isBlackedOut(_ channelID: String, _ feedID: Int) -> Bool {
        guard let at = marks[channelID]?[feedID] else { return false }
        return clock().timeIntervalSince(at) <= ttl
    }

    mutating func reset(_ channelID: String) {
        marks[channelID] = nil
    }
}

/// One playable feed of a channel (a Dispatcharr stream).
struct BlackoutFeed: Equatable, Sendable {
    let id: Int
    let name: String
    /// stream_hash: /proxy/ts/stream/<hash> plays this feed alone.
    let hash: String
}

enum BlackoutWalkResult: Equatable {
    case found(BlackoutFeed, skipped: [BlackoutFeed])
    /// `notPlaying` = those of them that would not start.
    case allBlackedOut(skipped: [BlackoutFeed], notPlaying: [BlackoutFeed])
    /// Automatic check: no other feed has a moving picture.
    case noneMoving
    case notCheckable
}

@MainActor
protocol BlackoutWalkPorts {
    /// Frames of whatever is playing now, or nil when the picture can't be read.
    func sample() async -> [LumaFrame]?
    /// Switch to `feed` and wait for its picture; false when it will not start.
    func play(_ feed: BlackoutFeed) async -> Bool
    func progress(position: Int, total: Int, feed: BlackoutFeed)
}

/// Walks a channel's other feeds until one shows real picture.
///
/// On a channel's normal tune only the server knows which feed plays. It is
/// usually the first, so that one is tried last instead of being ruled out.
/// A feed with a different still picture counts as found: it may be a card
/// before the program. If it is another notice, a second press goes on from it.
///
/// With `requireMotion` (the automatic check) nobody said it is a blackout, only
/// that the picture stands still. Then only a moving picture counts as found,
/// and no feed is ruled out unless it shows the same picture.
///
/// A feed that will not play is passed over without a mark: a good one can be
/// refused for less than a minute, and a mark would hide it for hours.
@MainActor
enum BlackoutWalker {
    static func walk(channelID: String,
                     feeds: [BlackoutFeed],
                     currentFeedID: Int?,
                     reference: LumaFrame,
                     requireMotion: Bool = false,
                     tracker: inout BlackoutFeedTracker,
                     ports: BlackoutWalkPorts) async -> BlackoutWalkResult {
        guard feeds.count >= 2 else { return .notCheckable }
        let start = feeds.firstIndex { $0.id == currentFeedID }
        if let start, !requireMotion { tracker.markBlackedOut(channelID, feeds[start].id) }

        // Start after the playing feed and wrap.
        let order = (1..<feeds.count).map { feeds[((start ?? 0) + $0) % feeds.count] } + (start == nil ? [feeds[0]] : [])
        var candidates = order.filter { !tracker.isBlackedOut(channelID, $0.id) }
        if candidates.isEmpty {
            // Everything was marked earlier: a press always looks again.
            tracker.reset(channelID)
            if let start, !requireMotion { tracker.markBlackedOut(channelID, feeds[start].id) }
            candidates = order
        }

        var skipped = start.map { [feeds[$0]] } ?? []
        var notPlaying: [BlackoutFeed] = []
        for (i, feed) in candidates.enumerated() {
            if Task.isCancelled { return .notCheckable }
            ports.progress(position: i + 1, total: candidates.count, feed: feed)
            let started = await ports.play(feed)
            if Task.isCancelled { return .notCheckable }
            guard started else {
                notPlaying.append(feed)
                skipped.append(feed)
                continue
            }
            guard let frames = await ports.sample() else { return .notCheckable }
            switch BlackoutJudge.judge(frames, reference: reference) {
            case .blackout:
                tracker.markBlackedOut(channelID, feed.id)
                skipped.append(feed)
            case .unreadable:
                return .notCheckable
            case .live, .stillUnknown:
                if requireMotion, BlackoutJudge.isNearlyStill(frames) { continue }
                tracker.markGood(channelID, feed.id)
                return .found(feed, skipped: skipped)
            }
        }
        // Some would not play, so the next press looks at every feed again.
        if !requireMotion, !notPlaying.isEmpty { tracker.reset(channelID) }
        return requireMotion ? .noneMoving : .allBlackedOut(skipped: skipped, notPlaying: notPlaying)
    }
}

/// The direct-play URL for one feed, built from the channel's own proxy URL.
enum BlackoutFeedURL {
    private static let marker = "/proxy/ts/stream/"

    /// Replaces the channel uuid with `hash`, keeping server and query. A
    /// native-HLS request is put back on MPEG-TS: one feed by hash goes
    /// through the TS remuxer. nil when this is not a Dispatcharr proxy URL.
    static func forHash(_ channelURL: String, _ hash: String) -> String? {
        guard !hash.isEmpty, let range = channelURL.range(of: marker) else { return nil }
        let rest = channelURL[range.upperBound...]
        let end = rest.firstIndex { $0 == "/" || $0 == "?" || $0 == "#" } ?? rest.endIndex
        guard end > rest.startIndex else { return nil }
        let url = String(channelURL[..<range.upperBound]) + hash + String(rest[end...])
        return url.replacingOccurrences(of: "output_format=hls", with: "output_format=mpegts")
    }
}

/// Which feed the player is pinned to. While pinned it plays one feed
/// directly, so the failover walk must not change_stream the shared channel
/// and channel retention must not keep a feed's session alive. Locked: the
/// player reads it off more than one isolation.
final class BlackoutPin: @unchecked Sendable {
    static let shared = BlackoutPin()

    struct Pinned {
        let channelID: String
        let feedID: Int
        /// The channel's own URL, to go back to.
        let original: URL
        let url: URL
    }

    private let lock = NSLock()
    private var pinned: Pinned?
    private var feedURLs: Set<String> = []

    var current: Pinned? { lock.withLock { pinned } }

    func pin(channelID: String, feedID: Int, original: URL, url: URL) {
        lock.withLock {
            pinned = Pinned(channelID: channelID, feedID: feedID, original: original, url: url)
            feedURLs.insert(url.absoluteString)
        }
    }

    func clear() { lock.withLock { pinned = nil } }

    func isPinned(_ channelID: String) -> Bool {
        lock.withLock { pinned?.channelID == channelID }
    }

    /// True when either end of a source change is a single-feed URL.
    func involvesFeed(_ old: URL, _ new: URL) -> Bool {
        lock.withLock { feedURLs.contains(old.absoluteString) || feedURLs.contains(new.absoluteString) }
    }
}
