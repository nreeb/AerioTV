import Foundation

/// "Watch from Start" on a program that is still on. Its archive is being
/// written while it plays, so there is nothing past the live moment to seek
/// to, and a provider may answer with only what is there already: that stream
/// ends in the middle of the program, and asking again from the same place
/// gets the part written since. Others send the whole length at once; then
/// none of this acts.
///
/// A program that was over before it was opened is left alone: it plays, seeks
/// and ends as catch-up always did. Same rules, times and words as Android's
/// AiringCatchup. Positions are milliseconds from the program's start.
/// Foundation only: Scripts/airing-catchup-tests compiles it.
enum AiringCatchup {
    static let title = "Watch from Start"
    static let symbol = "arrow.counterclockwise"
    static let waitingText = "Waiting for more of this program"
    static let gaveUpText = "No more of this program is available yet"

    /// Archives run behind live by about this much. A guess, not measured on
    /// a provider.
    static let edgeMs = 60_000

    /// A program that has only just begun is as good as live.
    static let minAired: TimeInterval = 120

    static func offered(hasCatchup: Bool, start: Date, end: Date, now: Date = Date()) -> Bool {
        hasCatchup && now < end && now.timeIntervalSince(start) >= minAired
    }

    private static func ms(_ from: Date, _ to: Date) -> Int { Int(to.timeIntervalSince(from) * 1000) }

    /// The furthest place a seek may go. Where the viewer is, at `position`,
    /// is always allowed.
    static func seekLimit(position: Int, start: Date, end: Date, now: Date = Date()) -> Int {
        let last = max(0, ms(start, end) - 5_000)
        return now < end ? min(last, max(ms(start, now) - edgeMs, position, 0)) : last
    }

    /// Where a seek goes, or nil when it asks for more than there is and the
    /// viewer is already at the limit: skipping forward must not go back or
    /// load again.
    static func seekTarget(_ target: Int, position: Int, start: Date, end: Date, now: Date = Date()) -> Int? {
        let limit = seekLimit(position: position, start: start, end: end, now: now)
        if now < end, target > position, limit <= position { return nil }
        return min(max(target, 0), limit)
    }

    enum Step { case leave, wait, ask, giveUp }

    /// Decides, once a second while the stream stands ended, whether to ask
    /// for the next part.
    struct Continuation {
        private var lastFrom: Int?
        private var lastAskedAt = Date.distantPast
        private var emptyTries = 0
        private var gaveUp = false

        /// `position` is where the stream ended. ask: ask for the program
        /// again from there. wait: nothing new can be there yet. giveUp comes
        /// once, after `maxEmptyTries` tries a minute apart that brought
        /// nothing. leave: this is the end.
        mutating func next(position: Int, start: Date, end: Date, now: Date = Date()) -> Step {
            let length = AiringCatchup.ms(start, end)
            if position >= length - tailMs { return .leave }
            let empty = lastFrom.map { !AiringCatchup.isNew(position, since: $0) } ?? false
            if !empty { emptyTries = 0; gaveUp = false }
            if gaveUp { return .leave }
            let written = min(length, AiringCatchup.ms(start, now) - edgeMs)
            if written < min(length, position + edgeMs) { return .wait }
            if empty {
                if now.timeIntervalSince(lastAskedAt) < retry { return .wait }
                emptyTries += 1
                if emptyTries >= maxEmptyTries { gaveUp = true; return .giveUp }
            }
            lastFrom = position
            lastAskedAt = now
            return .ask
        }
    }

    /// An end this close to where the last try began brought nothing new.
    static func isNew(_ position: Int, since from: Int) -> Bool { position - from >= 5_000 }

    /// This close to the end is the end: a stream rarely runs to the last second.
    private static let tailMs = 30_000
    private static let retry: TimeInterval = 60
    private static let maxEmptyTries = 3
}
