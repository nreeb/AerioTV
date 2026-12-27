// FORK-ONLY, runner copy only: takes the place of AerioTVUITests.swift. Issue 249 on Apple TV.
// Opens a made-up show with 3 seasons and presses Up or Down once on the remote, then reads what has the focus.
import XCTest

final class ShowRows: XCTestCase {
    private let app = XCUIApplication()
    private let remote = XCUIRemote.shared
    private let env = ProcessInfo.processInfo.environment
    private var out: String { env["ROWS_OUT"] ?? NSTemporaryDirectory() }
    private var runName: String { env["ROWS_NAME"] ?? "?" }

    private func pause(_ s: TimeInterval) { RunLoop.current.run(until: Date().addingTimeInterval(s)) }
    private func say(_ s: String) {
        let line = Data((s + "\n").utf8); let url = URL(fileURLWithPath: "\(out)/tvOS-\(runName).log")
        if let h = try? FileHandle(forWritingTo: url) { h.seekToEndOfFile(); h.write(line); try? h.close() } else { try? line.write(to: url) }
    }
    private func shot(_ what: String) { try? XCUIScreen.main.screenshot().pngRepresentation.write(to: URL(fileURLWithPath: "\(out)/tvOS-\(runName)-\(what).png")) }
    private func press(_ b: XCUIRemote.Button, _ n: Int = 1) { for _ in 0..<n { remote.press(b); pause(0.9) } }

    /// The words on what has the focus, "nothing" when nothing has.
    private func focused() -> String {
        for type in [XCUIElement.ElementType.button, .any] {
            let hits = app.descendants(matching: type).matching(NSPredicate(format: "hasFocus == true")).allElementsBoundByIndex
            if let label = hits.map(\.label).last(where: { !$0.isEmpty }) { return label }
        }
        return "nothing"
    }
    private func episode(_ label: String) -> Int? {
        guard !label.contains("Play"), let r = label.range(of: "\\bE[0-9]+\\b", options: .regularExpression) else { return nil }
        return Int(label[r].dropFirst())
    }
    private func season(_ label: String) -> Int? { label.hasPrefix("Season ") ? Int(label.dropFirst(7).prefix { $0.isNumber }) : nil }

    /// Starts the app, waits for the show's page and puts the focus on Play.
    private func open() -> Bool {
        app.terminate(); app.launch()
        let play = app.buttons.matching(NSPredicate(format: "label CONTAINS 'Play S1'")).firstMatch
        guard play.waitForExistence(timeout: 180) else { say("NOT OPEN: focus on \(focused())"); shot("not-open"); return false }
        pause(3)
        for _ in 0..<6 { if focused().contains("Play S1") { return true }; press(.up) }
        say("NOT ON PLAY: focus on \(focused())"); shot("not-on-play"); return false
    }
    private func toEpisode(_ column: Int) -> Bool {
        for _ in 0..<3 where episode(focused()) == nil { press(.down) }
        for _ in 0..<12 { guard let e = episode(focused()) else { return false }; if e == column { return true }; press(e < column ? .right : .left) }
        return false
    }
    /// Opens the season with the remote.
    private func show(_ n: Int) -> Bool {
        press(.down)
        for _ in 0..<6 {
            guard let s = season(focused()) else { return false }
            if s == n { press(.select); pause(1.5); return true }
            press(s < n ? .right : .left)
        }
        return false
    }
    private func toButton(_ index: Int) -> Bool {
        for _ in 0..<4 where episode(focused()) != nil || season(focused()) != nil { press(.up) }
        press(.left, 4); press(.right, index)
        return episode(focused()) == nil && season(focused()) == nil
    }

    func testRows() throws {
        app.launchArguments = ["-uiTestDispatcharr", "http://127.0.0.1:8099", "-whatsNew.permanentlyDisabled", "YES", "-dsyncUpgradeOfferDeclined", "YES",
                               "-hasCompletedOnboarding", "YES", "-defaultTab", "tvshows", "-uiTestShow", "stay"]
        let first = runName.hasSuffix("round1")
        for shown in [1, 3] {
            let cases: [(String, Int)] = shown == 1 ? (0..<3).map { ("Down", $0) } + (1...5).map { ("Up", $0) } : [("Down", 0)] + (1...3).map { ("Up", $0) }
            for (way, at) in cases {
                guard open() else { continue }
                if first, shown == 1, way == "Down", at == 0 { shot("page"); say("on the page: " + app.buttons.allElementsBoundByIndex.prefix(24).map(\.label).joined(separator: " | ")) }
                if shown != 1, !show(shown) { say("NOT SHOWN: season \(shown), focus on \(focused())"); shot("not-shown"); continue }
                guard way == "Up" ? toEpisode(at) : toButton(at) else { say("NOT THERE: \(way) \(at), focus on \(focused())"); shot("not-there"); continue }
                let from = focused(); press(way == "Up" ? .up : .down); let to = focused()
                say("PRESS season \(shown) shown; \(way) from [\(from)] goes to [\(to)]")
                if first, at < 4 { shot("season\(shown)-\(way)-\(at)") }
            }
        }
        say("DONE"); app.terminate()
    }
}
