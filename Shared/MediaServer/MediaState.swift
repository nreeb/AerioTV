import Foundation

// Pure decisions for the media server feature (button state, watch state, notes). Ported from the
// Android app (core/media/state/*, feature/mediaserver/DiscoverBadge.kt, NextEpisodeLabel.kt).

/// The time left on a download, only when the request server reported one. Never worked out from
/// how fast the percent moves: that would jump around and promise more than the server said.
enum DownloadEta {
    /// "HH:MM:SS", or "D.HH:MM:SS" when a day or more is left. Anything else reads as unknown.
    static func parseTimeLeft(_ text: String?) -> Int64? {
        guard let t = text?.trimmingCharacters(in: .whitespaces), !t.isEmpty,
              let re = try? NSRegularExpression(pattern: #"^(?:(\d+)\.)?(\d+):(\d+):(\d+)(?:\.\d+)?$"#),
              let m = re.firstMatch(in: t, range: NSRange(t.startIndex..., in: t)) else { return nil }
        func g(_ i: Int) -> Int64? {
            let r = m.range(at: i)
            guard r.location != NSNotFound, let rr = Range(r, in: t) else { return nil }
            return Int64(t[rr])
        }
        guard let h = g(2), let min = g(3), let sec = g(4) else { return nil }
        return (g(1) ?? 0) * 86_400 + h * 3_600 + min * 60 + sec
    }

    /// "about 12 min left", or nil when there is no finish time or it has already passed.
    static func left(finishesAt: Date?, now: Date) -> String? {
        guard let finish = finishesAt else { return nil }
        let seconds = Int64(finish.timeIntervalSince(now))
        if seconds <= 0 { return nil }
        if seconds < 60 { return "under 1 min left" }
        if seconds < 3_600 { return "about \((seconds + 59) / 60) min left" }
        if seconds < 86_400 {
            let minutes = (seconds + 59) / 60
            let h = minutes / 60, m = minutes % 60
            return m == 0 ? "about \(h) h left" : "about \(h) h \(m) min left"
        }
        return "over a day left"
    }

    static func label(percent: Int, finishesAt: Date?, now: Date) -> String {
        "Downloading \(percent)%" + (left(finishesAt: finishesAt, now: now).map { ", \($0)" } ?? "")
    }
}

/// What a title page offers.
enum TitleAction: Sendable, Equatable {
    /// Something here can be played. `canRequestMore` for a show with seasons still missing.
    case play(canRequestMore: Bool)
    case request
    case requested
    case downloading(percent: Int, finishesAt: Date?)
    /// The request server has it, but it is not in the library yet.
    case notInLibraryYet
    case unavailable
}

enum TitleActions {
    /// `playable` means the playlist or the media server has it now. `status` is nil when no
    /// request server is connected, and then nothing about requests is ever offered.
    static func of(playable: Bool, status: SeerrStatus?, download: SeerrDownload?) -> TitleAction {
        if playable { return .play(canRequestMore: status == .partiallyAvailable) }
        guard let status, status != .blocklisted else { return .unavailable }
        switch status {
        case .pending: return .requested
        case .processing:
            if let d = download { return .downloading(percent: d.percent, finishesAt: d.finishesAt) }
            return .requested
        // Available on the server but not found here yet: the library has not been read since.
        case .available: return .notInLibraryYet
        default: return .request
        }
    }
}

/// What to tell the media server about one playback, and which position to resume from.
enum WatchRules {
    private static let watched = 0.9
    private static let lengthTolerance = 0.05
    private static let lengthSlackMs: Int64 = 120_000

    static func isWatched(positionMs: Int64, durationMs: Int64) -> Bool {
        durationMs > 0 && Double(positionMs) >= Double(durationMs) * watched
    }

    /// Whether a position in one copy means the same moment in the other. A different cut or a
    /// longer intro would resume in the wrong place. An unknown length counts as different.
    static func sameLength(playingMs: Int64, serverMs: Int64) -> Bool {
        guard playingMs > 0, serverMs > 0 else { return false }
        return abs(playingMs - serverMs) <= max(lengthSlackMs, Int64(Double(serverMs) * lengthTolerance))
    }

    /// The server's position when it is the newer of the two, else nil to keep this device's.
    /// `serverSeenSec` is in seconds, as the server sends it; `localUpdatedMs` in milliseconds.
    static func serverResume(serverOffsetMs: Int64, serverSeenSec: Int64, localUpdatedMs: Int64) -> Int64? {
        serverOffsetMs > 0 && serverSeenSec * 1000 > localUpdatedMs ? serverOffsetMs : nil
    }
}

/// Plex titles the person took out of Continue Watching. The server's own progress is left alone;
/// the app remembers when each was hidden, and the title returns only once it is watched again.
enum ContinueHide {
    private static let maxEntries = 200

    static func movieKey(_ ratingKey: String) -> String { "m:\(ratingKey)" }
    /// A show is one entry however many of its episodes are partly watched.
    static func showKey(_ showRatingKey: String) -> String { "s:\(showRatingKey)" }

    /// `lastViewedAt` is the server's time for the title; `hiddenAt` is that time when it was hidden.
    static func visible(lastViewedAt: Int64, hiddenAt: Int64?) -> Bool {
        guard let hiddenAt else { return true }
        return lastViewedAt > hiddenAt
    }

