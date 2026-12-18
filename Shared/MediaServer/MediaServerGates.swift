import Foundation

// The app-side half of MediaGates: who may see request prompts, whether background work may run
// now, and which requests are still worth checking.

extension MediaServerManager {
    /// Whether the profile in use is a child's.
    var isChildProfile: Bool {
        DsyncLocal.activeDispatcharrPlaylist()
            .map { ProfileManager.shared.activeRole($0.id.uuidString) == .child } ?? false
    }

    /// The one rule for every request prompt: a request server is set up and this is not a
    /// child's profile. Views redraw on a profile switch through `profileSwitches`.
    var mayRequest: Bool { RequestAccess.allowed(requestServer: seerrConnected, isChild: isChildProfile) }

    /// Something is playing: the app's player, the mini player, background audio or Plex.
    static var playbackActive: Bool { ProfileManager.shared.isPlaying() || PlexPlaybackController.isPlaying }

    /// Background reads (the library refresh, request checks) may run now.
    var mayWorkInBackground: Bool { RequestPolling.mayRun(playing: Self.playbackActive) }

    /// Requests still worth asking about again: a title the request server calls available but the
    /// media server still lacks is left alone after a bounded number of checks.
    var pollWaiting: Set<String> {
        RequestPolling.polled(waiting: readyBoard.waiting, counts: readyBoard.notOnServerChecks ?? [:])
    }
}

extension PlexContinueEntry {
    /// The entry's play action, naming the server: "Resume from Plex", "Play S1 E3 from Plex".
    var playLabel: String {
        PlaySourceLabel.resume(server: DetailCopy.server, positionMs: item.viewOffsetMs,
                               season: isShow ? item.season : nil, episode: isShow ? item.episode : nil)
    }
}
