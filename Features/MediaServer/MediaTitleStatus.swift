import SwiftUI

/// Under a playlist title's buttons: Plex's own copy to play, or a way to request one when it has
/// none. Draws nothing with neither connected.
struct MediaTitleStatus: View {
    let isMovie: Bool
    let title: String
    let year: Int?
    let tmdbId: String?
    @ObservedObject private var m = MediaServerManager.shared
    @State private var requestable: SeerrTitle?
    @State private var showing: SeerrTitle?
    @State private var playing: PlexPlayTarget?
    @State private var episodes: ServerItem?

    private var copy: ServerItem? { m.plexCopy(isMovie: isMovie, title: title, year: year, tmdbId: tmdbId) }

    private var watchedLine: String? {
        guard let copy, isMovie else { return nil }
        if copy.viewCount > 0 { return "Watched in Plex" }
        return copy.viewOffsetMs > 0 ? "Part watched in Plex" : nil
    }

    var body: some View {
        HStack(spacing: 12) {
            if let copy {
                Button(!isMovie ? "Episodes on Plex"
                       : (copy.viewOffsetMs > 0 && copy.viewCount == 0 ? "Resume from Plex" : "Watch from Plex")) {
                    if isMovie { playing = PlexPlayTarget(item: copy, startMs: copy.viewOffsetMs) } else { episodes = copy }
                }
                .buttonStyle(.bordered)
            }
            if let watchedLine {
                Label(watchedLine, systemImage: "checkmark.circle")
                    .font(.callout)
                    .foregroundStyle(.secondary)
            }
            if let requestable {
                Button("Request") { showing = requestable }
                    .buttonStyle(.bordered)
            }
        }
        .task(id: "\(title)|\(tmdbId ?? "")|\(m.libraryLoaded)") { await load() }
        .sheet(item: $showing) { title in NavigationStack { SeerrTitleView(title: title) } }
        .sheet(item: $episodes) { item in NavigationStack { PlexDetailView(item: item) } }
        .fullScreenCover(item: $playing) { PlexPlayerView(target: $0) }
    }

    private func load() async {
        requestable = nil
        await m.loadLibraryIfNeeded()
        guard m.seerrConnected, copy == nil else { return }
        var id = tmdbId.flatMap(Int.init)
        if id == nil { id = await m.findTmdbId(isMovie: isMovie, title: title, year: year) }
        guard let id, let detail = await m.detail(tmdbId: id, isMovie: isMovie) else { return }
        let status = detail.title.status
        if status == .unknown || status == .deleted { requestable = detail.title }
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

    /// The For You badge for a playlist card in search results and filters. Nil with no server set up.
    func libraryBadge(_ item: VODDisplayItem) -> String? {
        guard seerrConnected || !plexMovies.isEmpty || !plexShows.isEmpty else { return nil }
        let isMovie = item.type == .movie
        let copy = plexCopy(isMovie: isMovie, title: VODDisplayItem.strippingTrailingYears(item.name),
                            year: Int(item.releaseYear), tmdbId: isMovie ? item.movie?.tmdbID : item.series?.tmdbID)
        return SourceBadge.of(onPlex: copy != nil, inPlaylist: true)
    }
}
