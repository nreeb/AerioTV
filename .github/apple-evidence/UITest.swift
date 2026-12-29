// FORK-ONLY, runner copy only: takes the place of AerioTVUITests.swift. Issue 284 on Apple TV.
// Opens the guide and leaves it alone until the check says go (a file). Then it goes one tab away and back.
import XCTest

final class LogoRetry: XCTestCase {
    private let app = XCUIApplication()
    private let remote = XCUIRemote.shared
    private let env = ProcessInfo.processInfo.environment
    private var base: String { "\(env["ROWS_OUT"] ?? NSTemporaryDirectory())/tvOS-\(env["ROWS_NAME"] ?? "?")" }
    private func pause(_ s: TimeInterval) { RunLoop.current.run(until: Date().addingTimeInterval(s)) }
    private func say(_ s: String) {
        let line = Data((s + "\n").utf8); let url = URL(fileURLWithPath: base + ".log")
        if let h = try? FileHandle(forWritingTo: url) { h.seekToEndOfFile(); h.write(line); try? h.close() } else { try? line.write(to: url) }
    }
    private func shot(_ what: String) { try? XCUIScreen.main.screenshot().pngRepresentation.write(to: URL(fileURLWithPath: "\(base)-\(what).png")) }

    func testLogos() throws {
        app.launchArguments = ["-uiTestM3U", "http://127.0.0.1:8099/test.m3u", "-whatsNew.permanentlyDisabled", "YES", "-dsyncUpgradeOfferDeclined", "YES",
                               "-hasCompletedOnboarding", "YES", "-defaultTab", "livetv"]
        app.launch(); say("OPEN")
        for _ in 0..<600 { if FileManager.default.fileExists(atPath: base + "-go.txt") { break }; pause(1) }
        remote.press(.menu); pause(2); remote.press(.right); pause(6); shot("4-other-tab"); say("AWAY")
        remote.press(.left); pause(10); shot("5-back"); say("BACK")
        app.terminate(); say("DONE")
    }
}
