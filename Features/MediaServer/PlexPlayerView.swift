import AVKit
import SwiftUI

/// One title to play and where to start, in milliseconds.
struct PlexPlayTarget: Identifiable, Equatable {
    let item: PlexItem
    let startMs: Int64
    var id: String { "\(item.ratingKey)@\(startMs)" }
}

/// Plays one Plex title with the system player and keeps Plex told where this account is: every
/// 10 seconds, on pause and on stop. If the file cannot play here it asks Plex to convert it once;
/// if Plex refuses, it says why in plain words.
@MainActor
final class PlexPlaybackController: ObservableObject {
    let player = AVPlayer()
    @Published private(set) var failure: String?
    @Published private(set) var starting = true

    private var item: PlexItem
    private let startMs: Int64
    private let session = UUID().uuidString
    private var transcoding = false
    private var timeObserver: Any?
    private var statusObserver: NSKeyValueObservation?
    private var rateObserver: NSKeyValueObservation?
    private var stopped = false
    private var seeked = false

    init(item: PlexItem, startMs: Int64) {
        self.item = item
        self.startMs = startMs
    }

    func start() async {
        // The list may not carry the file; the title's own record does.
        if item.partKey == nil, let full = await MediaServerManager.shared.fullItem(item.ratingKey) { item = full }
        await load(transcode: false)
    }

    private func load(transcode: Bool) async {
        let manager = MediaServerManager.shared
        guard let source = await manager.playbackSource(for: item, transcode: transcode, session: session) else {
            failure = "Plex could not be reached. Check that the server is on and try again."
            starting = false
            return
        }
        transcoding = transcode
        seeked = false
        let asset = AVURLAsset(url: source.url, options: ["AVURLAssetHTTPHeaderFieldsKey": source.headers])
        let playerItem = AVPlayerItem(asset: asset)
        statusObserver = playerItem.observe(\.status, options: [.new]) { [weak self] observed, _ in
            switch observed.status {
            case .readyToPlay:
                Task { @MainActor [weak self] in self?.becameReady() }
            case .failed:
                let nsError = observed.error as NSError?
                let domain = nsError?.domain ?? ""
                let http = observed.errorLog()?.events.map(\.errorStatusCode).first(where: { $0 != 0 }) ?? 0
                Task { @MainActor [weak self] in self?.failed(domain: domain, http: http) }
            default:
                break
            }
        }
        player.replaceCurrentItem(with: playerItem)
        installObservers()
        failure = nil
        player.play()
    }

    private func becameReady() {
        starting = false
        guard !seeked else { return }
        seeked = true
        if startMs > 0 {
            player.seek(to: CMTime(seconds: Double(startMs) / 1000, preferredTimescale: 1000))
        }
    }

    private func failed(domain: String, http: Int) {
        // A network failure is not a format failure: only the second is fixed by converting.
        let cannotPlayHere = domain != NSURLErrorDomain
        let route = MediaServerManager.shared.route
        switch PlexPlayback.fixFor(cannotPlayHere: cannotPlayHere, httpStatus: http, route: route, alreadyTranscoding: transcoding) {
        case .useTranscode?:
            Task { await load(transcode: true) }
        case .explain(let text)?:
            failure = text
            starting = false
        case nil:
            failure = "This title could not be played. Check the connection to Plex and try again."
            starting = false
        }
    }

    private func installObservers() {
        if timeObserver == nil {
            timeObserver = player.addPeriodicTimeObserver(forInterval: CMTime(seconds: 10, preferredTimescale: 1), queue: .main) { [weak self] _ in
                Task { @MainActor [weak self] in self?.report(state: "playing") }
            }
        }
        if rateObserver == nil {
            rateObserver = player.observe(\.timeControlStatus, options: [.new]) { [weak self] observed, _ in
                guard observed.timeControlStatus == .paused else { return }
                Task { @MainActor [weak self] in self?.report(state: "paused") }
            }
        }
    }

    private var positionMs: Int64 {
        let s = player.currentTime().seconds
        return s.isFinite && s > 0 ? Int64(s * 1000) : 0
    }

    private var durationMs: Int64 {
        let s = player.currentItem?.duration.seconds ?? 0
        return s.isFinite && s > 0 ? Int64(s * 1000) : item.durationMs
    }

    private func report(state: String) {
        guard !starting, !stopped, positionMs > 0 else { return }
        let item = self.item, pos = positionMs, dur = durationMs
        Task { await MediaServerManager.shared.report(item, state: state, positionMs: pos, durationMs: dur) }
    }

    /// Leaving the player: tell Plex where it stopped.
    func stop() {
        guard !stopped else { return }
        stopped = true
        let item = self.item, pos = positionMs, dur = durationMs, wasPlaying = !starting || failure == nil
        if let timeObserver { player.removeTimeObserver(timeObserver) }
        timeObserver = nil
        statusObserver = nil
        rateObserver = nil
        player.pause()
        player.replaceCurrentItem(with: nil)
        if wasPlaying && pos > 0 {
            Task { await MediaServerManager.shared.report(item, state: "stopped", positionMs: pos, durationMs: dur) }
        }
    }
}

struct PlexPlayerView: View {
    @StateObject private var controller: PlexPlaybackController
    @Environment(\.dismiss) private var dismiss

    init(target: PlexPlayTarget) {
        _controller = StateObject(wrappedValue: PlexPlaybackController(item: target.item, startMs: target.startMs))
    }

    var body: some View {
        ZStack {
            Color.black.ignoresSafeArea()
            VideoPlayer(player: controller.player)
                .ignoresSafeArea()
            if controller.starting && controller.failure == nil {
                ProgressView().scaleEffect(1.6)
            }
            if let text = controller.failure {
                VStack(spacing: 20) {
                    Text(text).multilineTextAlignment(.center)
                    Button("Close") { dismiss() }
                }
                .padding(32)
                .background(.ultraThinMaterial, in: RoundedRectangle(cornerRadius: 16))
                .padding(40)
            }
        }
        .task { await controller.start() }
        .onDisappear { controller.stop() }
    }
}
