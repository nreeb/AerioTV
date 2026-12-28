// FORK-ONLY, runner copy only: takes the place of AerioTVUITests.swift. Issue 242 on Apple TV.
// Leaves the app with the Home button and comes back, each time after more than the Background Refresh interval (one minute here).
import XCTest

final class Resume: XCTestCase {
    private let app = XCUIApplication()
    private let env = ProcessInfo.processInfo.environment
    private var out: String { env["ROWS_OUT"] ?? NSTemporaryDirectory() }
    private var runName: String { env["ROWS_NAME"] ?? "?" }
    private func pause(_ s: TimeInterval) { RunLoop.current.run(until: Date().addingTimeInterval(s)) }
    private func say(_ s: String) {
        let line = Data("\(Date().timeIntervalSince1970) \(s)\n".utf8); let url = URL(fileURLWithPath: "\(out)/tvOS-\(runName).log")
        if let h = try? FileHandle(forWritingTo: url) { h.seekToEndOfFile(); h.write(line); try? h.close() } else { try? line.write(to: url) }
    }
    private func shot(_ what: String) { try? XCUIScreen.main.screenshot().pngRepresentation.write(to: URL(fileURLWithPath: "\(out)/tvOS-\(runName)-\(what).png")) }

    func testResume() throws {
        app.launchArguments = ["-uiTestM3U", "http://127.0.0.1:8099/list.m3u", "-whatsNew.permanentlyDisabled", "YES", "-dsyncUpgradeOfferDeclined", "YES",
                               "-hasCompletedOnboarding", "YES", "-defaultTab", "livetv", "-bgRefreshType", "interval", "-bgRefreshIntervalMins", "1",
                               "-uiTestMarks", "\(out)/tvOS-\(runName)-marks.txt"]
        say("OPEN"); app.terminate(); app.launch(); pause(45); shot("open")
        for n in 1...4 {
            XCUIRemote.shared.press(.home); pause(66)
            // The fourth time the list has changed on the server.
            if n == 4 { try "yes".write(toFile: "\(out)/changed", atomically: true, encoding: .utf8) }
            say("BACK \(n)"); app.activate(); pause(15)
        }
        shot("end"); say("DONE"); app.terminate()
    }
}
