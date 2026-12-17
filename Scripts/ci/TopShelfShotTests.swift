// CI only: copied over AerioTVUITests.swift. Walks the home screen's top row
// with the remote and saves a screenshot at each position, so one of them shows
// the app's Top Shelf.
import XCTest

final class TopShelfShotTests: XCTestCase {
    private func pause(_ seconds: TimeInterval) {
        RunLoop.current.run(until: Date().addingTimeInterval(seconds))
    }

    private func press(_ button: XCUIRemote.Button) {
        XCUIRemote.shared.press(button)
        pause(1)
    }

    func testTopShelf() throws {
        let dir = try XCTUnwrap(ProcessInfo.processInfo.environment["SHOT_DIR"])
        let label = try XCTUnwrap(ProcessInfo.processInfo.environment["SHOT_LABEL"])
        press(.home)
        pause(3)
        for _ in 0..<6 { press(.left) }
        for position in 0..<4 {
            pause(12)
            try XCUIScreen.main.screenshot().pngRepresentation
                .write(to: URL(fileURLWithPath: "\(dir)/\(label)-shelf-\(position).png"))
            press(.right)
        }
    }
}
