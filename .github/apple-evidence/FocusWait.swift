// FORK-ONLY, runner copy only: takes the place of AerioTVUITests.swift. Issue 255 on Apple TV.
// Plays a made-up channel, then opens the controls with Select again and again; each time they hide by themselves. The app writes the times.
import XCTest

final class FocusWait: XCTestCase {
    private let app = XCUIApplication()
    private let remote = XCUIRemote.shared
    private let env = ProcessInfo.processInfo.environment
    private var out: String { env["ROWS_OUT"] ?? NSTemporaryDirectory() }
    private var runName: String { env["ROWS_NAME"] ?? "?" }
    private var marksPath: String { "\(out)/tvOS-\(runName)-marks.txt" }

    private func pause(_ s: TimeInterval) { RunLoop.current.run(until: Date().addingTimeInterval(s)) }
    private func say(_ s: String) {
        let line = Data((s + "\n").utf8); let url = URL(fileURLWithPath: "\(out)/tvOS-\(runName).log")
        if let h = try? FileHandle(forWritingTo: url) { h.seekToEndOfFile(); h.write(line); try? h.close() } else { try? line.write(to: url) }
    }
    private func shot(_ what: String) { try? XCUIScreen.main.screenshot().pngRepresentation.write(to: URL(fileURLWithPath: "\(out)/tvOS-\(runName)-\(what).png")) }
    private func focused() -> String {
        let hits = app.descendants(matching: .button).matching(NSPredicate(format: "hasFocus == true")).allElementsBoundByIndex
        return hits.map(\.label).last(where: { !$0.isEmpty }) ?? "nothing"
    }
    /// The smallest thing on screen that has the focus.
    private func focusFrame() -> CGRect {
        let hits = app.descendants(matching: .any).matching(NSPredicate(format: "hasFocus == true")).allElementsBoundByIndex.map(\.frame)
        return hits.filter { $0.width > 1 && $0.height > 1 }.min(by: { $0.width * $0.height < $1.width * $1.height }) ?? .zero
    }
    /// SHOW or HIDE, whichever the app wrote last.
    private func state() -> String {
        let text = (try? String(contentsOfFile: marksPath, encoding: .utf8)) ?? ""
        return text.split(separator: "\n").compactMap { $0.split(separator: " ").dropFirst().first.map(String.init) }.last(where: { $0 == "SHOW" || $0 == "HIDE" }) ?? "none"
    }
    private func wait(for want: String, _ seconds: Int) -> Bool {
        for _ in 0..<(seconds * 4) { if state() == want { return true }; pause(0.25) }
        return false
    }

    func testFocusWait() throws {
        app.launchArguments = ["-uiTestM3U", "http://127.0.0.1:8099/test.m3u", "-uiTestEPG", "http://127.0.0.1:8099/test.xml", "-whatsNew.permanentlyDisabled", "YES",
                               "-dsyncUpgradeOfferDeclined", "YES", "-hasCompletedOnboarding", "YES", "-defaultTab", "livetv", "-uiTestMarks", marksPath]
        app.terminate(); app.launch(); pause(25); shot("1-guide"); say("in the guide the focus is on \(focused())")
        // Down from the tabs over the groups and the clock into the channel rows; Select there plays the channel.
        for n in 1...10 {
            let f = focusFrame(); say("focus \(n) is at \(Int(f.minX)),\(Int(f.minY)) \(Int(f.width))x\(Int(f.height))")
            if f.minY >= 325 { break }
            remote.press(.down); pause(1.5)
        }
        shot("1b-row")
        for n in 1...2 where state() == "none" { remote.press(.select); pause(12); say("Select \(n) on a channel: controls \(state())") }
        shot("2-channel")
        guard state() != "none" else { say("NO PLAYER"); say(app.debugDescription.prefix(6000).description); return }
        for n in 1...10 {
            guard wait(for: "HIDE", 20) else { say("NOT HIDDEN before opening \(n)"); shot("not-hidden-\(n)"); remote.press(.menu); pause(3); continue }
            pause(1.5); remote.press(.select)
            guard wait(for: "SHOW", 5) else { say("NOT SHOWN by opening \(n)"); shot("not-shown-\(n)"); continue }
            if n == 1 { pause(0.7); say("opening 1: the focus is on \(focused())"); shot("3-controls") }
        }
        _ = wait(for: "HIDE", 20); pause(2); say("DONE"); app.terminate()
    }
}
