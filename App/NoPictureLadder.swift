import Foundation

/// What a live tile does when the stall watchdog reports sound with no
/// picture ("ready but no renderable video": the item is ready, it plays,
/// and it has no video size, or no picture of it has ever been shown).
///
/// Why this exists. That verdict used to fall straight into the standing
/// retry (15 s, 30 s, then every 60 s for as long as the tile is mounted).
/// A stream this device cannot draw fails the same way on every open, so
/// each lap played a few seconds of sound under "Reconnecting..." and the
/// viewer was never told that the app had nothing left to try.
///
/// The rule (Android's NoFrameHealLadder): a bounded number of fresh
/// pipelines, then a card that says so and waits. The card never retries by
/// itself, because a retry is a new tune and a new tune runs this ladder
/// again, without end. Retry on the card and a channel change start over.
///
/// Only this reason. Every other live failure keeps the standing retry: its
/// cause (server down, no network, a stream that ended) can clear by itself.
enum NoPictureLadder {

    enum Step: Equatable {
        /// Tear the pipeline down and open the channel again.
        case freshPipeline
        /// Stop, show the card, wait for Retry or a channel change.
        case card
    }

    /// Fresh pipelines tried before the card. Two, as on Android (a reload,
    /// then a rebuilt player) and as this tile's other fast retries.
    static let freshPipelines = 2

    /// The watchdog's wording for sound with no picture.
    static func applies(_ reason: String) -> Bool {
        reason.contains("no renderable video")
    }

    /// The step for `reason` with `attempts` fresh pipelines already spent
    /// on this tune; nil when the reason is not this ladder's. A channel
    /// change, Retry, or a picture on screen starts over at 0.
    static func next(reason: String, attempts: Int) -> Step? {
        guard applies(reason) else { return nil }
        return attempts < freshPipelines ? .freshPipeline : .card
    }
}

/// How long an item has played with no picture ever shown.
///
/// A damaged video track still reports a size, and the clock runs on the
/// sound, so neither of those says that the screen is black. Only the display
/// layer knows. Counted in played seconds: a pause and a wait for data are no
/// evidence, and a seek is not time played.
struct UnseenPictureClock {

    /// Two looks by the watchdog. A good channel shows its picture within the
    /// first second.
    static let limit = 8.0

    private(set) var seen = false
    private var played = 0.0
    private var last: Double?

    /// `at`: the item's clock. `shown`: whether the display layer has a
    /// picture, nil when it cannot tell (not on screen, app in the background).
    /// True once the limit is reached with no picture.
    mutating func poll(at: Double, shown: Bool?, pollInterval: Double) -> Bool {
        if seen { return false }
        guard let shown, at.isFinite else { played = 0; last = nil; return false }
        if shown { seen = true; return false }
        if let last, at > last, at - last < pollInterval * 2 { played += at - last }
        last = at
        return played >= Self.limit
    }
}
