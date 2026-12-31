// FORK-ONLY, runner copy only: takes the place of AerioTVUITests.swift. Issue 282 on Apple TV, with the remote.
import XCTest

final class BackGuide: XCTestCase {
    private let app = XCUIApplication()
    private let remote = XCUIRemote.shared
    private let env = ProcessInfo.processInfo.environment
    private var out: String { env["PICK_OUT"] ?? NSTemporaryDirectory() }
    private var runName: String { env["PICK_NAME"] ?? "?" }
    private var marksPath: String { "\(out)/tvOS-\(runName)-marks.txt" }

    private func pause(_ s: TimeInterval) { RunLoop.current.run(until: Date().addingTimeInterval(s)) }
    private func say(_ s: String) {
        let line = Data((s + "\n").utf8); let url = URL(fileURLWithPath: "\(out)/tvOS-\(runName).log")
        if let h = try? FileHandle(forWritingTo: url) { h.seekToEndOfFile(); h.write(line); try? h.close() } else { try? line.write(to: url) }
    }
    private func shot(_ what: String) { try? XCUIScreen.main.screenshot().pngRepresentation.write(to: URL(fileURLWithPath: "\(out)/tvOS-\(runName)-\(what).png")) }
    private func marks(_ what: String) -> Int {
        ((try? String(contentsOfFile: marksPath, encoding: .utf8)) ?? "").split(separator: "\n").filter { $0.hasPrefix(what) }.count
    }
    private func wait(_ what: String, _ more: Int = 0, _ seconds: Int) -> Bool {
        for _ in 0..<(seconds * 4) { if marks(what) > more { return true }; pause(0.25) }
        return false
    }
    /// The smallest thing on screen that has the focus.
    private func focusFrame() -> CGRect {
        let hits = app.descendants(matching: .any).matching(NSPredicate(format: "hasFocus == true")).allElementsBoundByIndex.map(\.frame)
        return hits.filter { $0.width > 1 && $0.height > 1 }.min(by: { $0.width * $0.height < $1.width * $1.height }) ?? .zero
    }

    func testBack() throws {
        let part = env["PICK_PART"] ?? "", tabs = !part.hasPrefix("none")
        app.launchArguments = ["-uiTestDispatcharr", "http://127.0.0.1:8099", "-whatsNew.permanentlyDisabled", "YES", "-dsyncUpgradeOfferDeclined", "YES",
                               "-hasCompletedOnboarding", "YES", "-defaultTab", "livetv", "-uiTestMarks", marksPath, "-uiTestTabs", tabs ? "YES" : "NO", "-uiTestHold", String(part.suffix(1)), "-uiTestOnly", String(part.prefix(4))]
        app.launch()
        if tabs { for t in part.hasPrefix("movi") ? ["movies"] : part.hasPrefix("sett") ? ["settings"] : ["movies", "tvshows", "settings"] { if wait("TAB \(t)", 0, 170) { pause(7); shot("1-tab-\(t)") } else { say("TAB NOT OPENED \(t)") } } }
        guard wait("GO", 0, 500) else { say("NOT READY"); shot("0-not-ready"); return }
        shot("2-guide")
        for n in 1...12 {
            let f = focusFrame(); say("focus \(n) is at \(Int(f.minX)),\(Int(f.minY)) \(Int(f.width))x\(Int(f.height))")
            if f.minY >= 325 { break }
            remote.press(.down); pause(1.5)
        }
        shot("3-row")
        for n in 1...8 {
            let before = marks("BACK"); remote.press(.select); pause(10)
            if n == 1 { shot("4-channel") }
            // The first Back may only bring up the player's controls; the next one closes it. Never two within the app's double-press time.
            var presses = 0
            while marks("BACK") == before && presses < 3 { remote.press(.menu); presses += 1; _ = wait("BACK", before, 6) }
            say(marks("BACK") > before ? "round \(n): back in the guide, Back pressed \(presses) times" : "round \(n): NOT BACK")
            if n == 1 || marks("BACK") == before { shot("5-back-\(n)") }
            pause(3)
        }
        // One more, not timed: the Mac looks at what the app is doing meanwhile.
        remote.press(.select); pause(10); say("LOOK"); pause(2); remote.press(.menu); pause(9)
        say("DONE"); app.terminate()
    }
}
