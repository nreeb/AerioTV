import SwiftUI

/// Which kind of Plex title a browse screen shows.
enum PlexKind { case movies, shows }

/// The Plex side of the Movies and TV Shows tabs: Continue Watching, requests that are ready,
/// recently added and the whole library. It sits above the playlist's own catalog, which is not
/// changed by it.
struct PlexBrowseView: View {
    let kind: PlexKind
    @ObservedObject private var m = MediaServerManager.shared
    @State private var playing: PlexPlayTarget?
    @State private var detail: ServerItem?
    @State private var query = ""
    /// The query once typing pauses, and the library sorted once per change of the library: the
    /// grid used to sort the whole Plex library on every body pass, so on every keystroke.
    @State private var settledQuery = ""
    @State private var sorted: [ServerItem] = []

    private var library: [ServerItem] { kind == .movies ? m.plexMovies : m.plexShows }
    private var filtered: [ServerItem] {
        let q = settledQuery.trimmingCharacters(in: .whitespaces)
        return q.isEmpty ? sorted : sorted.filter { $0.title.localizedCaseInsensitiveContains(q) }
    }
    private var libraryStamp: String { "\(library.count)|\(library.first?.ratingKey ?? "")|\(library.last?.ratingKey ?? "")" }
    private var continueHere: [PlexContinueEntry] {
        m.continueEntries.filter { kind == .movies ? !$0.isShow : $0.isShow }
    }
    private var recent: [ServerItem] { m.recentlyAdded.filter { kind == .movies ? $0.type == .movie : $0.type == .show } }
    private var requests: [OpenRequest] { m.openRequests.filter { $0.title.isMovie == (kind == .movies) } }

    var body: some View {
        ScrollView {
            LazyVStack(alignment: .leading, spacing: 22) {
                if m.libraryLoading && !m.libraryLoaded { ProgressView().frame(maxWidth: .infinity).padding(.top, 40) }
                continueRow
                requestsRow
                MSRow(title: "Recently Added", isEmpty: recent.isEmpty) {
                    ForEach(recent) { item in posterButton(item) }
                }
                if !library.isEmpty {
                    Text(kind == .movies ? "All Movies" : "All TV Shows")
                        .font(.title3.weight(.semibold))
                        .padding(.horizontal, msEdge)
                    LazyVGrid(columns: [GridItem(.adaptive(minimum: msPosterWidth), spacing: msRowSpacing, alignment: .top)], spacing: msRowSpacing) {
                        ForEach(filtered) { item in posterButton(item) }
                    }
                    .padding(.horizontal, msEdge)
                }
                RequestSearchRow(kind: kind, query: query)
                if m.libraryLoaded && library.isEmpty {
                    Text("Nothing from Plex is shown here. Check which libraries are chosen in Settings, Media Server.")
                        .foregroundStyle(.secondary)
                        .padding(msEdge)
                }
            }
            .padding(.vertical, 12)
        }
        .overlay(alignment: .top) { MSReadyBanner() }
        #if os(iOS)
        .searchable(text: $query, prompt: kind == .movies ? "Search Plex Movies" : "Search Plex Shows")
        #endif
        .task {
            await m.loadLibraryIfNeeded()
            await m.refreshRequests()
        }
        .task(id: libraryStamp) {
            let items = library
            sorted = await Task.detached(priority: .userInitiated) {
                items.sorted { $0.title.localizedStandardCompare($1.title) == .orderedAscending }
            }.value
        }
        .task(id: query) {
            if !query.isEmpty { try? await Task.sleep(for: .milliseconds(300)) }
            if !Task.isCancelled { settledQuery = query }
        }
        #if os(iOS)
        .refreshable { await m.reloadLibrary() }
        #endif
        .sheet(item: $detail) { item in
            NavigationStack { PlexDetailView(item: item) }
        }
        .fullScreenCover(item: $playing) { target in PlexPlayerView(target: target) }
    }

