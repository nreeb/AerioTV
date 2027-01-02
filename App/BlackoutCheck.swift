import AVFoundation
import CoreImage
import SwiftUI

// MARK: - Blackout check, the player's side
//
// Walks a channel's other feeds when one shows a blackout slate. Every account
// can do it: each feed is played directly by its stream_hash, so there is no
// change_stream call and nobody else watching the channel is moved. The rules
// live in Shared/BlackoutLogic.swift. AVPlayer tiles only (the mpv fallback
// engine exposes no frames here).

/// The AVPlayer behind each tile, so a frame can be read off it.
final class BlackoutPlayers: @unchecked Sendable {
    static let shared = BlackoutPlayers()
    private let lock = NSLock()
    private let players = NSMapTable<NSString, AVPlayer>.strongToWeakObjects()

    func register(_ tileID: String, _ player: AVPlayer) {
        lock.withLock { players.setObject(player, forKey: tileID as NSString) }
    }

    func player(for tileID: String) -> AVPlayer? {
        lock.withLock { players.object(forKey: tileID as NSString) }
    }
}

@MainActor
final class BlackoutCheck: ObservableObject {
    static let shared = BlackoutCheck()
    /// Device-local, off by default. The menu row works whatever this says.
    static let autoDetectKey = "autoDetectBlackouts"
    static let menuTitle = "Blackout detected"
    static let menuSymbol = "eye.slash"

    /// The tile the menu row is offered for: set only once its channel is
    /// known to have two or more playable feeds.
    @Published private(set) var offeredTileID: String?
    @Published private(set) var busy = false
    @Published private(set) var message: String?

    private var tracker = BlackoutFeedTracker()
    private var feeds: [BlackoutFeed] = []
    private var tileID: String?
    private var channelID: String?
    private var runTask: Task<Void, Never>?
    private var clearTask: Task<Void, Never>?
    private let imageContext = CIContext()

    private init() {}

    func canCheck(tileID: String?) -> Bool {
        tileID != nil && offeredTileID == tileID && !busy
    }

    // MARK: Lifecycle

    /// When the automatic check may act; a walk from the menu tells it too.
    private var autoWatch = BlackoutAutoWatch()

    /// Runs for as long as the player shows `tile` on the same channel.
    func watch(tile: MultiviewTile) async {
        detach()
        if !BlackoutPin.shared.isPinned(tile.item.id) { BlackoutPin.shared.clear() }
        tileID = tile.id
        channelID = tile.item.id

        guard tile.kind == .live,
              let server = ChannelStore.shared.activeServer,
              let pk = tile.item.dispatcharrChannelID,
              let api = SwitchStreamFlow.makeAPI(server: server) else { return }

        // Asked for as playback starts, when a slow or waking server can miss
        // it. One miss must not hide the menu row for the whole channel.
        var fetched: [DispatcharrStream]?
        for delay in [0, 5, 15] where fetched == nil {
            if delay > 0 { try? await Task.sleep(for: .seconds(delay)) }
            guard !Task.isCancelled else { return }
            fetched = try? await api.getChannelStreams(channelID: pk)
            if fetched == nil { debugLog("[BLACKOUT] feed list request failed") }
        }
        guard let streams = fetched, !Task.isCancelled else { return }
        let list = streams.compactMap { s -> BlackoutFeed? in
            guard let hash = s.streamHash, !hash.isEmpty else { return nil }
            return BlackoutFeed(id: s.id, name: s.name ?? "Stream \(s.id)", hash: hash)
        }
        guard list.count >= 2 else { return }
        feeds = list
        offeredTileID = tile.id

        // The task's end ends both.
        await withTaskGroup(of: Void.self) { group in
            group.addTask { await self.autoCheck() }
            group.addTask { await self.watchPinned() }
        }
    }

    /// The channel changed, or the player closed.
    func detach() {
        runTask?.cancel()
        runTask = nil
        feeds = []
        offeredTileID = nil
        notice = nil
        died = false
        tileID = nil
        channelID = nil
        busy = false
        say(nil)
    }

    /// Something else re-pointed the tile (a LAN/WAN re-tune): drop the pin.
    func tileURLChanged(_ url: URL) {
        guard let pin = BlackoutPin.shared.current, pin.channelID == channelID,
              url != pin.url, !busy else { return }
        BlackoutPin.shared.clear()
    }

    /// The menu row.
    func request() {
        guard !busy, offeredTileID != nil else { return }
        runTask?.cancel()
        runTask = Task { await self.run() }
    }

