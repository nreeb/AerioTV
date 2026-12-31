// FORK-ONLY, runner copy only: takes the place of AerioTVUITests.swift. Issue 258 on Apple TV, with the remote.
// The app opens the channel by itself. After SY_BEFORE seconds of picture the Options panel is opened and "Audio later +100 ms" pressed SY_PRESSES times.
import XCTest

final class Sync: XCTestCase {
    private let app = XCUIApplication()
    private let remote = XCUIRemote.shared
    private let env = ProcessInfo.processInfo.environment
    private var out: String { env["SY_OUT"] ?? NSTemporaryDirectory() }
    private var runName: String { env["SY_NAME"] ?? "?" }
    private var marksPath: String { "\(out)/tvOS-\(runName)-marks.txt" }

    private func pause(_ s: TimeInterval) { RunLoop.current.run(until: Date().addingTimeInterval(s)) }
    private func say(_ s: String) {
        let line = Data((String(format: "%.3f ", Date().timeIntervalSince1970) + s + "\n").utf8); let url = URL(fileURLWithPath: "\(out)/tvOS-\(runName).log")
        if let h = try? FileHandle(forWritingTo: url) { h.seekToEndOfFile(); h.write(line); try? h.close() } else { try? line.write(to: url) }
    }
    private func shot(_ what: String) { try? XCUIScreen.main.screenshot().pngRepresentation.write(to: URL(fileURLWithPath: "\(out)/tvOS-\(runName)-\(what).png")) }
    private func seen(_ what: String) -> Bool { ((try? String(contentsOfFile: marksPath, encoding: .utf8)) ?? "").contains(what) }
    private func wait(_ seconds: Int, _ ok: () -> Bool) -> Bool {
        for _ in 0..<(seconds * 4) { if ok() { return true }; pause(0.25) }
        return false
    }
    // One look at the screen can take 5 to 20 s here, and the controls hide after about 5 s. So the way to Options is pressed without looking:
    // Select shows the controls with the focus on Pause; Options is the last button, 3 to the right, or 4 when the channel is rewound.
    private func openOptions(_ right: Int) -> Bool {
        for n in 1...3 {
            remote.press(.select); pause(1.2)
            for _ in 0..<right { remote.press(.right); pause(0.35) }
            remote.press(.select); pause(1.5); shot("2-options-try\(n)")
            if app.descendants(matching: .any).matching(NSPredicate(format: "label == '30 minutes'")).firstMatch.exists { return true }
            pause(8)
        }
        say("NO OPTIONS"); return false
    }
    /// The panel stays open. Down until the row with these words has the focus, then Select.
    private func choose(_ words: String) -> Bool {
        let row = app.descendants(matching: .any).matching(NSPredicate(format: "label == %@ AND hasFocus == true", words)).firstMatch
        for _ in 0..<24 { if row.exists { remote.press(.select); return true }; remote.press(.down); pause(0.4) }
        say("NOT CHOSEN \(words)"); return false
    }
    private func words() -> [String] {
        app.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS[c] 'audio' OR label CONTAINS[c] 'reset to'")).allElementsBoundByIndex.map(\.label)
    }

    func testSync() throws {
        let presses = Int(env["SY_PRESSES"] ?? "0") ?? 0
        app.launchArguments = ["-uiTestM3U", "http://127.0.0.1:8099/list.m3u", "-whatsNew.permanentlyDisabled", "YES", "-dsyncUpgradeOfferDeclined", "YES", "-hasCompletedOnboarding", "YES",
                               "-defaultTab", "livetv", "-liveRewindEnabled", "YES", "-uiTestMarks", marksPath, "-uiTestChannel", env["SY_CHANNEL"] ?? "1"]
        if let back = env["SY_BACK"], back != "0" { app.launchArguments += ["-uiTestBack", back] }
        app.launch()
        guard wait(150, { seen("PICTURE") }) else { say("NO PICTURE"); shot("0-no-picture"); return }
        pause(Double(env["SY_BEFORE"] ?? "45") ?? 45); shot("1-before")
        guard openOptions(app.launchArguments.contains("-uiTestBack") ? 4 : 3) else { shot("2-no-options"); say(String(app.debugDescription.prefix(5000))); return }
        pause(2); shot("2-options"); say("PANEL \(words())")
        if presses > 0 {
            guard choose("Audio later +100 ms") else { shot("3-no-row"); say(String(app.debugDescription.prefix(5000))); return }
            say("FIRST PRESS")
            for _ in 1..<presses { pause(0.25); remote.press(.select) }
            say("LAST PRESS"); pause(2); shot("3-after-presses"); say("PANEL \(words())")
        }
        remote.press(.menu); pause(Double(env["SY_AFTER"] ?? "45") ?? 45); shot("4-after"); say("DONE"); app.terminate()
    }
}
