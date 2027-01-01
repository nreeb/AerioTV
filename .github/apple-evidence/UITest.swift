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
    private func leave() {
        for _ in 0..<4 { press(.menu, 5); if focused().hasPrefix("Program ") { break } }
        say("BACK on [\(focused())]")
    }
    private func screenSays(_ when: String) {
        let t = app.staticTexts.allElementsBoundByIndex.prefix(25).map(\.label).filter { !$0.isEmpty }
        say("SCREEN \(when): \(t.joined(separator: " | "))"); shot(when)
    }

    /// A program that is over: skip ahead to what the first part did not hold, or leave and come back to it.
    func testStart() throws {
        app.launchArguments = ["-uiTestDispatcharr", "http://127.0.0.1:8099", "-whatsNew.permanentlyDisabled", "YES", "-dsyncUpgradeOfferDeclined", "YES",
                               "-hasCompletedOnboarding", "YES", "-defaultTab", "livetv"]
        app.launch(); pause(45)
        guard go(.down, to: "Program On Now", tries: 8) else { say("NO GUIDE: focus on \(focused())"); shot("0-no-guide"); details(); return }
        press(.down)   // channel 1 has no catch-up
        guard go(.left, to: "Program Before", tries: 4) else { say("NO PAST: focus on \(focused())"); shot("0-no-past"); details(); return }
        press(.select, 20); screenSays("1-opened")
        if part == "skip" { for _ in 0..<7 { press(.right, 0.4) } }
        else {
            for _ in 0..<2 { press(.right, 0.4) }
            pause(20); screenSays("2-further-on"); leave(); press(.select, 0.1)
        }
        say("ACTED"); pause(6); screenSays("3-after-6s"); pause(20); screenSays("4-after-26s"); pause(40); screenSays("5-after-66s")
        say("DONE"); app.terminate()
    }
}