    /// The player gave up on the picked feed.
    func feedDied() {
        debugLog("[BLACKOUT] the picked feed died")
        died = true
    }

    // MARK: The walk

    /// The notice the last check started from, for a later look at the other feeds.
    private var notice: [LumaFrame]?
    private var pinnedWatch = PinnedFeedWatch()
    /// Nothing plays the picked feed any more, so nothing tries it again either.
    private var died = false

    private var tile: MultiviewTile? {
        MultiviewStore.shared.tiles.first { $0.id == tileID && $0.item.id == channelID }
    }

    /// Looks at the picture every ten seconds while the setting is on, and lets
    /// BlackoutAutoWatch decide when to try the other feeds.
    private func autoCheck() async {
        autoWatch = BlackoutAutoWatch()
        var item: AVPlayerItem?
        while !Task.isCancelled {
            try? await Task.sleep(for: .seconds(BlackoutAutoWatch.interval))
            guard !Task.isCancelled else { return }
            guard UserDefaults.standard.bool(forKey: Self.autoDetectKey), showsLivePicture() else {
                autoWatch.reset()
                continue
            }
            let now = tileID.flatMap { BlackoutPlayers.shared.player(for: $0)?.currentItem }
            guard let frames = await sampleNow(), now === item else {
                item = now
                autoWatch.reset()
                continue
            }
            guard !Task.isCancelled, !busy, autoWatch.observe(frames, now: Date()) else { continue }
            debugLog("[BLACKOUT] auto: the picture stands still, trying the other feeds")
            let walk = Task { await self.run(picture: frames) }
            runTask = walk
            await walk.value
        }
    }

    /// While a picked feed plays: when it stops, looks at the feeds that are not
    /// known to be blacked out, and goes back to the channel when the feed does
    /// not return. See PinnedFeedWatch.
    private func watchPinned() async {
        pinnedWatch = PinnedFeedWatch()
        var position = -1.0
        var replayed = Date.distantPast
        while !Task.isCancelled {
            try? await Task.sleep(for: .seconds(1))
            guard !Task.isCancelled, let tileID, let channelID else { return }
            let player = BlackoutPlayers.shared.player(for: tileID)
            let now = player?.currentTime().seconds ?? -1
            let moved = now.isFinite && now != position
            position = now.isFinite ? now : -1
            let store = MultiviewStore.shared.progressStore(forTile: tileID)
            // Paused or rewound, or sound only in the background: not the feed's fault.
            let meant = store?.userPaused == true || UIApplication.shared.applicationState != .active
                || (!died && store?.behindLiveEdge == true)
            guard let pin = BlackoutPin.shared.current, pin.channelID == channelID, !busy else {
                _ = pinnedWatch.observe(playing: true, failed: false, now: Date())
                continue
            }
            switch pinnedWatch.observe(playing: meant || (!died && moved && isPlaying()), failed: died, now: Date()) {
            case .none:
                // Every ten seconds, closed first like any other change of source.
                if died, Date().timeIntervalSince(replayed) >= 10, let feed = feeds.first(where: { $0.id == pin.feedID }) {
                    replayed = Date()
                    died = false
                    _ = tune(feed, original: pin.original)
                }
            case .tryOthers:
                let others = feeds.filter { $0.id != pin.feedID && !tracker.isBlackedOut(channelID, $0.id) }.count
                debugLog("[BLACKOUT] feed \(pin.feedID) stopped, \(others) other feed(s) to look at")
                guard let notice, others > 0 else { continue }
                let walk = Task { await self.walk(picture: notice, feedStopped: true) }
                runTask = walk
                await walk.value
                pinnedWatch.restart()
            case .backToChannel:
                debugLog("[BLACKOUT] feed \(pin.feedID) did not come back, playing the channel")
                restore(pin.original)
                say("This feed stopped. Back to the channel.", for: 6)
            }
        }
    }

    /// Whether the player shows live picture now: not paused, rewound,
    /// buffering, sound only, or in the background.
    private func showsLivePicture() -> Bool {
        guard !busy, isPlaying(), UIApplication.shared.applicationState == .active,
              !RadioModeSession.shared.isActive, let tileID,
              let store = MultiviewStore.shared.progressStore(forTile: tileID) else { return false }
        return !store.behindLiveEdge && !store.isAudioOnly && !store.isAudioOnlyProgram
    }

