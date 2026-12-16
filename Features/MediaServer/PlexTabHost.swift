import SwiftUI

/// Wraps the Movies or TV Shows tab. With Plex connected it adds a "Plex" page beside the
/// playlist's own catalog; with no playlist content it shows Plex alone. With Plex not connected
/// it is the playlist content and nothing else, so the tab is exactly what it was.
struct PlexTabHost<Playlist: View>: View {
    let kind: PlexKind
    /// Whether the active playlist has anything for this tab.
    let playlistHasContent: Bool
    @ViewBuilder var playlist: () -> Playlist
    @ObservedObject private var m = MediaServerManager.shared
    @State private var page = 0

    var body: some View {
        if !m.plexConnected {
            playlist()
        } else if !playlistHasContent {
            PlexBrowseView(kind: kind)
        } else {
            VStack(spacing: 0) {
                Picker("Source", selection: $page) {
                    Text("Playlist").tag(0)
                    Text("Plex").tag(1)
                }
                .pickerStyle(.segmented)
                .padding(.horizontal, msEdge)
                .padding(.vertical, 6)
                if page == 0 { playlist() } else { PlexBrowseView(kind: kind) }
            }
        }
    }
}