    @ViewBuilder private var continueRow: some View {
        MSRow(title: "Continue Watching", isEmpty: continueHere.isEmpty) {
            ForEach(continueHere) { entry in
                Button {
                    playing = PlexPlayTarget(item: entry.item, startMs: entry.item.viewOffsetMs)
                } label: {
                    MSPosterCard(imageURL: m.plexPoster(entry.thumb), headers: m.plexImageHeaders,
                                 title: entry.title, subtitle: entry.subtitle, progress: entry.progress)
                }
                .buttonStyle(MSPosterButtonStyle())
                .contextMenu {
                    // Every play action names where it plays from.
                    Button(entry.playLabel) {
                        playing = PlexPlayTarget(item: entry.item, startMs: entry.item.viewOffsetMs)
                    }
                    if entry.item.viewOffsetMs > 0 {
                        Button(ContinueLabels.fromBeginning(server: true, named: true)) {
                            playing = PlexPlayTarget(item: entry.item, startMs: 0)
                        }
                    }
                    Button("Details") { detail = entry.isShow ? showItem(for: entry) : entry.item }
                    Button("Remove from Continue Watching", role: .destructive) { m.hideFromContinue(entry) }
                }
            }
        }
    }

    @ViewBuilder private var requestsRow: some View {
        MSRow(title: "My Requests", isEmpty: requests.isEmpty || !m.mayRequest) {
            ForEach(requests, id: \.title.key) { r in
                let hit = m.plexItem(tmdbId: r.title.tmdbId, isMovie: r.title.isMovie)
                Button {
                    if let hit { detail = hit }
                } label: {
                    MSPosterCard(imageURL: m.posterURL(tmdbPath: r.title.posterPath),
                                 title: r.title.title, note: MSRequestCopy.label(r))
                }
                .buttonStyle(MSPosterButtonStyle())
                .contextMenu {
                    if RequestRules.isClearable(r.state) {
                        Button("Remove", role: .destructive) { m.dismissRequest(key: r.title.key) }
                    }
                }
            }
        }
    }

    private func showItem(for entry: PlexContinueEntry) -> ServerItem {
        m.plexShows.first { $0.ratingKey == entry.item.showKey } ?? entry.item
    }

    private func posterButton(_ item: ServerItem) -> some View {
        Button { detail = item } label: {
            MSPosterCard(imageURL: m.plexPoster(item.thumb), headers: m.plexImageHeaders,
                         title: item.title, subtitle: item.year.map(String.init))
        }
        .buttonStyle(MSPosterButtonStyle())
    }
}

/// A title's page: play or resume, watched state, episodes for a show, and asking for more.
struct PlexDetailView: View {
    @State var item: ServerItem
    /// Given where the playlist can be opened from, so its copy is offered too.
    var playlist: PlaylistLookup? = nil
    /// Set when "Play from Plex" was pressed for a show on another page.
    var autoPlay = false
    @State private var autoPlayed = false
    @State private var playlistCopy: VODDisplayItem?
    @ObservedObject private var m = MediaServerManager.shared
    @Environment(\.dismiss) private var dismiss
    @State private var episodes: [ServerItem] = []
    @State private var playing: PlexPlayTarget?
    @State private var seerrDetail: SeerrDetail?
    @State private var requestNote: String?

