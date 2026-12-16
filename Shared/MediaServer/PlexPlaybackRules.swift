import Foundation

/// What to do when the player cannot play a title straight from the Plex server.
enum PlexFix: Sendable, Equatable {
    /// Ask Plex for a stream this device can play. Plex copies what it can and converts the rest.
    case useTranscode
    /// Plex said no; the text tells the person why in plain words.
    case explain(String)
}

enum PlexPlayback {
    /// `cannotPlayHere` means the player failed on a container, codec or format it cannot decode;
    /// a network failure is not one. `httpStatus` is the server's answer when there was one (else 0).
    /// Nil means the usual playback error is right. The transcode is tried once.
    static func fixFor(cannotPlayHere: Bool, httpStatus: Int, route: PlexRoute?, alreadyTranscoding: Bool) -> PlexFix? {
        if httpStatus == 401 || httpStatus == 403 { return .explain(refusal(route)) }
        if alreadyTranscoding { return nil }
        return cannotPlayHere ? .useTranscode : nil
    }

    private static func refusal(_ route: PlexRoute?) -> String {
        if route == .remote || route == .relay {
            return "Plex would not play this away from home. It needs a Plex Pass or Remote Watch Pass."
        }
        return "Plex would not play this title. Check that this account can watch it on this server."
    }
}

/// Which episode a show's Play button starts, so nobody has to scroll for it.
enum PlexNextEpisode {
    /// The episode and whether it continues part way. Nil when there are none.
    static func pick(_ episodes: [PlexItem]) -> (item: PlexItem, resuming: Bool)? {
        guard !episodes.isEmpty else { return nil }
        let ordered = episodes.sorted { ($0.season ?? 0, $0.episode ?? 0) < ($1.season ?? 0, $1.episode ?? 0) }
        // Part way through the most recently played one wins.
        if let part = ordered.filter({ $0.viewOffsetMs > 0 && $0.viewCount == 0 }).max(by: { $0.lastViewedAt < $1.lastViewedAt }) {
            return (part, true)
        }
        // Otherwise the first unwatched one after the last watched; the very first for a new show.
        let lastWatched = ordered.lastIndex(where: { $0.viewCount > 0 }) ?? -1
        let next = ordered.dropFirst(lastWatched + 1).first(where: { $0.viewCount == 0 })
            ?? ordered.first(where: { $0.viewCount == 0 })
            ?? ordered[0]
        return (next, false)
    }
}
