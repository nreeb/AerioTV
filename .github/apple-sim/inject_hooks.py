#!/usr/bin/env python3
"""FORK-ONLY (Apple Simulation). Adds CI-only test hooks to the runner's checkout.

Run on the runner just before building. It edits the Swift sources IN THAT
CHECKOUT ONLY; nothing it writes is ever committed. Each hook is applied only
when its anchor is found exactly once, so branches without a feature (for
example `main`, which has no Plex/Seerr code) just skip that hook.

Hooks (all read launch arguments; a `-key value` pair lands in UserDefaults):
  playlist  -uiTestM3U <url> [-uiTestEPG <url>]  start with that one M3U playlist
  media     -uiTestPlexServer <url>  signed in to Plex with that server
            -uiTestSeerr <url>       connected to that Seerr
            -uiTestPlexTV <url>      plex.tv / clients / discover calls go there
            -uiTestTMDBImages <url>  TMDB poster/backdrop/logo images come from there
            -uiTestMediaSubTab For You|Library|Browse   first view of Movies / TV Shows
  title     -uiTestOpenTitle server:<key>|servermovie:<key>|playlist:<key>   open one title page

Writes the names of the applied hooks to .apple-sim-hooks (one per line).
"""
import pathlib
import sys

applied = []


def patch(path, anchor, replacement, label):
    p = pathlib.Path(path)
    if not p.exists():
        print(f"skip {label}: {path} not on this branch")
        return False
    s = p.read_text()
    n = s.count(anchor)
    if n != 1:
        print(f"skip {label}: anchor found {n} times in {path}")
        return False
    p.write_text(s.replace(anchor, replacement))
    print(f"hook {label}: {path}")
    return True


def append(path, text):
    p = pathlib.Path(path)
    p.write_text(p.read_text() + text)


# ---------------------------------------------------------------- playlist
APP = "App/AerioApp.swift"
if "UITestFixture" not in pathlib.Path(APP).read_text():
    if patch(APP, "            LaunchLockWindow.shared.install()\n",
             "            LaunchLockWindow.shared.install()\n"
             "            UITestFixture.seedIfRequested(container: self.sharedModelContainer)\n", "playlist"):
        append(APP, '''

/// CI only (added by the fork's Apple Simulation workflow, never committed).
enum UITestFixture {
    private static func argument(_ name: String) -> String? {
        let args = ProcessInfo.processInfo.arguments
        guard let i = args.firstIndex(of: name), i + 1 < args.count else { return nil }
        return args[i + 1]
    }
    static func seedIfRequested(container: ModelContainer) {
        guard let m3u = argument("-uiTestM3U") else { return }
        let context = ModelContext(container)
        let existing = (try? context.fetch(FetchDescriptor<ServerConnection>())) ?? []
        if existing.contains(where: { $0.baseURL == m3u }) { return }
        for s in existing { s.isActive = false }
        let server = ServerConnection(name: "Test Guide", type: .m3uPlaylist, baseURL: m3u,
                                      epgURL: argument("-uiTestEPG") ?? "", isActive: true)
        server.isVerified = true
        server.lastConnected = Date()
        context.insert(server)
        try? context.save()
    }
}
''')
        applied.append("playlist")
else:
    applied.append("playlist")

