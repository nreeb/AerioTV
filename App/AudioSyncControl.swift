import AVFoundation
import Foundation

/// Audio Sync on a live tile played by AVPlayer over the TS remuxer: puts the
/// menu's action in place, keeps the value for the channel, and has the player
/// read its segments again with the sound moved (Shared/AudioSyncShift.swift).
/// The new item reads the remuxer already running for this channel, so a
/// change opens nothing on the server.
@MainActor
final class AudioSyncControl {
    private weak var player: AVPlayer?
    private weak var remuxer: TSHLSRemuxer?
    private weak var store: PlayerProgressStore?
    private var url: URL?
    private var channelID = ""
    /// AirPlay is playing the LAN copy, which is not shifted: the value is
    /// kept and applies once this device plays again.
    private var isServing: () -> Bool = { false }
    private var onNewItem: (AVPlayerItem) -> Void = { _ in }
    private var pending: Task<Void, Never>?
    private var readyObservation: NSKeyValueObservation?

    /// Channel ids are only unique inside a playlist (two servers both have a
    /// channel 5), so the value is kept per playlist and channel.
    static func key(_ channelID: String) -> String {
        channelID.isEmpty ? "" : "\(RecentChannelsStore.shared.scopeID ?? "")/\(channelID)"
    }

    static func saved(_ channelID: String) -> Int { AudioSyncMemory().load(key(channelID)) }

    func attach(player: AVPlayer, remuxer: TSHLSRemuxer, url: URL, channelID: String, store: PlayerProgressStore,
                isServing: @escaping () -> Bool, onNewItem: @escaping (AVPlayerItem) -> Void) {
        detach()
        self.player = player
        self.remuxer = remuxer
        self.url = url
        self.channelID = Self.key(channelID)
        self.store = store
        self.isServing = isServing
        self.onNewItem = onNewItem
        store.audioSyncMs = Self.saved(channelID)
        store.setAudioSyncAction = { [weak self] ms in
            Task { @MainActor in self?.choose(ms) }
        }
    }

    func detach() {
        pending?.cancel()
        pending = nil
        readyObservation?.invalidate()
        readyObservation = nil
        player = nil
        remuxer = nil
        store = nil
        url = nil
        // The tile's closures hold its player.
        isServing = { false }
        onNewItem = { _ in }
    }

    /// Every step of the menu is a choice; the player follows once, after the
    /// last of a quick series.
    private func choose(_ ms: Int) {
        let value = AudioSyncOffset.clamp(ms)
        guard let store, store.audioSyncMs != value else { return }
        store.audioSyncMs = value
        AudioSyncMemory().save(value, channelID: channelID)
        pending?.cancel()
        pending = Task { [weak self] in
            try? await Task.sleep(nanoseconds: 600_000_000)
            guard !Task.isCancelled else { return }
            self?.apply(value)
        }
    }

    private func apply(_ ms: Int) {
        guard let player, let remuxer, let url, let old = player.currentItem else { return }
        remuxer.setAudioSync(ms)
        guard !isServing() else {
            debugLog("[AUDIO-SYNC] \(ms) ms kept for this channel; AirPlay plays the unshifted copy")
            return
        }
        // How far behind live the viewer is, to go back to the same place.
        // Not only when they had rewound: after a stall the player itself
        // stays up to 18 s back, and the two cannot be told apart.
        var behind = 0.0
        if let range = old.seekableTimeRanges.last?.timeRangeValue {
            behind = CMTimeRangeGetEnd(range).seconds - old.currentTime().seconds
        }
        let asset = AVURLAsset(url: url)
        if url.scheme == HLSDelivery.scheme {
            asset.resourceLoader.setDelegate(HLSResourceLoaderRegistry.shared,
                                             queue: HLSResourceLoaderRegistry.shared.queue)
        }
        let fresh = AVPlayerItem(asset: asset)
        fresh.automaticallyPreservesTimeOffsetFromLive = old.automaticallyPreservesTimeOffsetFromLive
        fresh.configuredTimeOffsetFromLive = old.configuredTimeOffsetFromLive
        fresh.preferredForwardBufferDuration = old.preferredForwardBufferDuration
        readyObservation?.invalidate()
        readyObservation = nil
        if behind.isFinite, behind > 6 {
            let back = behind
            readyObservation = fresh.observe(\.status, options: [.new]) { [weak self] item, _ in
                guard item.status == .readyToPlay else { return }
                Task { @MainActor in
                    guard let self, self.player?.currentItem === item else { return }
                    self.readyObservation?.invalidate()
                    self.readyObservation = nil
                    guard let range = item.seekableTimeRanges.last?.timeRangeValue else { return }
                    let target = max(range.start.seconds, CMTimeRangeGetEnd(range).seconds - back)
                    self.player?.seek(to: CMTime(seconds: target, preferredTimescale: 600))
                }
            }
        }
        debugLog(String(format: "[AUDIO-SYNC] %d ms: the player reads its segments again (%.1f s behind live)", ms, behind))
        remuxer.resetLocalTimeBase()
        player.replaceCurrentItem(with: fresh)
        onNewItem(fresh)
        if store?.userPaused != true { player.play() }
    }
}
