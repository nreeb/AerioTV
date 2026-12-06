import Foundation

/// "Recommended for You": a small on-device scorer. No network, no account
/// data and nothing leaves the device; it re-ranks titles already in the
/// loaded catalog by how much they overlap with what this profile watched.
///
/// The same rules run on Android (Recommendations.kt) and Roku, so a change
/// here needs the same change there.
struct RecoTitle: Hashable, Sendable {
    /// Provider id of the title (VODDisplayItem.id).
    let key: String
    /// Lower-cased genre / category tokens.
    let tags: Set<String>
    let year: Int?
    /// 0...10 provider rating, nil when unknown.
    let rating: Double?
}

/// One thing the viewer did, already reduced to a weight.
struct RecoSignal: Sendable {
    let title: RecoTitle
    let weight: Double
    let ageDays: Double
}

enum Recommendations {
    /// Fewer usable signals than this and the row stays hidden.
    static let minSignals = 3
    static let defaultLimit = 20
    static let favoriteWeight = 1.0
    static let watchlistWeight = 0.3
    private static let halfLifeDays = 60.0
    private static let maxPerTagShare = 0.6

    /// Weight of a watch: finished counts most, a barely-started title little.
    static func watchWeight(positionMs: Int, durationMs: Int, finished: Bool) -> Double {
        if finished { return 1.0 }
        guard durationMs > 0 else { return 0 }
        let f = Double(positionMs) / Double(durationMs)
        if f >= 0.5 { return 0.8 }
        if f >= 0.1 { return 0.4 }
        return 0
    }

    /// "Action, Sci-Fi / Thriller | EN" -> [action, sci-fi, thriller, en].
    static func tokens(_ raw: String?...) -> Set<String> {
        var out = Set<String>()
        let separators = CharacterSet(charactersIn: ",/|;&")
        for r in raw {
            guard let r, !r.isEmpty else { continue }
            for part in r.components(separatedBy: separators) {
                let t = part.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
                if (2...40).contains(t.count) { out.insert(t) }
            }
        }
        return out
    }

    /// Ranks `candidates` best first. A candidate in `exclude` (watched, in
    /// progress, hidden, saved) never appears. Empty while there are fewer
    /// than `minSignals` usable signals.
    static func rank(signals: [RecoSignal], candidates: [RecoTitle],
                     exclude: Set<String>, limit: Int = defaultLimit) -> [RecoTitle] {
        let usable = signals.filter { $0.weight > 0 && !$0.title.tags.isEmpty }
        guard usable.count >= minSignals else { return [] }

        var tagWeight: [String: Double] = [:]
        var decadeWeight: [Int: Double] = [:]
        var total = 0.0
        for s in usable {
            let w = s.weight * exp(-log(2.0) * max(0, s.ageDays) / halfLifeDays)
            total += w
            for t in s.title.tags { tagWeight[t, default: 0] += w }
            if let y = s.title.year { decadeWeight[y / 10, default: 0] += w }
        }
        guard total > 0 else { return [] }

        struct Scored { let title: RecoTitle; let score: Double; let lead: String }
        var scored: [Scored] = []
        for c in candidates where !exclude.contains(c.key) && !c.tags.isEmpty {
            var best = 0.0
            var lead: String?
            var sum = 0.0
            for t in c.tags {
                guard let w = tagWeight[t] else { continue }
                sum += w
                if w > best { best = w; lead = t }
            }
            guard sum > 0, let lead else { continue }
            // sqrt: a title with many tags must not beat a tight match.
            var score = sum / total / Double(c.tags.count).squareRoot()
            if let y = c.year { score += 0.15 * (decadeWeight[y / 10] ?? 0) / total }
            if let r = c.rating, r > 0 { score += 0.2 * (min(r, 10) / 10) * score }
            scored.append(Scored(title: c, score: score, lead: lead))
        }
        scored.sort { $0.score != $1.score ? $0.score > $1.score : $0.title.key < $1.title.key }

        // Diversity: no single tag may own more than 60 % of the row.
        let cap = max(1, Int(Double(limit) * maxPerTagShare))
        var perTag: [String: Int] = [:]
        var out: [RecoTitle] = []
        for s in scored {
            let n = perTag[s.lead, default: 0]
            if n >= cap { continue }
            perTag[s.lead] = n + 1
            out.append(s.title)
            if out.count >= limit { break }
        }
        return out
    }
}
