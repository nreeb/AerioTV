// FORK-ONLY, runner copy only: takes the place of AerioTVUITests.swift. Issues 274 and 275 on Apple TV, with the remote.
import XCTest

final class Start: XCTestCase {
    private let app = XCUIApplication()
    private let remote = XCUIRemote.shared
    private let env = ProcessInfo.processInfo.environment
    private var out: String { env["PICK_OUT"] ?? NSTemporaryDirectory() }
    private var runName: String { env["PICK_NAME"] ?? "?" }
    private var part: String { env["PICK_PART"] ?? "past" }
    private let t0 = Date()

    private func pause(_ s: TimeInterval) { RunLoop.current.run(until: Date().addingTimeInterval(s)) }
    private func say(_ s: String) {
        let line = Data("\(Int(Date().timeIntervalSince(t0)))s \(s)\n".utf8); let url = URL(fileURLWithPath: "\(out)/tvOS-\(runName).log")
        if let h = try? FileHandle(forWritingTo: url) { h.seekToEndOfFile(); h.write(line); try? h.close() } else { try? line.write(to: url) }
    }
    private func shot(_ what: String) { try? XCUIScreen.main.screenshot().pngRepresentation.write(to: URL(fileURLWithPath: "\(out)/tvOS-\(runName)-\(what).png")); say("SHOT \(what)") }
    private func press(_ b: XCUIRemote.Button, _ wait: TimeInterval = 1) { remote.press(b); pause(wait) }
    private func hits(_ type: XCUIElement.ElementType) -> [XCUIElement] {
        app.descendants(matching: type).matching(NSPredicate(format: "hasFocus == true")).allElementsBoundByIndex
    }
    private func focused() -> String {
        if let label = hits(.button).map(\.label).last(where: { !$0.isEmpty }) { return label }
        // In a guide cell only the time has the focus, not the title. The title is right above it, in the same cell.
        let all = hits(.any), frames = all.map(\.frame).filter { $0.width > 1 && $0.height > 1 && $0.height < 200 }
        if let first = frames.first {
            let f = frames.dropFirst().reduce(first) { $0.union($1) }
            let titles = app.staticTexts.matching(NSPredicate(format: "label BEGINSWITH 'Program '")).allElementsBoundByIndex.map { ($0.label, $0.frame) }
            if f.height < 200, let t = titles.first(where: { $0.1.height > 0 && $0.1.minX > f.minX - 15 && $0.1.minX < f.minX + 60 && $0.1.midY > f.minY - 80 && $0.1.midY < f.maxY }) { return t.0 }
        }
        return all.map(\.label).last(where: { !$0.isEmpty }) ?? "nothing"
    }
    private func details() {
        for e in hits(.any) { say("FOCUS \(e.elementType.rawValue) [\(e.label)] \(e.frame)") }
        for t in app.staticTexts.matching(NSPredicate(format: "label BEGINSWITH 'Program '")).allElementsBoundByIndex.prefix(12) { say("TITLE [\(t.label)] \(t.frame)") }
    }
    private func go(_ b: XCUIRemote.Button, to text: String, tries: Int) -> Bool {
        for _ in 0..<tries { if focused().hasPrefix(text) { return true }; press(b) }
        return focused().hasPrefix(text)
    }
    private func there(_ text: String) -> Bool { app.descendants(matching: .any).matching(NSPredicate(format: "label == %@", text)).firstMatch.exists }
    /// Holds Select on the program and says which of these the menu has.
    private func menu(_ what: String) -> [String] {
        say("HOLD on [\(focused())]"); remote.press(.select, forDuration: 1.5); pause(3)
        let has = ["Watch", "Play from Beginning", "Watch from Start", "Record from Now", "Program Info"].filter { app.buttons[$0].exists }
        say("MENU \(what): \(has.joined(separator: " | "))"); shot("\(what)-menu"); return has
    }
    private func leave() {
        for _ in 0..<4 { press(.menu, 5); if focused().hasPrefix("Program ") { break } }
        say("BACK on [\(focused())]")
    }
    private let waiting = "Waiting for more of this program", noMore = "No more of this program is available yet"

    func testStart() throws {
        app.launchArguments = ["-uiTestDispatcharr", "http://127.0.0.1:8099", "-whatsNew.permanentlyDisabled", "YES", "-dsyncUpgradeOfferDeclined", "YES",
                               "-hasCompletedOnboarding", "YES", "-defaultTab", "livetv"]
        app.launch(); pause(45)
        guard go(.down, to: "Program On Now", tries: 8) else { say("NO GUIDE: focus on \(focused())"); shot("0-no-guide"); details(); return }
        press(.down); if part == "stopped" { press(.down) }
        shot("1-guide"); say("AT [\(focused())]")
        switch part { case "past": try past(); case "now": try now(); default: try stopped() }
        app.terminate()
    }

    private func past() throws {
        // 274: watch part of a program that is over, leave, come back.
        guard go(.left, to: "Program Before", tries: 4) else { say("NO PAST: focus on \(focused())"); shot("2-no-past"); details(); return }
        press(.select, 25); shot("2-opened")
        for _ in 0..<5 { press(.right, 0.4) }
        pause(20); shot("3-further-on"); leave()
        let past = menu("4-before")
        if past.contains("Play from Beginning") {
            guard go(.down, to: "Play from Beginning", tries: 4) else { say("NOT REACHED: focus on \(focused())"); return }
        }
        say("CHOOSE [\(focused())]"); press(.select, 12); shot("5-came-back"); say("DONE")
    }

    private func now() throws {
        // 275: the program that is on.
        guard menu("6-on-now").contains("Watch from Start") else { press(.menu, 2); say("NO WATCH FROM START"); say("DONE"); return }
        guard go(.down, to: "Watch from Start", tries: 4) else { say("NOT REACHED: focus on \(focused())"); return }
        press(.select, 12); shot("7-from-start")
        for _ in 0..<14 { press(.right, 0.3) }
        pause(5); shot("8-skipped-as-far-as-it-goes")
        var before = ""
        for i in 1...18 { pause(14); let s = there(waiting) ? waiting : "-"; say("STATUS \(s)"); if s != before || i % 4 == 0 { before = s; shot("9-later-\(String(format: "%02d", i))") } }
        say("DONE")
    }

    private func stopped() throws {
        // The same on a channel whose archive stopped.
        guard menu("a-stopped").contains("Watch from Start"), go(.down, to: "Watch from Start", tries: 4) else { say("NOT OFFERED"); return }
        press(.select, 10); var last = ""
        for _ in 0..<45 {
            let now = there(noMore) ? noMore : there(waiting) ? waiting : "-"
            if now != last { last = now; say("STATUS \(now)"); shot("b-\(now == noMore ? "no-more" : now == waiting ? "waiting" : "playing")") }
            if now == noMore { break }
            pause(8)
        }
        press(.left, 0.4); press(.left, 15); shot("c-gone-back"); say("DONE")
    }
}