    /// Walks the feeds, comparing each with `picture` (the automatic check), or
    /// with what is on screen now.
    private func run(picture: [LumaFrame]? = nil) async {
        // A picked feed that stopped shows its last picture, not a notice:
        // compare with the notice from before, and do not rule that feed out.
        if picture == nil, let notice, let channelID, BlackoutPin.shared.isPinned(channelID),
           died || pinnedWatch.standsStill(Date()) {
            await walk(picture: notice, feedStopped: true)
        } else {
            await walk(picture: picture, feedStopped: false)
        }
    }

    private func walk(picture: [LumaFrame]?, feedStopped: Bool) async {
        guard !busy, let tile, let channelID, feeds.count >= 2 else { return }
        let auto = picture != nil
        busy = true
        var found = false
        defer {
            if self.channelID == channelID {
                busy = false
                autoWatch.walkDone(found: found, now: Date())
            }
        }

        say(feedStopped ? "This feed stopped. Checking the other feeds..."
            : auto ? "The picture stands still. Checking the other feeds..." : "Checking the picture...")
        var frames = picture
        if frames == nil { frames = await sampleNow() }
        guard !Task.isCancelled else { return }
        guard let reference = frames?.first else {
            say("Can't read the picture right now. Try again in a moment.", for: 6)
            return
        }
        notice = frames
        let pin = BlackoutPin.shared.isPinned(channelID) ? BlackoutPin.shared.current : nil
        let original = pin?.original ?? tile.streamURL
        let ports = Ports(owner: self, original: original)
        var marks = tracker
        let result = await BlackoutWalker.walk(
            channelID: channelID, feeds: feeds, currentFeedID: pin?.feedID,
            reference: reference, requireMotion: auto, tracker: &marks, ports: ports)
        tracker = marks
        guard !Task.isCancelled else { return }
        switch result {
        case .found(let feed, let skipped):
            found = true
            debugLog("[BLACKOUT] playing feed \(feed.id) after skipping \(skipped.count)")
            say("Playing \(feed.name)", for: 5)
        case .allBlackedOut(_, let notPlaying):
            debugLog("[BLACKOUT] every feed is blacked out, \(notPlaying.count) would not play")
            restore(original)
            say(notPlaying.isEmpty ? "All streams are blacked out for this channel."
                : "No other feed will play right now. Try again in a moment.", for: 10)
        case .noneMoving:
            // Never known to be a blackout: back to what the viewer was on.
            debugLog("[BLACKOUT] no other feed is moving")
            var back = false
            if let start = feeds.first(where: { $0.id == pin?.feedID }) { back = await ports.play(start) }
            guard !Task.isCancelled else { return }
            // A stopped feed gets its minute to come back, see watchPinned.
            if !back, !feedStopped || pin == nil { restore(original) }
            say("No other feed is playing either.", for: 6)
        case .notCheckable:
            // Nobody asked for this look, so do not stay on a feed nobody saw.
            if feedStopped, let start = feeds.first(where: { $0.id == pin?.feedID }) { _ = tune(start, original: original) }
            say("Can't read the picture right now. Try again in a moment.", for: 6)
        }
    }

    /// The channel's own address again, as a normal tune plays it.
    private func restore(_ original: URL) {
        BlackoutPin.shared.clear()
        died = false
        if let tileID { _ = MultiviewStore.shared.setLiveFeedURL(tileID: tileID, url: original) }
    }

    /// Plays one feed by its own address. The part after # never leaves the
    /// device; it makes a second try of the same feed a change of source.
    private func tune(_ feed: BlackoutFeed, original: URL) -> Bool {
        guard let channelID, let tile,
              let string = BlackoutFeedURL.forHash(original.absoluteString, feed.hash),
              var url = URL(string: string) else { return false }
        if url == tile.streamURL, let again = URL(string: string + "#again") { url = again }
        died = false
        // Pin first: the tile's source change reads it.
        BlackoutPin.shared.pin(channelID: channelID, feedID: feed.id, original: original, url: url)
        _ = MultiviewStore.shared.setLiveFeedURL(tileID: tile.id, url: url)
        debugLog("[BLACKOUT] playing feed \(feed.id) directly")
        return true
    }

    private struct Ports: BlackoutWalkPorts {
        let owner: BlackoutCheck
        let original: URL

        func sample() async -> [LumaFrame]? { await owner.sampleNow() }

        func play(_ feed: BlackoutFeed) async -> Bool {
            guard !Task.isCancelled, let tile = owner.tile else { return false }
            let previous = BlackoutPlayers.shared.player(for: tile.id)?.currentItem
            guard owner.tune(feed, original: original) else { return false }
            return await owner.awaitPicture(replacing: previous)
        }

