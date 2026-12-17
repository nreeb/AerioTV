import SwiftUI

/// The Discover tab: what is trending and popular on the request server, search, and a page per
/// title to request it. Shown only while Seerr is connected.
struct DiscoverView: View {
    @ObservedObject private var m = MediaServerManager.shared
    @State private var segment = 0
    @State private var query = ""
    @State private var results: [SeerrTitle] = []
    @State private var searching = false
    @State private var selected: SeerrTitle?
    @State private var plexSelected: ServerItem?

    private var rows: [DiscoverRow] { segment == 0 ? m.discoverMovies : m.discoverShows }

    var body: some View {
        NavigationStack {
            ScrollView {
                LazyVStack(alignment: .leading, spacing: 22) {
                    Picker("Kind", selection: $segment) {
                        Text("Movies").tag(0)
                        Text("TV Shows").tag(1)
                    }
                    .pickerStyle(.segmented)
                    .padding(.horizontal, msEdge)

                    if !query.trimmingCharacters(in: .whitespaces).isEmpty {
                        searchResults
                    } else {
                        requestRows
                        ForEach(rows) { row in
                            MSRow(title: row.title, isEmpty: row.items.isEmpty) {
                                ForEach(row.items) { title in card(title) }
                            }
                        }
                        if m.discoverLoading && rows.isEmpty { ProgressView().frame(maxWidth: .infinity) }
                    }
                }
                .padding(.vertical, 12)
            }
            .navigationTitle("Discover")
            .overlay(alignment: .top) { MSReadyBanner() }
            .searchable(text: $query, prompt: "Search Movies and TV Shows")
            .task(id: query) { await runSearch() }
            .task { await m.refreshDiscover(); await m.refreshRequests() }
            #if os(iOS)
            .refreshable { await m.refreshDiscover(); await m.refreshRequests(force: true) }
            #endif
            .sheet(item: $selected) { title in
                NavigationStack { SeerrTitleView(title: title) }
            }
        }
    }

    @ViewBuilder private var searchResults: some View {
        if searching { ProgressView().frame(maxWidth: .infinity) }
        LazyVGrid(columns: [GridItem(.adaptive(minimum: msPosterWidth), spacing: msRowSpacing, alignment: .top)], spacing: msRowSpacing) {
            ForEach(results) { title in card(title) }
        }
        .padding(.horizontal, msEdge)
        if !searching && results.isEmpty {
            Text("No results.").foregroundStyle(.secondary).padding(msEdge)
        }
    }

    @ViewBuilder private var requestRows: some View {
        let ready = m.openRequests.filter { $0.state == .ready && $0.title.isMovie == (segment == 0) }
        let open = m.openRequests.filter { $0.state != .ready && $0.title.isMovie == (segment == 0) }
        MSRow(title: "Ready to Watch", isEmpty: ready.isEmpty) {
            ForEach(ready, id: \.title.key) { r in requestCard(r) }
        }
        MSRow(title: "My Requests", isEmpty: open.isEmpty) {
            ForEach(open, id: \.title.key) { r in requestCard(r) }
        }
    }

    private func requestCard(_ r: OpenRequest) -> some View {
        Button {
            selected = SeerrTitle(tmdbId: r.title.tmdbId, isMovie: r.title.isMovie, title: r.title.title, year: r.title.year,
                                  posterPath: r.title.posterPath, overview: nil, status: .unknown, download: nil)
        } label: {
            MSPosterCard(imageURL: m.posterURL(tmdbPath: r.title.posterPath), title: r.title.title, note: MSRequestCopy.label(r))
        }
        .buttonStyle(MSPosterButtonStyle())
        .contextMenu {
            if RequestRules.isClearable(r.state) {
                Button("Remove", role: .destructive) { m.dismissRequest(key: r.title.key) }
            }
        }
    }

    private func card(_ title: SeerrTitle) -> some View {
        let onServer = m.plexItem(tmdbId: title.tmdbId, isMovie: title.isMovie) != nil
        let badge = onServer ? "In Plex" : DiscoverBadge.of(status: title.status, download: title.download)
        return Button { selected = title } label: {
            MSPosterCard(imageURL: m.posterURL(tmdbPath: title.posterPath), title: title.title,
                         subtitle: title.year.map(String.init), note: badge)
        }
        .buttonStyle(MSPosterButtonStyle())
    }

    private func runSearch() async {
        let q = query.trimmingCharacters(in: .whitespaces)
        guard q.count >= 2 else { results = []; return }
        // Wait for a pause in typing.
        try? await Task.sleep(nanoseconds: 400_000_000)
        if Task.isCancelled { return }
        searching = true
        let found = await m.search(q)
        if Task.isCancelled { return }
        results = found.filter { segment == 0 ? $0.isMovie : !$0.isMovie }
        searching = false
    }
}

