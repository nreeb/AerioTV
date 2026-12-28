// FORK-ONLY, runner copy only: takes the place of AerioTVUITests.swift. Issues 270 and 273 on Apple TV.
// Picks a group up in Manage Groups with a held Select, moves it with Down or Up, and reads after each press where its row is.
import XCTest

final class GroupMove: XCTestCase {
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

    /// Puts the focus on the group, holds Select, presses the direction and reads the row each time.
    private func move(_ group: String, _ way: XCUIRemote.Button, _ word: String, presses: Int) {
        for _ in 0..<40 { if focused(group) { break }; remote.press(.down); pause(0.6) }
        guard focused(group) else { say("NOT ON \(group): focus \(focusFrame()), row \(row(group))"); shot("not-on-\(word)"); return }
        remote.press(.select, forDuration: 1.0); pause(1)
        guard app.staticTexts["Moving"].exists else { say("NOT PICKED UP: \(group)"); shot("not-picked-\(word)"); return }
        shot("\(word)-0"); let list = page(); say("the list shows \(show(list)); \(group) picked up at \(show(row(group)))")
        for n in 1...presses {
            remote.press(way); pause(0.9)
            let r = row(group); let whole = r.height > 0 && r.minY >= list.minY && r.maxY <= list.maxY
            say("MOVE \(word) \(n): \(group) at \(show(r)), \(whole ? "in view" : "OUT OF VIEW")")
            if [3, 8, presses].contains(n) { shot("\(word)-\(n)") }
        }
        remote.press(.select); pause(1)
        say("PUT DOWN \(word): \(app.staticTexts["Moving"].exists ? "still moving" : "done"); \(group) at \(show(row(group)))"); shot("\(word)-put-down")
    }
    private func open() -> Bool {
        app.terminate(); app.launch()
        guard instruction.waitForExistence(timeout: 150) else { say("NOT OPEN"); shot("not-open"); say(String(app.debugDescription.prefix(5000))); return false }
        pause(3); return true
    }

    func testMove() throws {
        app.launchArguments = ["-uiTestM3U", "http://127.0.0.1:8099/test.m3u", "-whatsNew.permanentlyDisabled", "YES", "-dsyncUpgradeOfferDeclined", "YES",
                               "-hasCompletedOnboarding", "YES", "-defaultTab", "livetv", "-channelGroupOrder.sortMode", "manual", "-uiTestMarks", marks]
        if open() { move("Group 01", .down, "Down", presses: 12); remote.press(.menu); pause(4); shot("guide") }
        if open() { move("Group 22", .up, "Up", presses: 12) }
        say("DONE"); app.terminate()
    }
}
