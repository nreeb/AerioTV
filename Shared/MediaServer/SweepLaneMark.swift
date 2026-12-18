import Foundation

/// What the catalog refresh remembers about one Dispatcharr group (a lane) between launches.
///
/// Measured on a TV (2026-12-18): two Dispatcharr groups answered no page within the request
/// timeout. A group whose page fails is set aside for that refresh and its stored titles are
/// kept, but only the in-memory list knew that: the lane was saved as plainly "done", so a refresh
/// interrupted after the failure resumed without it, finished, and deleted that group's titles.
/// The set-aside state now travels in the lane row (`done = 2`, no schema change), so a resumed
/// refresh skips the group and still keeps its titles. A new refresh starts every lane afresh.
enum SweepLaneMark: Equatable, Sendable {
    /// Still walking its pages.
    case walking
    /// Reached the end of its pages.
    case done
    /// A page failed (a timeout included): not walked again in this refresh, titles kept.
    case setAside

    /// The value stored in `vod_sweep_lane.done`.
    var code: Int {
        switch self {
        case .walking: return 0
        case .done: return 1
        case .setAside: return 2
        }
    }

    init(code: Int) {
        switch code {
        case 0: self = .walking
        case 2: self = .setAside
        default: self = .done
        }
    }

    /// A lane's mark from the sweep's in-memory sets; set aside wins over done.
    static func of(_ lane: String, done: Set<String>, setAside: Set<String>) -> SweepLaneMark {
        if setAside.contains(lane) { return .setAside }
        return done.contains(lane) ? .done : .walking
    }

    /// A resumed refresh does not walk this lane again.
    var skipsOnResume: Bool { self != .walking }

    /// The refresh's cleanup keeps this lane's stored titles.
    var keepsTitles: Bool { self == .setAside }
}
