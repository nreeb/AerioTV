// FORK-ONLY, runner copy only: takes the place of AerioTVUITests.swift. Issue 280 on Apple TV.
// One step at a time (ROWS_STEP): opens Manage Groups, reads the rows from top to bottom, and in steps 1 and 2 moves Music up one place.
import XCTest

final class GroupKeep: XCTestCase {
    private let app = XCUIApplication()
    private let remote = XCUIRemote.shared
    private let env = ProcessInfo.processInfo.environment
    private var out: String { env["ROWS_OUT"] ?? NSTemporaryDirectory() }
    private var runName: String { env["ROWS_NAME"] ?? "?" }
    private var marks: String { "\(out)/tvOS-\(runName)-marks.txt" }

    private func pause(_ s: TimeInterval) { RunLoop.current.run(until: Date().addingTimeInterval(s)) }
    private func say(_ s: String) {
        let line = Data((s + "\n").utf8); let url = URL(fileURLWithPath: "\(out)/tvOS-\(runName).log")
        if let h = try? FileHandle(forWritingTo: url) { h.seekToEndOfFile(); h.write(line); try? h.close() } else { try? line.write(to: url) }
    }
    private func shot(_ what: String) { try? XCUIScreen.main.screenshot().pngRepresentation.write(to: URL(fileURLWithPath: "\(out)/tvOS-\(runName)-\(what).png")) }
    private func show(_ r: CGRect) -> String { "\(Int(r.minY)) to \(Int(r.maxY))" }

    private func focusFrame() -> CGRect {
        let hits = app.descendants(matching: .any).matching(NSPredicate(format: "hasFocus == true")).allElementsBoundByIndex.map(\.frame)
        return hits.filter { $0.width > 1 && $0.height > 1 }.min(by: { $0.width * $0.height < $1.width * $1.height }) ?? .zero
    }
    /// The group's name is a word of its own on its row. The guide behind the page has the same words, so take the one on the page's list.
    private func row(_ group: String) -> CGRect {
        let list = page(); let all = app.staticTexts.matching(NSPredicate(format: "label == %@", group)).allElementsBoundByIndex.map(\.frame)
        return all.last(where: { $0.minX >= list.minX && $0.maxX <= list.maxX }) ?? .zero
    }
    private var instruction: XCUIElement { app.staticTexts.matching(NSPredicate(format: "label BEGINSWITH 'Hold Select on a group'")).firstMatch }
    private func page() -> CGRect {
        let lists = app.scrollViews.containing(NSPredicate(format: "label BEGINSWITH 'Hold Select on a group'")).allElementsBoundByIndex.map(\.frame)
        return (lists.min(by: { $0.width * $0.height < $1.width * $1.height }) ?? app.frame).intersection(app.frame)
    }
    private func focused(_ group: String) -> Bool { let f = focusFrame(), r = row(group); return r.height > 0 && f.minY <= r.midY && r.midY <= f.maxY && f.height < 200 }

    private func rows() -> [String] {
        let list = page()
        let names = ["All Channels", "Hockey | NHL", "Hockey | AHL", "News", "Films", "Kids", "Music"]
        return app.staticTexts.allElementsBoundByIndex.map { ($0.label, $0.frame) }
            .filter { names.contains($0.0) && $0.1.minX >= list.minX && $0.1.maxX <= list.maxX && $0.1.height > 0 }
            .sorted { $0.1.minY < $1.1.minY }.map(\.0)
    }
    func testStep() throws {
        let step = env["ROWS_STEP"] ?? "?", group = "Music"
        app.launchArguments = ["-uiTestM3U", "http://127.0.0.1:8099/test.m3u", "-whatsNew.permanentlyDisabled", "YES", "-dsyncUpgradeOfferDeclined", "YES",
                               "-hasCompletedOnboarding", "YES", "-defaultTab", "livetv", "-channelGroupOrder.sortMode", "manual", "-uiTestMarks", marks]
        app.terminate(); app.launch()
        guard instruction.waitForExistence(timeout: 150) else { say("NOT OPEN \(step)"); shot("step\(step)-not-open"); say(String(app.debugDescription.prefix(5000))); return }
        pause(3); say("ROWS \(step) before: \(rows().joined(separator: "; "))"); shot("step\(step)-before")
        if step != "3" {
            for _ in 0..<20 { if focused(group) { break }; remote.press(.down); pause(0.6) }
            guard focused(group) else { say("NOT ON \(group): focus \(focusFrame()), row \(row(group))"); return }
            remote.press(.select, forDuration: 1.0); pause(1)
            guard app.staticTexts["Moving"].exists else { say("NOT PICKED UP: \(group)"); shot("step\(step)-not-picked"); return }
            remote.press(.up); pause(1); remote.press(.select); pause(1)
            say("ROWS \(step) after: \(rows().joined(separator: "; "))"); shot("step\(step)-after")
        }
        say("DONE \(step)"); pause(2); remote.press(.home); pause(3); app.terminate()
    }
}
