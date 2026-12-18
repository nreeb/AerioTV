import SwiftUI

/// Plex's play button for a playlist title, drawn beside the playlist's own so the two sit level:
/// the movie, or for a show its next episode. Draws nothing when Plex does not have the title.
struct PlexSourceButton<Content: View>: View {
    let isMovie: Bool
    let title: String
    let year: Int?
    let tmdbId: String?
    /// The caller draws the button, so it matches the playlist button next to it.
    @ViewBuilder let button: (String, @escaping () -> Void) -> Content
    @ObservedObject private var m = MediaServerManager.shared
    @State private var next: ServerItem?
    @State private var playing: PlexPlayTarget?

    private var copy: ServerItem? { m.plexCopy(isMovie: isMovie, title: title, year: year, tmdbId: tmdbId) }

    var body: some View {
        Group {
            if let copy, isMovie {
                let resume = copy.viewOffsetMs > 0 && copy.viewCount == 0
                button(resume ? DetailCopy.withTimeLeft("Resume from Plex", positionMs: copy.viewOffsetMs, durationMs: copy.durationMs)
                              : "Play from Plex") {
                    playing = PlexPlayTarget(item: copy, startMs: copy.viewOffsetMs)
                }
            } else if copy != nil, let next {
                button("\(next.viewOffsetMs > 0 ? "Resume" : "Play") S\(next.season ?? 0) E\(next.episode ?? 0) from Plex") {
                    playing = PlexPlayTarget(item: next, startMs: next.viewOffsetMs)
                }
            }
        }
        .task(id: "\(title)|\(copy?.ratingKey ?? "")|\(playing == nil)") {
            await m.loadLibraryIfNeeded()
            if !isMovie, let copy, playing == nil { next = PlexNextEpisode.pick(await m.episodes(of: copy))?.item }
        }
        .fullScreenCover(item: $playing) { PlexPlayerView(target: $0) }
    }
}

/// Under a playlist title's buttons: a show's Plex episodes, or a way to request a title Plex lacks.
/// Draws nothing with neither connected.
struct MediaTitleStatus: View {
    let isMovie: Bool
    let title: String
    let year: Int?
    let tmdbId: String?
    @ObservedObject private var m = MediaServerManager.shared
    @State private var requestable: SeerrTitle?
    @State private var showing: SeerrTitle?
    @State private var episodes: ServerItem?

    private var copy: ServerItem? { m.plexCopy(isMovie: isMovie, title: title, year: year, tmdbId: tmdbId) }

    private var watchedLine: String? {
        guard let copy, isMovie else { return nil }
        if copy.viewCount > 0 { return "Watched in Plex" }
        return copy.viewOffsetMs > 0 ? "Part watched in Plex" : nil
    }

    var body: some View {
        HStack(spacing: 12) {
            if let copy, !isMovie {
                Button("Episodes on Plex") { episodes = copy }
                    .buttonStyle(.bordered)
            }
            // A line rather than a button: there is nothing to press while it comes down.
            if copy == nil, let tag = m.downloadTag(isMovie: isMovie, title: title, year: year, tmdbId: tmdbId.flatMap(Int.init)) {
                Text(tag.replacingOccurrences(of: "Downloading", with: "Downloading to Plex"))
                    .font(.callout)
                    .foregroundStyle(.secondary)
            }
            if let watchedLine {
                Label(watchedLine, systemImage: "checkmark.circle")
                    .font(.callout)
                    .foregroundStyle(.secondary)
            }
            if let requestable, m.mayRequest {
                // The playlist already plays it, so the ask is to have it on Plex too. Never on a
                // child's profile.
                Button(DetailCopy.getOnServer) { showing = requestable }
                    .buttonStyle(.bordered)
            }
        }
        .task(id: "\(title)|\(tmdbId ?? "")|\(m.libraryLoaded)") { await load() }
        .sheet(item: $showing) { title in NavigationStack { SeerrTitleView(title: title) } }
        .sheet(item: $episodes) { item in NavigationStack { PlexDetailView(item: item) } }
    }

    private func load() async {
        requestable = nil
        await m.loadLibraryIfNeeded()
        guard m.mayRequest, copy == nil else { return }
        var id = tmdbId.flatMap(Int.init)
        if id == nil { id = await m.findTmdbId(isMovie: isMovie, title: title, year: year) }
        guard let id, let detail = await m.detail(tmdbId: id, isMovie: isMovie) else { return }
        let status = detail.title.status
        if status == .unknown || status == .deleted { requestable = detail.title }
    }
}

/// A playlist title page's badges: where it plays from, then a download on its way. The same names
/// and colors as the posters. Draws nothing with no media server or request server set up.
struct PlaylistTitleBadges: View {
    let isMovie: Bool
    let title: String
    let year: Int?
    let tmdbId: String?
    @ObservedObject private var m = MediaServerManager.shared

