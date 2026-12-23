import Foundation

// Drawing rules of the Live TV guide that are plain arithmetic, kept apart
// from the views so the logic tests can run them (Scripts/guide-look-tests).
// Foundation only: nothing here may import SwiftUI or UIKit.

/// Where the guide's now line sits inside one program cell.
///
/// The line used to be one rule laid over the whole grid, so it struck
/// through the first letters of every airing title (2026-12-22, same fault
/// as Android). It is now drawn three times at the same x: behind the rows
/// (the gaps between rows), in each row under its cells (the gaps between
/// cells, rows with no guide data), and in the cell it crosses, over that
/// cell's fill and under its text. This is the third.
enum GuideNowLine {
    /// Width of the rule in points, everywhere it is drawn.
    static let width: CGFloat = 2

    /// The line's x from the cell's leading edge, or nil when now is not
    /// inside the drawn cell. `cellStart` is the instant at the cell's
    /// leading edge (the program's start clamped to the guide window).
    static func x(now: Date, cellStart: Date, pointsPerSecond: CGFloat, cellWidth: CGFloat) -> CGFloat? {
        guard pointsPerSecond > 0, cellWidth > 0 else { return nil }
        let x = CGFloat(now.timeIntervalSince(cellStart)) * pointsPerSecond
        guard x >= 0, x < cellWidth else { return nil }
        return x
    }
}
