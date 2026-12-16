import Foundation

// Plex data types. Foundation only, so Scripts/media-server-tests compiles them with swiftc.
// Ported from the Android app (core/media/plex/PlexModels.kt, PlexAccess.kt).

/// A sign-in code to enter at plex.tv/link.
struct PlexPin: Sendable, Equatable {
    let id: Int64
    let code: String
}

struct PlexAccount: Sendable, Equatable {
    let name: String
    let subscriptionActive: Bool
}

/// One address a server can be reached at.
struct PlexConnection: Sendable, Equatable, Codable {
    let uri: String
    let local: Bool
    let relay: Bool
}

/// A server visible to the account. `accessToken` is specific to this server.
struct PlexServer: Sendable, Equatable {
    let id: String
    let name: String
    let owned: Bool
    let accessToken: String
    let connections: [PlexConnection]
}

enum PlexLibraryType: String, Sendable, Codable { case movie, show }

struct PlexLibrary: Sendable, Equatable, Identifiable {
    let key: String
    let title: String
    let type: PlexLibraryType
    var id: String { key }
}

enum PlexItemType: String, Sendable, Codable { case movie, show, episode }

/// A movie, show or episode. `partKey` is the server path of the file to play, present on movies
/// and episodes.
struct PlexItem: Sendable, Equatable, Identifiable {
    let ratingKey: String
    let type: PlexItemType
    let title: String
    let year: Int?
    let thumb: String?
    let summary: String?
    let partKey: String?
    let season: Int?
    let episode: Int?
    var tmdbId: String? = nil
    var durationMs: Int64 = 0
    /// Where this account stopped; 0 when not part way through.
    var viewOffsetMs: Int64 = 0
    var viewCount: Int = 0
    /// When this account last played it, in seconds.
    var lastViewedAt: Int64 = 0
    /// For an episode: the show it belongs to.
    var showKey: String? = nil
    var showTitle: String? = nil
    var showThumb: String? = nil

    var id: String { ratingKey }
}

struct PlexPage: Sendable, Equatable {
    let items: [PlexItem]
    let totalSize: Int
}

/// How a server is currently being reached.
enum PlexRoute: Int, Sendable { case local = 0, remote = 1, relay = 2 }

/// Decisions about reaching a server and what it will allow.
enum PlexAccess {
    static func route(_ connection: PlexConnection) -> PlexRoute {
        if connection.relay { return .relay }
        if connection.local { return .local }
        return .remote
    }

    /// Best first: home network, then direct over the internet, then Plex's relay. Within a kind,
    /// https before http.
    static func preferred(_ connections: [PlexConnection]) -> [PlexConnection] {
        connections.enumerated().sorted { a, b in
            let ra = route(a.element).rawValue, rb = route(b.element).rawValue
            if ra != rb { return ra < rb }
            let sa = a.element.uri.hasPrefix("https://"), sb = b.element.uri.hasPrefix("https://")
            if sa != sb { return sa }
            return a.offset < b.offset
        }.map(\.element)
    }

    /// What to tell the user about watching away from home. Plex decides at play time; this is
    /// advice only and never blocks playback.
    static func awayFromHomeNote(serverHasPass: Bool, accountHasPass: Bool) -> String {
        if serverHasPass { return "Watching away from home is included with this server's Plex Pass." }
        if accountHasPass { return "Watching away from home should work with your Plex subscription." }
        return "Watching away from home needs a Plex Pass or Remote Watch Pass. Watching at home works."
    }

    static func routeLabel(_ route: PlexRoute) -> String {
        switch route {
        case .local: return "Home network"
        case .remote: return "Over the internet"
        case .relay: return "Plex relay (lower quality)"
        }
    }
}