/// One title on the request server: its state, a Request button, and for shows each season.
struct SeerrTitleView: View {
    let title: SeerrTitle
    @ObservedObject private var m = MediaServerManager.shared
    @Environment(\.dismiss) private var dismiss
    @State private var detail: SeerrDetail?
    @State private var note: String?
    @State private var busy = false
    @State private var playing: PlexPlayTarget?

    private var current: SeerrTitle { detail?.title ?? title }
    private var plexHit: ServerItem? { m.plexItem(tmdbId: title.tmdbId, isMovie: title.isMovie) }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                HStack(alignment: .top, spacing: 16) {
                    MSRemoteImage(url: m.posterURL(tmdbPath: current.posterPath))
                        .frame(width: msPosterWidth, height: msPosterHeight)
                        .clipShape(RoundedRectangle(cornerRadius: 10))
                    VStack(alignment: .leading, spacing: 8) {
                        Text(current.title).font(.title2.weight(.bold))
                        if let y = current.year { Text(String(y)).foregroundStyle(.secondary) }
                        if let o = current.overview { Text(o).font(.callout).lineLimit(8) }
                    }
                }
                actionArea
                if let line = nextLine { Text(line).font(.callout).foregroundStyle(.secondary) }
                if let note { Text(note).font(.footnote).foregroundStyle(.secondary) }
                if !title.isMovie, let seasons = detail?.seasons, !seasons.isEmpty { seasonList(seasons) }
            }
            .padding(msEdge)
        }
        .toolbar { ToolbarItem(placement: .cancellationAction) { Button("Close") { dismiss() } } }
        .task { detail = await m.detail(tmdbId: title.tmdbId, isMovie: title.isMovie) }
        .fullScreenCover(item: $playing) { PlexPlayerView(target: $0) }
    }

    private var action: TitleAction {
        TitleActions.of(playable: plexHit != nil, status: current.status, download: current.download)
    }

    @ViewBuilder private var actionArea: some View {
        switch action {
        case .play(let more):
            if let hit = plexHit {
                Button("Play") { playing = PlexPlayTarget(item: hit, startMs: hit.viewOffsetMs) }
                    .buttonStyle(.borderedProminent)
            }
            if more { requestButton(title.isMovie ? "Request" : "Request Missing Seasons", seasons: missingSeasons) }
        case .request:
            if !title.isMovie, let d = detail, !d.seasons.contains(where: { $0.requestable }) {
                Text("Nothing Left to Request").foregroundStyle(.secondary)
            } else {
                requestButton(title.isMovie ? "Request" : "Request All Seasons", seasons: title.isMovie ? nil : missingSeasons)
            }
        case .requested:
            Text("Requested").foregroundStyle(.secondary)
        case .downloading(let percent, let finishes):
            Text(DownloadEta.label(percent: percent, finishesAt: finishes, now: Date())).foregroundStyle(.secondary)
        case .notInLibraryYet:
            Text("Available. It will show up in Plex soon.").foregroundStyle(.secondary)
        case .unavailable:
            EmptyView()
        }
    }

    private var missingSeasons: [Int]? {
        guard let d = detail else { return nil }
        let nums = d.seasons.filter(\.requestable).map(\.number)
        return nums.isEmpty ? nil : nums
    }

    private func requestButton(_ label: String, seasons: [Int]?) -> some View {
        Button(busy ? "Sending" : label) {
            busy = true
            Task {
                let result = await m.request(tmdbId: title.tmdbId, isMovie: title.isMovie, seasons: seasons)
                note = MSRequestCopy.result(result)
                detail = await m.detail(tmdbId: title.tmdbId, isMovie: title.isMovie)
                busy = false
            }
        }
        .buttonStyle(.borderedProminent)
        .disabled(busy)
    }

    private func seasonList(_ seasons: [SeerrSeason]) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Seasons").font(.title3.weight(.semibold))
            ForEach(seasons, id: \.number) { s in
                HStack {
                    Text("Season \(s.number)")
                    Spacer()
                    if s.available { Text("Available").foregroundStyle(.secondary) }
                    else if s.requested { Text("Requested").foregroundStyle(.secondary) }
                    else {
                        Button("Request") {
                            Task {
                                let r = await m.request(tmdbId: title.tmdbId, isMovie: false, seasons: [s.number])
                                note = MSRequestCopy.result(r)
                                detail = await m.detail(tmdbId: title.tmdbId, isMovie: false)
                            }
                        }
                    }
                }
            }
        }
    }

    private var nextLine: String? {
        guard let n = detail?.nextEpisode else { return nil }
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
}
