import SwiftData
import SwiftUI

/// Wraps the Movies or TV Shows tab. With Plex or a request server connected it has two views,
/// For You and Search and Library. With neither it is the playlist content and nothing else, so
/// the tab is exactly what it was.
struct PlexTabHost<Playlist: View>: View {
    let kind: PlexKind
    /// Whether the active playlist has anything for this tab.
    let playlistHasContent: Bool
    /// The switchers hide while a title page covers the tab.
    var detailPushed: Bool = false
    @ViewBuilder var playlist: () -> Playlist
    @ObservedObject private var m = MediaServerManager.shared
    @State private var view = UserDefaults.standard.string(forKey: "uiTestSubTab") == "library" ? MediaSubTab.library : .forYou
    @State private var page = 0
    @State private var query = ""

    @State private var signingIn = false

    var body: some View {
        tab
            .safeAreaInset(edge: .top, spacing: 0) {
                if !detailPushed && m.asksForPlex { plexPrompt }
            }
            .sheet(isPresented: $signingIn) {
                NavigationStack {
                    MediaServerSettingsView()
                        .toolbar {
                            ToolbarItem(placement: .cancellationAction) { Button("Done") { signingIn = false } }
                        }
                }
            }
    }

    @ViewBuilder private var tab: some View {
        if m.anyConnected {
            content.modifier(KeepMatchesCurrent())
        } else {
            content
        }
    }

    private var plexPrompt: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(SharedSetup.plexPrompt).font(.callout)
            HStack(spacing: 12) {
                Button("Sign In") { signingIn = true }.buttonStyle(.borderedProminent)
                Button("Not Now") { m.dismissPlexPrompt() }.buttonStyle(.bordered)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.horizontal, msEdge)
        .padding(.vertical, 10)
    }

    @ViewBuilder private var content: some View {
        if !m.anyConnected {
            playlist()
        } else {
            VStack(spacing: 0) {
                if !detailPushed {
                    Picker("View", selection: $view) {
                        ForEach(MediaSubTab.allCases, id: \.self) { Text($0.rawValue).tag($0) }
                    }
                    .pickerStyle(.segmented)
                    .padding(.horizontal, msEdge)
                    .padding(.vertical, 6)
                }
                if view == .library {
                    library
                } else if playlistHasContent {
                    // The playlist's page carries For You: its Continue Watching, Watchlist,
                    // Recommended and Collections, with the server rows under them.
                    playlist().environment(\.mediaSubTab, .forYou)
                } else {
                    MediaForYouView(kind: kind)
                }
            }
        }
    }

    @ViewBuilder private var library: some View {
        if m.plexConnected && playlistHasContent {
            VStack(spacing: 0) {
                if !detailPushed {
                    Picker("Source", selection: $page) {
                        Text("Playlist").tag(0)
                        Text("Plex").tag(1)
                    }
                    .pickerStyle(.segmented)
                    .padding(.horizontal, msEdge)
                    .padding(.vertical, 6)
                }
                if page == 0 { playlist().environment(\.mediaSubTab, .library) } else { PlexBrowseView(kind: kind) }
            }
        } else if m.plexConnected {
            PlexBrowseView(kind: kind)
        } else if playlistHasContent {
            playlist().environment(\.mediaSubTab, .library)
        } else {
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    TextField(kind == .movies ? "Search Movies" : "Search TV Shows", text: $query)
                        .padding(.horizontal, msEdge)
                    RequestSearchRow(kind: kind, query: query)
                }
                .padding(.vertical, 12)
            }
        }
    }
}

/// Asks for news when the tab opens, when the app comes back to it, and each minute while it is up.
private struct KeepMatchesCurrent: ViewModifier {
    @Query private var servers: [ServerConnection]
    @Environment(\.scenePhase) private var scenePhase

    func body(content: Content) -> some View {
        content.task(id: scenePhase) {
            guard scenePhase == .active else { return }
            while !Task.isCancelled {
                // Its own task: leaving the tab must not cut a read in half.
                let known = servers
                Task {
                    await MediaServerManager.shared.reloadLibraryIfStale()
                    await VODStore.shared.checkForNewTitles(servers: known)
                    // Keeps the percent on the posters moving while something is coming down.
                    let media = MediaServerManager.shared
                    if media.openRequests.contains(where: { $0.state == .downloading }) { await media.refreshRequests() }
                }
                try? await Task.sleep(for: .seconds(60))
            }
        }
    }
}
