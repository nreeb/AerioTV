import Foundation

/// A Plex title with a same-named playlist copy may be that copy,, saved before the playlist knew its TMDB id,
/// so the match shows it twice. The newest Plex-only titles are looked up in the playlist again,
/// one search each, and a saved copy that was out of date is corrected (Android NewTitleRecheck).
@MainActor enum NewTitleRecheck {
    /// At most this many lookups each time the Plex tiles are worked out.
    nonisolated static let limit = 10

    /// Plex titles already looked up this run, so each costs one search at most.
    private static var checked: Set<String> = []

    /// Newest first (Plex numbers items in the order they were added), skipping ones looked up.
    nonisolated static func pick(_ ratingKeys: [String], checked: Set<String>, limit: Int = limit) -> [String] {
        Array(ratingKeys.filter { !checked.contains($0) }
            .sorted { (Int64($0) ?? .min) > (Int64($1) ?? .min) }
            .prefix(limit))
    }

    /// Looks the newest of `only` up in the Dispatcharr playlist and corrects the saved copies it
    /// finds. Returns the rating keys the playlist turned out to have.
    static func recheck(_ only: [ServerItem], movies: Bool, servers: [ServerConnection], store: VODStore) async -> Set<String> {
        let kind: VODItemType = movies ? .movie : .series
        // Only a Plex title the playlist has a same-named copy of can be showing twice.
        let fresh = only.filter { !checked.contains($0.ratingKey) }
        guard !fresh.isEmpty else { return [] }
        let named = await store.allByNormalizedTitle(kind: kind, titles: Array(Set(fresh.map { VODCatalogStore.normalized($0.title) })))
        let suspects = fresh.filter { !(named[VODCatalogStore.normalized($0.title)]?.isEmpty ?? true) }
        let wanted = pick(suspects.map(\.ratingKey), checked: checked)
        guard !wanted.isEmpty,
              let server = servers.first(where: { $0.supportsVOD && $0.type == .dispatcharrAPI && $0.isActive })
                ?? servers.first(where: { $0.supportsVOD && $0.type == .dispatcharrAPI }) else { return [] }
        let api = DispatcharrAPI(baseURL: server.effectiveBaseURL, auth: .apiKey(server.effectiveApiKey),
                                 userAgent: server.effectiveUserAgent, authMode: server.dispatcharrHeaderMode)
        let byKey = Dictionary(only.map { ($0.ratingKey, $0) }, uniquingKeysWith: { a, _ in a })
        var found: Set<String> = []
        for key in wanted {
            checked.insert(key)
            guard let item = byKey[key] else { continue }
            let live = await liveTitles(api, movies: movies, title: item.title)
            let plex = MatchTitle(id: key, tmdbId: (item.tmdbId?.isEmpty ?? true) ? nil : item.tmdbId,
                                  cleanTitle: LibraryTitle.clean(item.title), year: item.year)
            let links = TitleMatcher.match(server: [plex], playlist: live).links
            guard !links.isEmpty else { continue }
            let saved = await store.items(kind: kind, ids: Array(links.keys))
            for (id, copy) in saved {
                guard let fresh = live.first(where: { $0.id == id })?.tmdbId else { continue }
                if await store.patchTMDBID(kind: kind, item: copy, tmdbID: fresh) { found.insert(key) }
            }
        }
        return found
    }

    /// The playlist's own answer for a name: its rows with their current TMDB ids. Empty on failure.
    private static func liveTitles(_ api: DispatcharrAPI, movies: Bool, title: String) async -> [MatchTitle] {
        do {
            if movies {
                for try await batch in api.searchVODMoviesStream(query: title) {
                    return batch.map { m in
                        MatchTitle(id: String(m.id), tmdbId: (m.tmdbID?.isEmpty ?? true) ? nil : m.tmdbID,
                                   cleanTitle: LibraryTitle.clean(m.title), year: m.year)
                    }
                }
            } else {
                for try await batch in api.searchVODSeriesStream(query: title) {
                    return batch.map { s in
                        MatchTitle(id: String(s.id), tmdbId: (s.tmdbID?.isEmpty ?? true) ? nil : s.tmdbID,
                                   cleanTitle: LibraryTitle.clean(s.name), year: s.year)
                    }
                }
            }
        } catch {}
        return []
    }
}
