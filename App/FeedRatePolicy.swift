import Foundation

/// Pure rules for telling a BURSTY live feed from a STARVED one. No app
/// singletons, so Scripts/feed-rate-tests compiles it.
///
/// Ported from Android core/playback/FeedRatePolicy.kt. Measured 2026-12-15
/// on the Chromecast HD (ESPN+ hockey through Dispatcharr): the feed was
/// silent for 4 to 10 s at a time but kept up with real time over 21 minutes.
/// All four stalls skipped the resume hold with "feed below real time"
/// (media ratio 0.67 to 0.80), because the 30 s ratio window contained the
/// very silence that caused the stall: a 9 s gap in 30 s reads as 0.7 on a
/// feed that is delivering exactly real time. The long ratio below spans
/// minutes and ends at the last delivery, so a gap does not count against
/// the feed.
///
/// Tried and removed on Android the same day: a proactive 0.95x slowdown to
/// build a cushion before the first stall. It never lifted the buffer's
/// low-water mark and left the playhead far behind the wall clock, so it is
/// not ported. The resume hold and the learned hold-back, which this policy
/// now lets run on a bursty feed, are the protection.
enum FeedRatePolicy {

    /// Span of the long media-progress ring, seconds.
    static let longWindow: TimeInterval = 120

    /// The long ring has to cover this much wall clock before its ratio counts.
    static let longMinSpan: TimeInterval = 45

    /// Past this much silence right now, the long ratio is ignored. Above the
    /// worst gaps seen on a bursty feed (10 s), below the point a viewer waits
    /// on a dead one.
    static let maxSilenceForLong: TimeInterval = 15

    /// Media gained per wall second over the trailing `longWindow`, measured
    /// up to the LAST delivery (the newest sample whose media position moved),
    /// or nil while the ring spans under `longMinSpan`. `samples` are
    /// (wall seconds, cumulative media seconds), oldest first.
    static func longRatio(_ samples: [(wall: TimeInterval, media: Double)]) -> Double? {
        guard samples.count >= 2 else { return nil }
        var endIdx = -1
        var i = samples.count - 1
        while i >= 1 {
            if samples[i].media > samples[i - 1].media { endIdx = i; break }
            i -= 1
        }
        guard endIdx >= 0 else { return nil }
        let end = samples[endIdx]
        guard let start = samples.first(where: { end.wall - $0.wall <= longWindow }) else { return nil }
        let span = end.wall - start.wall
        guard span >= longMinSpan else { return nil }
        return min(2.0, max(0.0, (end.media - start.media) / span))
    }

    /// The ratio every starved-or-bursty decision uses. The short window alone
    /// mistakes a gap for starvation, so a feed counts as keeping up when
    /// EITHER window says so. A genuinely starved feed (the 0.68x Streamer
    /// case) is low in both. While the long ring is still filling, the short
    /// ratio decides. A silence longer than any burst gap seen means the feed
    /// is not bursting, it is gone (Chromecast 2026-12-15: the long ratio kept
    /// reading 1.02 for 88 s of nothing and the hold re-armed again and again).
    static func effectiveRatio(short: Double?, long: Double?, silence: TimeInterval) -> Double? {
        if silence > maxSilenceForLong { return short }
        guard let long else { return short }
        guard let short else { return long }
        return max(short, long)
    }
}
