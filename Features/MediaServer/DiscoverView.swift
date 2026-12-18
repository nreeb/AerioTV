import SwiftUI

/// One title on the request server: its state, a Request button, and for shows each season.
struct SeerrTitleView: View {
    let title: SeerrTitle
    var playlist: PlaylistLookup? = nil
    @State private var copy: VODDisplayItem?
    @ObservedObject private var m = MediaServerManager.shared
    @Environment(\.dismiss) private var dismiss
    @State private var detail: SeerrDetail?
    @State private var note: String?
    @State private var busy = false
    @State private var playing: PlexPlayTarget?
    @State private var episodes: ServerItem?
    @State private var startsEpisode = false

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
                // Every place this can be watched from, then what can be asked for.
                HStack(spacing: 12) {
                    if let copy {
                        Button("Play from Playlist") {
                            dismiss()
                            playlist?.play(copy)
                        }
                        .buttonStyle(.borderedProminent)
                    }
                    if case .play = action, let hit = plexHit {
                        Button(!title.isMovie ? "Play from Plex"
                               : (hit.viewOffsetMs > 0 && hit.viewCount == 0 ? "Resume from Plex" : "Play from Plex")) {
                            if title.isMovie {
                                playing = PlexPlayTarget(item: hit, startMs: hit.viewOffsetMs)
                            } else {
                                startsEpisode = true
                                episodes = hit
                            }
                        }
                        .buttonStyle(.borderedProminent)
                    }
                }
                if !title.isMovie {
                    HStack(spacing: 12) {
                        if let copy {
                            Button("Episodes in Playlist") {
                                dismiss()
                                playlist?.open(copy)
                            }
                        }
                        if case .play = action, let hit = plexHit {
                            Button("Episodes on Plex") {
                                startsEpisode = false
                                episodes = hit
                            }
                        }
                    }
                    .buttonStyle(.bordered)
                }
                actionArea
                if let line = nextLine { Text(line).font(.callout).foregroundStyle(.secondary) }
                if let note { Text(note).font(.footnote).foregroundStyle(.secondary) }
                if !title.isMovie, let seasons = detail?.seasons, !seasons.isEmpty { seasonList(seasons) }
            }
            .padding(msEdge)
        }
        .toolbar { ToolbarItem(placement: .cancellationAction) { Button("Close") { dismiss() } } }
        .task(id: VODStore.shared.catalogRevision) {
            copy = await playlist?.copies(of: [title], movies: title.isMovie)[title.tmdbId]
            detail = await m.detail(tmdbId: title.tmdbId, isMovie: title.isMovie)
        }
        .sheet(item: $episodes) { item in NavigationStack { PlexDetailView(item: item, playlist: playlist?.closing { episodes = nil; dismiss() }, autoPlay: startsEpisode) } }
        .fullScreenCover(item: $playing) { PlexPlayerView(target: $0) }
    }

    private var action: TitleAction {
        TitleActions.of(playable: plexHit != nil, status: current.status, download: current.download)
    }

    @ViewBuilder private var actionArea: some View {
        // A child's profile is never asked to request, wherever this page was opened from.
        if m.mayRequest { requestArea }
    }

    @ViewBuilder private var requestArea: some View {
        switch action {
        case .play(let more):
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
                    if s.available { Text(SourceBadge.plex).foregroundStyle(.secondary) }
                    else if s.requested { Text("Requested").foregroundStyle(.secondary) }
                    else if m.mayRequest {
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