# ---------------------------------------------------------------- media (Plex + Seerr)
MSM = "Shared/MediaServer/MediaServerManager.swift"
if patch(MSM,
         "        scope = MediaScope.suffix(perProfile: perProfile, token: activeProfileToken)\n        loadStored()\n",
         "        scope = MediaScope.suffix(perProfile: perProfile, token: activeProfileToken)\n"
         "        UITestMediaFixture.seedIfRequested()\n        loadStored()\n", "media seed"):
    append(MSM, '''

/// CI only (added by the fork's Apple Simulation workflow, never committed).
/// Seeds a signed-in Plex account, server and Seerr connection pointing at the
/// fake servers in .github/apple-sim/fake_media.py.
enum UITestMediaFixture {
    static func value(_ key: String) -> String? {
        let v = UserDefaults.standard.string(forKey: key)
        return (v?.isEmpty ?? true) ? nil : v
    }
    static var tmdbImages: String { value("uiTestTMDBImages") ?? "https://image.tmdb.org" }

    static var active: Bool { value("uiTestPlexServer") != nil || value("uiTestSeerr") != nil }

    /// The CI build is unsigned, and an unsigned simulator app cannot use the
    /// Keychain, so while the mock is active the media sign-ins live in memory.
    final class Secrets: @unchecked Sendable {
        private let lock = NSLock()
        private var items: [String: String] = [:]
        func get(_ k: String) -> String? { lock.lock(); defer { lock.unlock() }; return items[k] }
        func set(_ k: String, _ v: String?) { lock.lock(); items[k] = v; lock.unlock() }
    }
    static let secrets = Secrets()
    static func handles(_ key: String) -> Bool { active && key.hasPrefix("mediaserver.") }

    static func seedIfRequested() {
        let pms = value("uiTestPlexServer"), seerr = value("uiTestSeerr")
        guard pms != nil || seerr != nil else { return }
        secrets.set(MediaServerSecretKey.plexAccount, "mock-account-token")
        if pms != nil { secrets.set(MediaServerSecretKey.plexServer, "mock-server-token") }
        if seerr != nil { secrets.set(MediaServerSecretKey.seerrSession, "connect.sid=s%3Amock-session") }
        let d = UserDefaults.standard
        let key = "mediaServer.config.v1"
        var c = d.data(forKey: key).flatMap { try? JSONDecoder().decode(MediaServerConfig.self, from: $0) }
            ?? MediaServerConfig()
        c.plexAccountName = "Test Account"
        c.plexAccountHasPass = true
        if let pms {
            c.plexServerId = "mock-server"
            c.plexServerName = "Test Plex"
            c.plexConnections = [PlexConnection(uri: pms, local: true, relay: false)]
            c.plexLibraries = nil
        }
        if let seerr {
            c.seerrURL = seerr
            c.seerrHomeURL = nil
        }
        c.plexChangedAt = Int64(Date().timeIntervalSince1970 * 1000)
        c.seerrChangedAt = c.plexChangedAt
        if let data = try? JSONEncoder().encode(c) { d.set(data, forKey: key) }
    }
}
''')
    applied.append("media")
    PC = "Networking/MediaServer/PlexClient.swift"
    patch(PC, 'var account = "https://plex.tv"',
          'var account = UITestMediaFixture.value("uiTestPlexTV") ?? "https://plex.tv"', "plex.tv")
    patch(PC, 'var resources = "https://clients.plex.tv"',
          'var resources = UITestMediaFixture.value("uiTestPlexTV") ?? "https://clients.plex.tv"', "plex resources")
    patch(PC, 'var discover = "https://discover.provider.plex.tv"',
          'var discover = UITestMediaFixture.value("uiTestPlexTV") ?? "https://discover.provider.plex.tv"', "plex discover")
    patch(MSM, 'URL(string: "https://image.tmdb.org/t/p/w342\\($0)")',
          'URL(string: "\\(UITestMediaFixture.tmdbImages)/t/p/w342\\($0)")', "tmdb posters")
    BA = "Shared/MediaServer/BrowseArt.swift"
    patch(BA, 'static let logoBase = "https://image.tmdb.org/t/p/w300"',
          'static var logoBase: String { "\\(UITestMediaFixture.tmdbImages)/t/p/w300" }', "tmdb logos")
    patch(BA, 'static let backdropBase = "https://image.tmdb.org/t/p/w780"',
          'static var backdropBase: String { "\\(UITestMediaFixture.tmdbImages)/t/p/w780" }', "tmdb backdrops")
    KC = "Shared/KeychainHelper.swift"
    patch(KC, "    static func save(_ value: String, for key: String, synchronizable: Bool = false) -> Bool {\n",
          "    static func save(_ value: String, for key: String, synchronizable: Bool = false) -> Bool {\n"
          "        if UITestMediaFixture.handles(key) { UITestMediaFixture.secrets.set(key, value); return true }\n",
          "keychain save (in memory for media keys)")
    patch(KC, "    static func load(key: String, synchronizable: Bool = false) -> String? {\n",
          "    static func load(key: String, synchronizable: Bool = false) -> String? {\n"
          "        if UITestMediaFixture.handles(key) { return UITestMediaFixture.secrets.get(key) }\n",
          "keychain load (in memory for media keys)")
    patch(KC, "    static func delete(_ key: String, synchronizable: Bool = false) -> Bool {\n",
          "    static func delete(_ key: String, synchronizable: Bool = false) -> Bool {\n"
          "        if UITestMediaFixture.handles(key) { UITestMediaFixture.secrets.set(key, nil); return true }\n",
          "keychain delete (in memory for media keys)")
    patch("Features/MediaServer/PlexTabHost.swift", "@State private var view = MediaSubTab.forYou",
          '@State private var view = MediaSubTab(rawValue: UITestMediaFixture.value("uiTestMediaSubTab") ?? "") ?? .forYou',
          "media first view")

