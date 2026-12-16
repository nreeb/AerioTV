import Foundation

/// A title from either side. `cleanTitle` is the folded name both sides are compared by.
struct MatchTitle: Sendable, Equatable {
    let id: String
    let tmdbId: String?
    let cleanTitle: String
    let year: Int?
}

/// Which playlist rows are the same title as a server item, and which server items stand alone.
struct MatchResult: Sendable, Equatable {
    /// Playlist item key to server item id.
    let links: [String: String]
    /// Server items the playlist does not have, one per title.
    let serverOnly: [String]
}

/// Pairs server titles with playlist titles. A wrong pair would play a different film, so anything
/// ambiguous stays unpaired and simply shows twice.
enum TitleMatcher {
    static func match(server: [MatchTitle], playlist: [MatchTitle]) -> MatchResult {
        // The same film in two server libraries is one title.
        var seenKeys = Set<String>()
        let unique = server.filter { seenKeys.insert($0.tmdbId.map { "t:\($0)" } ?? "id:\($0.id)").inserted }
        var byTmdb: [String: MatchTitle] = [:]
        for t in unique { if let id = t.tmdbId, byTmdb[id] == nil { byTmdb[id] = t } }
        var links: [String: String] = [:]
        for row in playlist {
            guard let id = row.tmdbId, let hit = byTmdb[id] else { continue }
            links[row.id] = hit.id
        }
        // Title and year only for playlist rows without an id, and only one row to one item.
        struct Name: Hashable { let title: String; let year: Int }
        var serverByName: [Name: [MatchTitle]] = [:]
        for t in unique { if let y = t.year, !t.cleanTitle.isEmpty { serverByName[Name(title: t.cleanTitle, year: y), default: []].append(t) } }
        var rowsByName: [Name: [MatchTitle]] = [:]
        for r in playlist where r.tmdbId == nil { if let y = r.year { rowsByName[Name(title: r.cleanTitle, year: y), default: []].append(r) } }
        for (name, rows) in rowsByName {
            guard let item = serverByName[name], item.count == 1, rows.count == 1 else { continue }
            links[rows[0].id] = item[0].id
        }
        let linked = Set(links.values)
        return MatchResult(links: links, serverOnly: unique.map(\.id).filter { !linked.contains($0) })
    }
}