    var body: some View {
        if m.seerrConnected || !m.plexMovies.isEmpty || !m.plexShows.isEmpty {
            let copy = m.plexCopy(isMovie: isMovie, title: title, year: year, tmdbId: tmdbId)
            let source = DetailCopy.sourceBadge(onServer: copy != nil, inPlaylist: true)
            let status = copy == nil ? m.downloadTag(isMovie: isMovie, title: title, year: year, tmdbId: tmdbId.flatMap(Int.init)) : nil
            DetailBadgeRow(badges: [source] + (status.map { [$0] } ?? []))
        }
    }
}

/// Pills in the poster badge colors: a faint fill of the hue behind ink at full strength.
struct DetailBadgeRow: View {
    let badges: [String]

    var body: some View {
        HStack(spacing: 8) {
            ForEach(badges, id: \.self) { text in
                let hue = Self.hue(text)
                Text(text)
                    .font(.caption.weight(.bold))
                    .foregroundStyle(hue)
                    .padding(.horizontal, 10)
                    .padding(.vertical, 4)
                    .background(hue.opacity(0.2), in: RoundedRectangle(cornerRadius: 6, style: .continuous))
            }
        }
    }

    static func hue(_ text: String) -> Color {
        func rgb(_ v: UInt32) -> Color {
            Color(red: Double((v >> 16) & 0xFF) / 255, green: Double((v >> 8) & 0xFF) / 255, blue: Double(v & 0xFF) / 255)
        }
        if text == "Request" || text.hasPrefix("Not on") { return rgb(0x8CC4FF) }
        if text == "Requested" { return rgb(0xFFC24D) }
        if text.hasPrefix("Downloading") { return rgb(0xC4B0FF) }
        if text == SourceBadge.playlist { return rgb(0x5FE0D9) }
        if text.contains("Plex") { return rgb(0x5BE39A) }
        return .secondary
    }
}

/// Add to or take off the Watchlist from a title's own page. The caller draws the button so it
/// matches the ones beside it; the label follows the list.
struct TitleWatchlistButton<Content: View>: View {
    let item: VODDisplayItem
    @ViewBuilder let button: (String, String, @escaping () -> Void) -> Content
    @State private var on = false

    var body: some View {
        button(on ? "On Watchlist" : "Watchlist", on ? "bookmark.fill" : "bookmark") {
            WatchlistManager.toggle(item)
            on = WatchlistManager.contains(item)
        }
        .onAppear { on = WatchlistManager.contains(item) }
    }
}

extension MediaServerManager {
    /// The media server's copy of a playlist title, by TMDB id, else by name and year.
    func plexCopy(isMovie: Bool, title: String, year: Int?, tmdbId: String?) -> ServerItem? {
        let library = isMovie ? plexMovies : plexShows
        if let tmdbId, !tmdbId.isEmpty, let hit = library.first(where: { $0.tmdbId == tmdbId }) { return hit }
        let clean = LibraryTitle.clean(title)
        // A name alone must also agree on the year.
        guard year != nil else { return nil }
        let named = library.filter { $0.year == year && LibraryTitle.clean($0.title) == clean }
        // One film under that name, and not one that says it is another.
        guard named.count == 1, let hit = named.first else { return nil }
        if let tmdbId, !tmdbId.isEmpty, let theirs = hit.tmdbId, theirs != tmdbId { return nil }
        return hit
    }

    /// "Downloading 31%" while a title this person asked for is on its way. Matched by TMDB id when the
    /// card has one, else by name and year.
    func downloadTag(isMovie: Bool, title: String, year: Int?, tmdbId: Int? = nil) -> String? {
        let name = LibraryTitle.clean(title)
        let match = openRequests.first { request in
            guard request.state == .downloading, request.title.isMovie == isMovie else { return false }
            if let tmdbId { return request.title.tmdbId == tmdbId }
            return year != nil && request.title.year == year && LibraryTitle.clean(request.title.title) == name
        }
        guard let match else { return nil }
        return match.percent.map { "Downloading \($0)%" } ?? "Downloading"
    }

    func downloadTag(_ item: VODDisplayItem) -> String? {
        downloadTag(isMovie: item.type == .movie, title: VODDisplayItem.strippingTrailingYears(item.name),
                    year: Int(item.releaseYear))
    }

    /// The For You badge for a playlist card in search results and filters. Nil with no server set up.
    func libraryBadge(_ item: VODDisplayItem) -> String? {
        guard seerrConnected || !plexMovies.isEmpty || !plexShows.isEmpty else { return nil }
        let isMovie = item.type == .movie
        // Called for each card as the grid draws it; a 2,600-title collection used to scan the
        // whole Plex library per card, so the lookup goes through an index built once.
        let copy = plexCopyIndex(isMovie: isMovie).copy(
            tmdbId: isMovie ? item.movie?.tmdbID : item.series?.tmdbID,
            cleanTitle: LibraryTitle.clean(VODDisplayItem.strippingTrailingYears(item.name)),
            year: Int(item.releaseYear))
        return SourceBadge.of(onPlex: copy != nil, inPlaylist: true)
    }
}