# ---------------------------------------------------------------- title page
# -uiTestOpenTitle server:<key> | servermovie:<key> | playlist:<show key>
# Opens one title page over the Movies / TV Shows tab once the fake Plex library is read:
# a title only Plex has (the same page a playlist title uses), or a playlist show made from the
# fake Plex show of that key (the fake M3U playlist has no shows; this is the only way to put a
# playlist show on screen). Needs the server-only title page (ServerTitleItems).
if "media" in applied and pathlib.Path("Features/MediaServer/ServerTitlePage.swift").exists():
    if patch("Features/MediaServer/PlexTabHost.swift",
             "            .onChange(of: isSelected) { _, selected in\n                if !selected { view = .forYou }\n            }\n",
             "            .onChange(of: isSelected) { _, selected in\n                if !selected { view = .forYou }\n            }\n"
             "            .modifier(UITestTitleOpener())\n", "title page"):
        append("Features/MediaServer/PlexTabHost.swift", '''

/// CI only (added by the fork's Apple Simulation workflow, never committed).
struct UITestTitleOpener: ViewModifier {
    @Query private var servers: [ServerConnection]
    @State private var page: VODDisplayItem?
    @State private var isPlaying = false
    @State private var asked = false

    func body(content: Content) -> some View {
        content
            .fullScreenCover(item: $page) { item in
                NavigationStack { VODDetailView(item: item, isPlaying: $isPlaying) }
            }
            .task {
                guard !asked, let what = UITestMediaFixture.value("uiTestOpenTitle") else { return }
                asked = true
                for _ in 0..<90 {
                    if let item = await item(what) { page = item; return }
                    try? await Task.sleep(for: .seconds(1))
                }
            }
    }

    private func item(_ what: String) async -> VODDisplayItem? {
        let parts = what.split(separator: ":", maxSplits: 1).map(String.init)
        guard parts.count == 2 else { return nil }
        let m = MediaServerManager.shared
        guard let title = m.library.find(parts[1], isMovie: parts[0] == "servermovie") else { return nil }
        if parts[0] != "playlist" { return ServerTitleItems.item(title) }
        guard let server = servers.first(where: { $0.isActive }) ?? servers.first,
              let episodes = await m.episodes(of: title) else { return nil }
        let id = "ci-\\(title.ratingKey)"
        let seasons = ServerShowSource.seasons(episodes).map { season in
            VODSeason(id: "\\(id)-\\(season.number)", seasonNumber: season.number, episodes: season.episodes.map { ep in
                VODEpisode(id: "ci-\\(ep.ratingKey)", seriesID: id, title: ep.title, seasonNumber: season.number,
                           episodeNumber: ep.episode ?? 0, plot: ep.summary ?? "", duration: "45 min",
                           posterURL: nil, streamURL: URL(string: "http://127.0.0.1:1/ci.mp4"),
                           containerExtension: "mp4", serverID: server.id)
            })
        }
        let series = VODSeries(
            id: id, name: title.title, posterURL: nil, backdropURL: nil, rating: "7.9",
            plot: title.summary ?? "", genre: "Drama", releaseDate: title.year.map(String.init) ?? "",
            cast: "", director: "", categoryID: "1", categoryName: "Test Shows", serverID: server.id,
            seasons: seasons, episodeCount: episodes.count)
        return VODDisplayItem(series: series)
    }
}
''')
        applied.append("title page")

pathlib.Path(".apple-sim-hooks").write_text("\n".join(applied) + "\n")
print("applied:", ", ".join(applied) or "none")
if "playlist" not in applied:
    print("::warning::Playlist hook not applied; screenshots will show the first-run screen.")
sys.exit(0)
