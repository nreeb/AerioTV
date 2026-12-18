import Foundation

// Decisions behind the For You view. Ported from the Android app (core/media/state/BadgeKind.kt,
// core/media/seerr/Brand.kt, core/media/RecentArrivals.kt).

/// Which color a status badge on a poster takes, from the words on it.
enum BadgeKind: Sendable, Equatable {
    case request, requested, downloading, available, playlist, other

    static func of(_ note: String) -> BadgeKind {
        if note == "Request" { return .request }
        if note == "Requested" { return .requested }
        if note == "In Playlist" { return .playlist }
        if note.hasPrefix("Downloading") || note.hasSuffix("%") { return .downloading }
        if note.contains("Plex") || note.hasSuffix("Available") || note == "Ready" || note.hasPrefix("New") { return .available }
        return .other
    }
}

/// A movie studio or TV network to filter by. `id` is TMDB's.
struct Brand: Sendable, Equatable, Identifiable {
    let id: Int
    let label: String
    let isStudio: Bool

    static let studios: [Brand] = [
        (2, "Disney"), (3, "Pixar"), (420, "Marvel Studios"), (174, "Warner Bros."), (33, "Universal"),
        (4, "Paramount"), (34, "Sony Pictures"), (127928, "20th Century Studios"),
        (521, "DreamWorks Animation"), (1, "Lucasfilm"), (41077, "A24"), (1632, "Lionsgate"),
    ].map { Brand(id: $0.0, label: $0.1, isStudio: true) }

    static let networks: [Brand] = [
        (213, "Netflix"), (1024, "Prime Video"), (2739, "Disney+"), (49, "HBO"), (453, "Hulu"),
        (2552, "Apple TV+"), (4330, "Paramount+"), (3353, "Peacock"), (6, "NBC"), (16, "CBS"), (2, "ABC"),
        (19, "FOX"), (174, "AMC"), (318, "Starz"), (71, "The CW"), (4, "BBC One"),
    ].map { Brand(id: $0.0, label: $0.1, isStudio: false) }

    static func of(movies: Bool) -> [Brand] { movies ? studios : networks }

    /// The built-in studio or network called `name`, ignoring case.
    static func named(_ name: String, movies: Bool) -> Brand? {
        let wanted = name.trimmingCharacters(in: .whitespaces)
        return of(movies: movies).first { $0.label.caseInsensitiveCompare(wanted) == .orderedSame }
    }
}

/// Turns what the server added lately into one entry per movie or show.
enum RecentArrivals {
    private static let windowSec: Int64 = 30 * 24 * 60 * 60

    struct Arrival: Sendable, Equatable {
        /// The movie, or the show of an added episode.
        let ratingKey: String
        let label: String
    }

    /// Newest first. A show says "New Season" when a later season's first episode arrived.
    static func of(_ items: [ServerItem], nowSec: Int64, max: Int) -> [Arrival] {
        var order: [String] = []
        var groups: [String: [ServerItem]] = [:]
        for item in items.filter({ $0.addedAt > nowSec - windowSec }).sorted(by: { $0.addedAt > $1.addedAt }) {
            guard let key = item.type == .episode ? item.showKey : item.ratingKey else { continue }
            if groups[key] == nil { order.append(key) }
            groups[key, default: []].append(item)
        }
        return order.prefix(max).map { key in
            let group = groups[key] ?? []
            let label: String
            if group.first?.type != .episode { label = "New" }
            else if group.contains(where: { $0.episode == 1 && ($0.season ?? 0) > 1 }) { label = "New Season" }
            else if group.contains(where: { $0.episode == 1 && $0.season == 1 }) { label = "New" }
            else { label = "New Episodes" }
            return Arrival(ratingKey: key, label: label)
        }
    }
}

/// Which request server titles to suggest, and in what order.
enum Suggestions {
    /// One list from several, best first: a title named by more of the lists ranks higher, then the
    /// earlier it was named. Blocked titles and those already owned are left out.
    static func rank(_ lists: [[SeerrTitle]], owned: Set<Int>, max: Int) -> [SeerrTitle] {
        var order: [Int] = []
        var count: [Int: Int] = [:]
        var first: [Int: SeerrTitle] = [:]
        // Across the lists a place at a time, so one long list does not fill the row.
        for place in 0..<(lists.map(\.count).max() ?? 0) {
            for list in lists where place < list.count {
                let title = list[place]
                if owned.contains(title.tmdbId) || title.status == .blocklisted { continue }
                if first[title.tmdbId] == nil { first[title.tmdbId] = title; order.append(title.tmdbId) }
                count[title.tmdbId, default: 0] += 1
            }
        }
        let sorted = order.enumerated().sorted { a, b in
            let ca = count[a.element] ?? 0, cb = count[b.element] ?? 0
            return ca != cb ? ca > cb : a.offset < b.offset
        }
        return sorted.prefix(max).compactMap { first[$0.element] }
    }
}

/// The Browse view's words, the same in every AerioTV app.
enum BrowseCopy {
    static let view = "Browse"
    /// The views of the Movies and TV Shows tabs, as text tabs with an underline.
    static let viewTabs = ["For You", "Library", "Browse"]
    /// The holiday in season beside the tabs: a shortcut into Library, never a selected tab.
    static func seasonShortcut(emoji: String, label: String) -> String { "\(emoji) \(label) →" }
    static let browseBy = "Browse by"
    static let thisSeason = "This season"
    static let collections = "Collections"
    static func brandsTitle(movies: Bool) -> String { movies ? "Studios" : "Networks" }
    /// "Christmas 48" on the chip of a picked collection; the label alone while it is still counting.
    static func chip(_ label: String, count: Int?) -> String { count.map { "\(label) \($0)" } ?? label }
}
