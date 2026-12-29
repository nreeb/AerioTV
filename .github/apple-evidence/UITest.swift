// FORK-ONLY, runner copy only: takes the place of AerioTVUITests.swift. Issue 259 on Apple TV.
// On a settings page: goes down to one setting with the remote, opens its list and takes one choice.
import XCTest

final class Choose: XCTestCase {
    private let app = XCUIApplication()
    private let remote = XCUIRemote.shared
    private let env = ProcessInfo.processInfo.environment
    private var out: String { env["PICK_OUT"] ?? NSTemporaryDirectory() }
    private var runName: String { env["PICK_NAME"] ?? "?" }

    private func pause(_ s: TimeInterval) { RunLoop.current.run(until: Date().addingTimeInterval(s)) }
    private func say(_ s: String) {
        let line = Data((s + "\n").utf8); let url = URL(fileURLWithPath: "\(out)/tvOS-\(runName).log")
        if let h = try? FileHandle(forWritingTo: url) { h.seekToEndOfFile(); h.write(line); try? h.close() } else { try? line.write(to: url) }
    }
    private func shot(_ what: String) { try? XCUIScreen.main.screenshot().pngRepresentation.write(to: URL(fileURLWithPath: "\(out)/tvOS-\(runName)-\(what).png")) }
    private func press(_ b: XCUIRemote.Button) { remote.press(b); pause(0.8) }
    private func focused() -> String {
        for type in [XCUIElement.ElementType.button, .any] {
            let hits = app.descendants(matching: type).matching(NSPredicate(format: "hasFocus == true")).allElementsBoundByIndex
            if let label = hits.map(\.label).last(where: { !$0.isEmpty }) { return label }
        }
        return "nothing"
    }
    /// Presses until what has the focus starts with `text`.
    private func go(_ b: XCUIRemote.Button, to text: String, tries: Int) -> Bool {
        for _ in 0..<tries { if focused().hasPrefix(text) { return true }; press(b) }
        return focused().hasPrefix(text)
    }

    func testChoose() throws {
        let row = env["PICK_ROW"] ?? "", choice = env["PICK_CHOICE"] ?? ""
        app.launchArguments = ["-uiTestDispatcharr", "http://127.0.0.1:8099", "-whatsNew.permanentlyDisabled", "YES", "-dsyncUpgradeOfferDeclined", "YES",
                               "-hasCompletedOnboarding", "YES", "-defaultTab", "settings", "-uiTestPage", env["PICK_PAGE"] ?? ""]
        app.launch()
        let there = app.descendants(matching: .any).matching(NSPredicate(format: "label BEGINSWITH %@", row)).firstMatch
        guard there.waitForExistence(timeout: 180) else { say("NOT OPEN: focus on \(focused())"); shot("not-open"); say("DONE"); return }
        pause(8)
        guard go(.down, to: row, tries: 45) else { say("NOT THERE: focus on \(focused())"); shot("not-there"); say("DONE"); return }
        say("ROW [\(focused())]"); shot("1-row"); press(.select); pause(2); shot("2-list")
        say("LIST " + app.buttons.allElementsBoundByIndex.map(\.label).filter { $0.contains("Day") || $0.hasPrefix("All") }.joined(separator: " | "))
        guard go(.down, to: choice, tries: 6) || go(.up, to: choice, tries: 6) else { say("NO CHOICE: focus on \(focused())"); shot("no-choice"); say("DONE"); return }
        press(.select); pause(3); say("NOW [\(focused())]"); shot("3-chosen"); pause(25); say("CHOSEN"); say("DONE")
        app.terminate()
    }
}
