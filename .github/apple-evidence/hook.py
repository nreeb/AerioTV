"""FORK-ONLY, runner copy only. Opens the channel named by -uiTestChannel and writes down when a white picture is shown."""
import os, pathlib
def put(path, a, b):
    p = pathlib.Path(path); s = p.read_text(); assert s.count(a) == 1, (path, a, s.count(a)); p.write_text(s.replace(a, b))
H = 'Features/Home/HomeView.swift'
a = '            debugLog("🔶 MainTabView.onAppear: done")\n'; put(H, a, a + '            UITestSync.run()\n')
seed = '''if let ms = Int((UserDefaults.standard.string(forKey: "uiTestSync") ?? "").replacingOccurrences(of: "minus", with: "-")) { AudioSyncMemory().save(ms, channelID: AudioSyncControl.key(c.id)); mark("SAVED \\(ms)") }''' if os.path.exists('App/AudioSyncControl.swift') else ''
p = pathlib.Path(H); s = p.read_text()
if 'import AVFoundation' not in s: s = s.replace('import SwiftUI\n', 'import SwiftUI\nimport AVFoundation\n', 1)
p.write_text(s + '''
/// CI only, never committed. One line for each thing seen, to the file named by -uiTestMarks.
@MainActor enum UITestSync {
    static var file: FileHandle?, started = false, watched: ObjectIdentifier?
    static func mark(_ s: String, at: Double = Date().timeIntervalSince1970) {
        if file == nil, let path = UserDefaults.standard.string(forKey: "uiTestMarks") {
            FileManager.default.createFile(atPath: path, contents: nil); file = FileHandle(forWritingAtPath: path)
        }
        file?.write(Data((String(format: "%.3f ", at) + s + "\\n").utf8))
    }
    static func run() {
        guard !started, let number = UserDefaults.standard.string(forKey: "uiTestChannel") else { return }
        started = true
        Task { @MainActor in
            for _ in 0..<240 where ChannelStore.shared.channels.count < 3 { try? await Task.sleep(for: .milliseconds(500)) }
            try? await Task.sleep(for: .seconds(3))
            guard let c = ChannelStore.shared.channels.first(where: { $0.name == "Channel \\(number)" }) else { mark("NO CHANNEL"); return }
            ''' + seed + '''
            mark("OPEN"); NowPlayingManager.shared.tuneDirect(c)
        }
    }
    static func watch(_ player: AVPlayer) {
        guard started, watched != ObjectIdentifier(player) else { return }
        let id = ObjectIdentifier(player); watched = id
        Task { @MainActor [weak player] in
            var item: AVPlayerItem?, out: AVPlayerItemVideoOutput?, white = false, frame = 0.0, looked = 0.0, back = Double(UserDefaults.standard.string(forKey: "uiTestBack") ?? "") ?? 0, first = 0.0
            while watched == id {
                guard let p = player else { return }
                let now = Date().timeIntervalSince1970
                if p.currentItem !== item, let new = p.currentItem {
                    item = new; let o = AVPlayerItemVideoOutput(pixelBufferAttributes: [kCVPixelBufferPixelFormatTypeKey as String: Int(kCVPixelFormatType_420YpCbCr8BiPlanarFullRange)])
                    new.add(o); out = o; mark("ITEM")
                }
                if let out, let item {
                    let t = out.itemTime(forHostTime: CACurrentMediaTime()); var shown = CMTime.invalid
                    if out.hasNewPixelBuffer(forItemTime: t), let b = out.copyPixelBuffer(forItemTime: t, itemTimeForDisplay: &shown) {
                        if frame == 0 { first = now; mark("PICTURE") } else if now - frame > 0.5 { mark(String(format: "STOOD %.2f", now - frame)) }
                        frame = now
                        CVPixelBufferLockBaseAddress(b, .readOnly)
                        var sum = 0, n = 0
                        if let base = CVPixelBufferGetBaseAddressOfPlane(b, 0)?.assumingMemoryBound(to: UInt8.self) {
                            let w = CVPixelBufferGetWidthOfPlane(b, 0), h = CVPixelBufferGetHeightOfPlane(b, 0), row = CVPixelBufferGetBytesPerRowOfPlane(b, 0)
                            for y in stride(from: 4, to: h, by: 24) { for x in stride(from: 4, to: w, by: 24) { sum += Int(base[y * row + x]); n += 1 } }
                        }
                        CVPixelBufferUnlockBaseAddress(b, .readOnly)
                        let bright = n > 0 && sum / n > 150
                        if bright, !white { mark(String(format: "FLASH %.3f", shown.seconds), at: now - max(0, min(0.5, (t - shown).seconds))) }
                        white = bright
                    }
                    if now - looked > 4 {
                        looked = now
                        let end = (item.seekableTimeRanges.last?.timeRangeValue).map { CMTimeRangeGetEnd($0).seconds } ?? 0, at = p.currentTime().seconds
                        mark(String(format: "BEHIND %.1f at %.1f", end - at, at))
                        if back > 0, first > 0, now - first > 35 { p.seek(to: CMTime(seconds: at - back, preferredTimescale: 600), completionHandler: { _ in }); mark("BACK"); back = 0 }
                    }
                }
                try? await Task.sleep(for: .milliseconds(8))
            }
        }
    }
}
''')
a = '        self.applyGravity = applyGravity\n        wireCommands(player)\n'; put('App/PlayerView.swift', a, a + '        UITestSync.watch(player)\n')
print('hook: opens a channel and watches for white pictures')
# The project's own remote-control test target runs the check. Its strict Swift 6 mode refuses plain XCUITest code.
p = pathlib.Path('Aerio.xcodeproj/project.pbxproj'); s = p.read_text()
a = 'SWIFT_VERSION = 6.0;\n\t\t\t\tTARGETED_DEVICE_FAMILY = 3;\n\t\t\t\tTEST_TARGET_NAME = Aerio_tvOS;'
if a in s:
    assert s.count(a) == 2, s.count(a)
    p.write_text(s.replace(a, a.replace('6.0', '5.0'))); print('hook: remote-control test target')
