// FORK-ONLY, runner copy only: takes the place of AerioTVUITests.swift. Issue 268 on Apple TV, with the remote.
// The app opens the channel by itself. BO_PRESSES is how often "Blackout detected" is chosen in the player's options; 0 leaves the remote alone.
import XCTest

final class Blackout: XCTestCase {
    private let app = XCUIApplication()
    private let remote = XCUIRemote.shared
    private let env = ProcessInfo.processInfo.environment
    private var out: String { env["BO_OUT"] ?? NSTemporaryDirectory() }
    private var runName: String { env["BO_NAME"] ?? "?" }
    private var marksPath: String { "\(out)/tvOS-\(runName)-marks.txt" }

    private func pause(_ s: TimeInterval) { RunLoop.current.run(until: Date().addingTimeInterval(s)) }
    private func say(_ s: String) {
        let line = Data((s + "\n").utf8); let url = URL(fileURLWithPath: "\(out)/tvOS-\(runName).log")
        if let h = try? FileHandle(forWritingTo: url) { h.seekToEndOfFile(); h.write(line); try? h.close() } else { try? line.write(to: url) }
    }
    private func shot(_ what: String) { try? XCUIScreen.main.screenshot().pngRepresentation.write(to: URL(fileURLWithPath: "\(out)/tvOS-\(runName)-\(what).png")) }
    private func marks() -> [String] { ((try? String(contentsOfFile: marksPath, encoding: .utf8)) ?? "").split(separator: "\n").map { String($0.drop { $0 != " " }.dropFirst()) } }
    private func wait(_ seconds: Int, _ ok: () -> Bool) -> Bool {
        for _ in 0..<(seconds * 4) { if ok() { return true }; pause(0.25) }
        return false
    }
    private func ended(_ s: String) -> Bool { ["SAYS Playing ", "SAYS All streams", "SAYS No other feed", "SAYS Can't read", "SAYS This feed stopped. Back"].contains { s.hasPrefix($0) } }
    private func focusFrame() -> CGRect {
        let hits = app.descendants(matching: .any).matching(NSPredicate(format: "hasFocus == true")).allElementsBoundByIndex.map(\.frame)
        return hits.filter { $0.width > 1 && $0.height > 1 }.min(by: { $0.width * $0.height < $1.width * $1.height }) ?? .zero
    }
    /// Moves the focus to the button or row with these words and presses Select.
    private func choose(_ words: String) -> Bool {
        for _ in 0..<14 {
            let c = app.descendants(matching: .any).matching(NSPredicate(format: "label == %@", words)).allElementsBoundByIndex.map(\.frame).last { $0.height > 0 } ?? .zero, f = focusFrame()
            if c.height > 0, f.insetBy(dx: -4, dy: -4).contains(CGPoint(x: c.midX, y: c.midY)), f.height < 200 { remote.press(.select); return true }
            // The controls are hidden (their buttons can still have a place on the screen): Select shows them.
            if c.height == 0 || f.height > 900 { remote.press(.select); pause(1) }
            else if f.minY <= c.midY, c.midY <= f.maxY { remote.press(c.midX > f.midX ? .right : .left) }
            else { remote.press(f.midY < c.midY ? .down : .up) }
            pause(0.7)
        }
        say("NOT CHOSEN \(words): focus \(focusFrame())"); return false
    }

    func testBlackout() throws {
        let presses = Int(env["BO_PRESSES"] ?? "0") ?? 0, look = Int(env["BO_LOOK"] ?? "60") ?? 60
        app.launchArguments = ["-uiTestDispatcharr", "http://127.0.0.1:8099", "-whatsNew.permanentlyDisabled", "YES", "-dsyncUpgradeOfferDeclined", "YES", "-hasCompletedOnboarding", "YES",
                               "-defaultTab", "livetv", "-uiTestMarks", marksPath, "-uiTestChannel", env["BO_CHANNEL"] ?? "5", "-autoDetectBlackouts", presses == 0 ? "YES" : "NO"]
        app.launch()
        guard wait(150, { marks().contains("OPEN") }) else { say("NOT OPENED"); shot("0-not-opened"); return }
        pause(14); shot("1-start")
        if presses == 0 {
            // By itself: nobody touches the remote.
            if wait(look, { marks().contains(where: ended) }) { pause(1.5); shot("2-says"); pause(12) }
            shot("3-end"); say("DONE"); app.terminate(); return
        }
        for n in 1...presses {
            let before = marks().count
            guard choose("Options") else { shot("\(n)-no-options"); say(String(app.debugDescription.prefix(5000))); return }
            pause(1.5); shot("press\(n)-1-options")
            guard choose("Blackout detected") else { shot("\(n)-no-row"); say(String(app.debugDescription.prefix(5000))); return }
            _ = wait(20) { marks().dropFirst(before).contains { $0.hasPrefix("SAYS Checking feed") } }; pause(0.5); shot("press\(n)-2-checking")
            if !wait(90, { marks().dropFirst(before).contains(where: ended) }) { say("NO ANSWER to press \(n)") }
            pause(1); shot("press\(n)-3-says")
            // The stream is stopped 12 s later. Two pictures at the end show whether it moves.
            for k in 1...4 { pause(Double(look) / 4); shot("after-\(k)") }
            pause(2); shot("after-5")
        }
        say("DONE"); app.terminate()
    }
}