    private var isShow: Bool { item.type == .show }
    private var next: ServerItem? {
        PlexNextEpisode.pick(episodes)?.item
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                HStack(alignment: .top, spacing: 16) {
                    MSRemoteImage(url: m.plexPoster(item.thumb, width: 400), headers: m.plexImageHeaders)
                        .frame(width: msPosterWidth, height: msPosterHeight)
                        .clipShape(RoundedRectangle(cornerRadius: 10))
                    VStack(alignment: .leading, spacing: 8) {
                        Text(item.title).font(.title2.weight(.bold))
                        if let y = item.year { Text(String(y)).foregroundStyle(.secondary) }
                        if let s = item.summary { Text(s).font(.callout).lineLimit(8) }
                    }
                }
                actions
                if let note = nextEpisodeLine { Text(note).font(.callout).foregroundStyle(.secondary) }
                if let requestNote { Text(requestNote).font(.footnote).foregroundStyle(.secondary) }
                if isShow && !episodes.isEmpty { episodeList }
            }
            .padding(msEdge)
        }
        .navigationTitle(item.title)
        #if os(iOS)
        .navigationBarTitleDisplayMode(.inline)
        #endif
        .toolbar {
            ToolbarItem(placement: .cancellationAction) { Button("Close") { dismiss() } }
        }
        .task { await load() }
        .task(id: VODStore.shared.catalogRevision) { playlistCopy = await playlist?.copy(of: item) }
        .fullScreenCover(item: $playing) { PlexPlayerView(target: $0) }
    }

    @ViewBuilder private var actions: some View {
        VStack(alignment: .leading, spacing: 10) {
            // Every place this plays from, level with each other: the playlist first.
            HStack(spacing: 12) {
                if let copy = playlistCopy {
                    Button("Play from Playlist") {
                        dismiss()
                        playlist?.play(copy)
                    }
                    .buttonStyle(.borderedProminent)
                }
                if isShow {
                    if let n = next {
                        Button("\(n.viewOffsetMs > 0 ? "Resume" : "Play") S\(n.season ?? 0) E\(n.episode ?? 0) from Plex") {
                            playing = PlexPlayTarget(item: n, startMs: n.viewOffsetMs)
                        }
                        .buttonStyle(.borderedProminent)
                    }
                } else {
                    let resume = item.viewOffsetMs > 0 && !WatchRules.isWatched(positionMs: item.viewOffsetMs, durationMs: item.durationMs)
                    Button(resume ? "Resume from Plex" : "Play from Plex") {
                        playing = PlexPlayTarget(item: item, startMs: resume ? item.viewOffsetMs : 0)
                    }
                    .buttonStyle(.borderedProminent)
                }
            }
            if isShow {
                if let copy = playlistCopy {
                    Button("Episodes in Playlist") {
                        dismiss()
                        playlist?.open(copy)
                    }
                }
                if m.isInContinue(show: item.ratingKey) {
                    Button("Remove from Continue Watching", role: .destructive) {
                        m.hideFromContinue(show: item.ratingKey, lastViewedAt: item.lastViewedAt)
                    }
                }
            } else {
                if item.viewOffsetMs > 0 && !WatchRules.isWatched(positionMs: item.viewOffsetMs, durationMs: item.durationMs) {
                    Button("Play from Beginning") { playing = PlexPlayTarget(item: item, startMs: 0) }
                }
                if m.isInContinue(movie: item.ratingKey) {
                    Button("Remove from Continue Watching", role: .destructive) {
                        m.hideFromContinue(movie: item.ratingKey, lastViewedAt: item.lastViewedAt)
                    }
                }
            }
            if m.mayRequest, let d = seerrDetail, isShow, d.seasons.contains(where: { $0.requestable }) {
                Button("Request Missing Seasons") { Task { await requestMore(d) } }
            }
        }
    }

    private var nextEpisodeLine: String? {
        guard let n = seerrDetail?.nextEpisode else { return nil }
        let cal = Calendar.current
        let c = cal.dateComponents([.year, .month, .day], from: Date())
        let today = DayStamp(year: c.year ?? 1970, month: c.month ?? 1, day: c.day ?? 1)
        return NextEpisodeLabel.of(n, today: today) { day in
            var comps = DateComponents()
            comps.year = day.year; comps.month = day.month; comps.day = day.day
            guard let date = cal.date(from: comps) else { return "\(day.month)/\(day.day)" }
            return date.formatted(date: .abbreviated, time: .omitted)
        }
    }

    private var episodeList: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text("Episodes").font(.title3.weight(.semibold))
            ForEach(episodes) { ep in
                Button {
                    playing = PlexPlayTarget(item: ep, startMs: ep.viewOffsetMs)
                } label: {
                    HStack {
                        Text("S\(ep.season ?? 0) E\(ep.episode ?? 0)  \(ep.title)").lineLimit(1)
                        Spacer()
                        if ep.viewCount > 0 { Image(systemName: "checkmark.circle") }
                    }
                }
            }
        }
    }

    private func load() async {
        if let full = await m.fullItem(item.ratingKey) {
            var merged = full
            if merged.tmdbId == nil { merged.tmdbId = item.tmdbId }
            item = merged
        }
        if isShow { episodes = await m.episodes(of: item) }
        if autoPlay, !autoPlayed, let n = next {
            autoPlayed = true
            playing = PlexPlayTarget(item: n, startMs: n.viewOffsetMs)
        }
        if m.seerrConnected, let id = item.tmdbId.flatMap(Int.init) {
            seerrDetail = await m.detail(tmdbId: id, isMovie: !isShow)
        }
    }

    private func requestMore(_ d: SeerrDetail) async {
        let missing = d.seasons.filter(\.requestable).map(\.number)
        let result = await m.request(tmdbId: d.title.tmdbId, isMovie: false, seasons: missing)
        requestNote = MSRequestCopy.result(result)
        seerrDetail = await m.detail(tmdbId: d.title.tmdbId, isMovie: false)
    }
}
