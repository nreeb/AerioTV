import Foundation

/// Which M3U guide feeds were read lately, so a channel the feed does not
/// know is not looked up by downloading the whole feed again.
///
/// The channel list prepares the schedule of its first 20 channels whenever
/// it is built. A schedule missing from `EPGCache` means a download of the
/// complete XMLTV file, and a channel whose id is not in that file is still
/// missing afterwards: one download for each such channel, every time.
///
/// Foundation only, and given the time by its caller, so the logic tests
/// compile it alone.
struct GuideFeedLog {
    /// A little less than a schedule is kept, so a schedule never runs out
    /// while its feed still counts as read.
    let keepFor: TimeInterval
    private var readAt: [String: Date] = [:]

    init(keepFor: TimeInterval) { self.keepFor = keepFor }

    /// The feed was read and its schedules are stored. A failed download is not noted, so
    /// the next channel asks again.
    mutating func noteRead(_ feed: String, at now: Date) { readAt[feed] = now }

    /// True while a missing schedule means "not in the feed". A time in the
    /// future (the clock was set back) does not count.
    func wasReadLately(_ feed: String, at now: Date) -> Bool {
        guard let at = readAt[feed] else { return false }
        let age = now.timeIntervalSince(at)
        return age >= 0 && age < keepFor
    }

    mutating func forgetAll() { readAt.removeAll() }
}
