import Foundation

/// Where a catch-up program opens, and when "Play from Beginning" is offered.
/// Watch goes on where the viewer stopped, without asking; this is the way
/// back to the start. The saved place is skipped, not removed: closing the
/// player again before it has a place of its own to save must not lose it.
/// Foundation only: Scripts/catchup-start-over-tests compiles it.
enum CatchupStartOver {
    static let title = "Play from Beginning"
    static let symbol = "arrow.counterclockwise"

    /// A saved place is only used beyond the first 60 s and before the last
    /// 2 minutes.
    static let minResumeMs: Int32 = 60_000
    static let endGuardMs: Int32 = 120_000

    /// The saved place Watch goes on from, or nil when it opens at the start.
    static func resumable(savedMs: Int32?, durationMs: Int32) -> Int32? {
        guard let ms = savedMs, ms > minResumeMs,
              durationMs <= 0 || ms < durationMs - endGuardMs else { return nil }
        return ms
    }

    /// Only where the two differ: a program that opens at its start anyway
    /// has one button.
    static func offered(resumeMs: Int32?) -> Bool { resumeMs != nil }

    static func openingOffsetMs(resumeMs: Int32?, fromStart: Bool) -> Int32? {
        fromStart ? nil : resumeMs
    }
}
