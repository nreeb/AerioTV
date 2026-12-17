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

    private var copy: ServerItem? {
        let library = isMovie ? m.plexMovies : m.plexShows
        if let tmdbId, !tmdbId.isEmpty, let hit = library.first(where: { $0.tmdbId == tmdbId }) { return hit }
        let clean = LibraryTitle.clean(title)
        // A name alone must also agree on the year.
        return library.first { LibraryTitle.clean($0.title) == clean && year != nil && $0.year == year }
    }

    private var watchedLine: String? {
        guard let copy, isMovie else { return nil }
        if copy.viewCount > 0 { return "Watched in Plex" }
        return copy.viewOffsetMs > 0 ? "Part watched in Plex" : nil
    }

    var body: some View {
        HStack(spacing: 12) {
            if let copy {
                Button(isMovie ? "Play from Plex" : "Episodes on Plex") {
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