        func progress(position: Int, total: Int, feed: BlackoutFeed) {
            owner.say("Checking feed \(position) of \(total): \(feed.name)")
        }
    }

    // MARK: Picture

    private func isPlaying() -> Bool {
        guard let tileID, let player = BlackoutPlayers.shared.player(for: tileID) else { return false }
        return player.currentItem?.status == .readyToPlay && player.timeControlStatus == .playing
    }

    /// Waits for a new item (not `previous`) to be showing picture.
    private func awaitPicture(replacing previous: AVPlayerItem?) async -> Bool {
        let deadline = Date().addingTimeInterval(25)
        while Date() < deadline {
            try? await Task.sleep(for: .milliseconds(300))
            guard !Task.isCancelled, !died, let tileID else { return false }
            if let item = BlackoutPlayers.shared.player(for: tileID)?.currentItem,
               item !== previous, isPlaying() {
                try? await Task.sleep(for: .milliseconds(2500))
                return !Task.isCancelled
            }
        }
        return false
    }

    /// Four frames about 0.7 s apart, or nil when the picture can't be read.
    private func sampleNow() async -> [LumaFrame]? {
        guard let tileID,
              let item = BlackoutPlayers.shared.player(for: tileID)?.currentItem else { return nil }
        let output = AVPlayerItemVideoOutput(pixelBufferAttributes: [
            kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA,
        ])
        item.add(output)
        defer { item.remove(output) }

        var frames: [LumaFrame] = []
        for i in 0..<4 {
            if i > 0 { try? await Task.sleep(for: .milliseconds(700)) }
            guard let image = await grab(output), let frame = Self.luma(image) else { return nil }
            frames.append(frame)
        }
        return frames
    }

    private func grab(_ output: AVPlayerItemVideoOutput) async -> CGImage? {
        for _ in 0..<15 {
            if Task.isCancelled { return nil }
            let time = output.itemTime(forHostTime: CACurrentMediaTime())
            if let buffer = output.copyPixelBuffer(forItemTime: time, itemTimeForDisplay: nil) {
                let image = CIImage(cvPixelBuffer: buffer)
                return imageContext.createCGImage(image, from: image.extent)
            }
            try? await Task.sleep(for: .milliseconds(100))
        }
        return nil
    }

    private static func luma(_ image: CGImage, width: Int = 96, height: Int = 54) -> LumaFrame? {
        var bytes = [UInt8](repeating: 0, count: width * height)
        let drawn = bytes.withUnsafeMutableBytes { raw -> Bool in
            guard let context = CGContext(data: raw.baseAddress, width: width, height: height,
                                          bitsPerComponent: 8, bytesPerRow: width,
                                          space: CGColorSpaceCreateDeviceGray(),
                                          bitmapInfo: CGImageAlphaInfo.none.rawValue) else { return false }
            context.draw(image, in: CGRect(x: 0, y: 0, width: width, height: height))
            return true
        }
        return drawn ? LumaFrame(width: width, height: height, luma: bytes) : nil
    }

    private func say(_ text: String?, for seconds: Double = 0) {
        clearTask?.cancel()
        message = text
        guard text != nil, seconds > 0 else { return }
        clearTask = Task {
            try? await Task.sleep(for: .seconds(seconds))
            if !Task.isCancelled { self.message = nil }
        }
    }
}

/// Sits over the player: follows the sole tile and draws the status line.
struct BlackoutCheckOverlay: View {
    @ObservedObject private var store = MultiviewStore.shared
    @ObservedObject private var check = BlackoutCheck.shared

    private var soleTile: MultiviewTile? {
        guard store.tiles.count == 1, store.sessionEngine != .mpv else { return nil }
        return store.tiles.first
    }

    var body: some View {
        VStack {
            if let message = check.message {
                Text(message)
                    .font(.headline)
                    .foregroundStyle(.white)
                    .multilineTextAlignment(.center)
                    .padding(.horizontal, 18)
                    .padding(.vertical, 10)
                    .background(Color.black.opacity(0.72), in: Capsule())
                    .padding(.top, 60)
            }
            Spacer()
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .allowsHitTesting(false)
        .task(id: soleTile.map { "\($0.id)|\($0.item.id)" }) {
            if let tile = soleTile {
                await check.watch(tile: tile)
            } else {
                check.detach()
                BlackoutPin.shared.clear()
            }
        }
        .onChange(of: soleTile?.streamURL) { _, url in
            if let url { check.tileURLChanged(url) }
        }
    }
}
