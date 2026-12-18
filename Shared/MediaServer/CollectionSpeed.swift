import Foundation

/// Keys for the collection caches in VODCatalogStore. On a TV with 133,000 movies a holiday
/// collection took about 6 s to build, most of it the title-word match, and the result only changes
/// with the catalog, so the stamp (its size and newest row) is in every key: any import misses.
enum CollectionCacheKey {
    static func stamp(playlistKey: String, kind: String, count: Int64, newest: Int64) -> String {
        "\(playlistKey)|\(kind)|\(count)|\(newest)"
    }

    /// The title-word match depends only on the catalog and the words, so a rebuild for a few more
    /// tagged titles (the request server's, which land a moment after the first build) skips it.
    static func titleMatch(stamp: String, words: [String]) -> String {
        "title|\(stamp)|" + words.map { $0.lowercased() }.sorted().joined(separator: ",")
    }

    /// Whether `key` (a built list or a title match) was made from the catalog as `stamp` says it
    /// is now. One that was not can never be read again, so it is dropped rather than kept until
    /// the cap: each holds an id per title, about a megabyte on a 133,000 movie catalog.
    static func isCurrent(_ key: String, stamp: String) -> Bool {
        key.hasPrefix("built|\(stamp)|") || key.hasPrefix("title|\(stamp)|")
    }

    /// A whole built list: every input that changes which titles show or their order.
    static func built(stamp: String, sortRaw: String, tmdbIDs: Set<String>, strongWords: [String],
                      categoryWords: [String], hiddenGroups: Set<String>, hiddenTitleKeys: Set<String>) -> String {
        [
            "built", stamp, sortRaw,
            tmdbIDs.sorted().joined(separator: ","),
            strongWords.map { $0.lowercased() }.sorted().joined(separator: ","),
            categoryWords.map { $0.lowercased() }.sorted().joined(separator: ","),
            hiddenGroups.sorted().joined(separator: "\u{1F}"),
            hiddenTitleKeys.sorted().joined(separator: "\u{1F}"),
        ].joined(separator: "|")
    }
}

/// When the in-season holiday is built in the background, so its pill or tile opens at once.
enum CollectionWarmup {
    /// After the Movies tab first has titles, so the first screens load before it.
    static let startDelay: Duration = .seconds(5)
    /// How often a running build checks that nothing started playing.
    static let pollInterval: Duration = .milliseconds(500)
    /// How often a waiting warm-up checks that playback ended.
    static let waitInterval: Duration = .seconds(2)

    /// Any screen may be showing; never alongside playback.
    static func mayBuild(playing: Bool) -> Bool { !playing }
}

/// The Plex library indexed once, for badging a long list card by card as it draws. The same
/// rules as a single lookup: a TMDB id first, else a cleaned name and year that only one title has,
/// and never a title whose own TMDB id says it is another.
struct PlexCopyIndex {
    private let items: [ServerItem]
    private var byTMDB: [String: Int] = [:]
    /// "name|year" to the title's index, or -1 when two titles share it.
    private var byName: [String: Int] = [:]

    init(items: [ServerItem], clean: (String) -> String) {
        self.items = items
        for (i, item) in items.enumerated() {
            if let id = item.tmdbId, !id.isEmpty, byTMDB[id] == nil { byTMDB[id] = i }
            guard let year = item.year else { continue }
            let key = clean(item.title) + "|\(year)"
            byName[key] = byName[key] == nil ? i : -1
        }
    }

    func copy(tmdbId: String?, cleanTitle: String, year: Int?) -> ServerItem? {
        if let tmdbId, !tmdbId.isEmpty, let i = byTMDB[tmdbId] { return items[i] }
        guard let year, let i = byName[cleanTitle + "|\(year)"], i >= 0 else { return nil }
        let hit = items[i]
        if let tmdbId, !tmdbId.isEmpty, let theirs = hit.tmdbId, theirs != tmdbId { return nil }
        return hit
    }
}