    /// Insertion order is kept in `order` so the oldest entries drop first.
    static func hide(_ hidden: [String: Int64], order: [String], key: String, lastViewedAt: Int64) -> (hidden: [String: Int64], order: [String]) {
        var h = hidden
        var o = order.filter { $0 != key }
        h[key] = lastViewedAt
        o.append(key)
        while o.count > maxEntries { h[o.removeFirst()] = nil }
        return (h, o)
    }
}

/// Watch state the media server has not taken yet, kept until it can be sent. Only the newest
/// report of each title is kept.
enum PendingReports {
    private static let limit = 50
    private static let maxAgeMs: Int64 = 30 * 24 * 60 * 60 * 1000

    /// `watched` nil is a resume position; otherwise the title was marked watched or unwatched.
    struct Report: Sendable, Equatable, Codable {
        let serverId: String
        let ratingKey: String
        let positionMs: Int64
        let durationMs: Int64
        let watched: Bool?
        let atMs: Int64
    }

    static func add(_ list: [Report], _ report: Report) -> [Report] {
        Array((without(list, serverId: report.serverId, ratingKey: report.ratingKey) + [report]).suffix(limit))
    }

    static func without(_ list: [Report], serverId: String, ratingKey: String) -> [Report] {
        list.filter { !($0.serverId == serverId && $0.ratingKey == ratingKey) }
    }

    /// The server saw the title after this was recorded, or it is too old to matter.
    static func isStale(_ report: Report, serverSeenSec: Int64, nowMs: Int64) -> Bool {
        serverSeenSec * 1000 > report.atMs || nowMs - report.atMs > maxAgeMs
    }

    static func encode(_ list: [Report]) -> String {
        guard let data = try? JSONEncoder().encode(list) else { return "[]" }
        return String(data: data, encoding: .utf8) ?? "[]"
    }

    static func decode(_ text: String?) -> [Report] {
        guard let data = text?.data(using: .utf8), let list = try? JSONDecoder().decode([Report].self, from: data) else { return [] }
        return list
    }
}

/// The badge for where a title can be played from, the same wording on every screen.
enum SourceBadge {
    static let plex = "On Plex"
    static let partPlex = "Partly on Plex"
    static let playlist = "In Playlist"
    static let both = "Plex + Playlist"

    /// Nil when it can be played from neither.
    static func of(onPlex: Bool, inPlaylist: Bool) -> String? {
        if onPlex { return inPlaylist ? both : plex }
        return inPlaylist ? playlist : nil
    }
}

/// The words a title page uses for the media server and a request, the same on every page.
/// Only Plex exists today. With several servers, a request is a plain "Request" and each server
/// gets its own play button.
enum DetailCopy {
    static let server = "Plex"
    static let request = "Request"
    /// The ask when the playlist already plays it: have it on the server too.
    static let getOnServer = "Get on \(server)"

    /// "42 min left" or "1h 5m left" on a part-watched title; nil when the length is unknown.
    static func timeLeft(positionMs: Int64, durationMs: Int64) -> String? {
        guard durationMs > 0, positionMs > 0, positionMs < durationMs else { return nil }
        let minutes = max(1, (durationMs - positionMs + 59_999) / 60_000)
        return minutes >= 60 ? "\(minutes / 60)h \(minutes % 60)m left" : "\(minutes) min left"
    }

    /// Where it plays from, or "Not on Plex yet" when neither has it.
    static func sourceBadge(onServer: Bool, inPlaylist: Bool, partly: Bool = false) -> String {
        if partly && !inPlaylist { return SourceBadge.partPlex }
        return SourceBadge.of(onPlex: onServer, inPlaylist: inPlaylist) ?? "Not on \(server) yet"
    }

    /// A play button's label with the time left on a resume.
    static func withTimeLeft(_ label: String, positionMs: Int64, durationMs: Int64) -> String {
        guard let left = timeLeft(positionMs: positionMs, durationMs: durationMs) else { return label }
        return "\(label) · \(left)"
    }
}

/// The note on a Discover poster: whether the title is already on the server or already asked for.
/// A title that can simply be requested has no note, so the notes that are there stand out.
enum DiscoverBadge {
    static func of(status: SeerrStatus, download: SeerrDownload?) -> String? {
        switch status {
        case .available: return SourceBadge.plex
        case .partiallyAvailable: return SourceBadge.partPlex
        case .pending: return "Requested"
        case .processing: return download != nil ? "Downloading" : "Requested"
        default: return nil
        }
    }
}

/// The line that says when a show's next episode comes out. Nothing when the date is unknown or past.
enum NextEpisodeLabel {
    /// `formatDate` renders a date for "on <date>"; it is a parameter so tests need no locale.
    static func of(_ next: SeerrNextEpisode?, today: DayStamp, formatDate: (DayStamp) -> String) -> String? {
        guard let next, !(next.airDate < today) else { return nil }
        let which = "S\(next.season) E\(next.episode)"
        let days = today.days(to: next.airDate)
        let when: String
        switch days {
        case 0: when = "today"
        case 1: when = "tomorrow"
        default: when = "on " + formatDate(next.airDate)
        }
        return "Next episode (\(which)) \(when)"
    }
}
