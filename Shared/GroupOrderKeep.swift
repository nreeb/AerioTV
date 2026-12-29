import Foundation

/// The manual group order to store after the user moved a group.
/// A day's sports leagues come and go. Storing only the groups of that moment
/// made a league without games lose its place and come back at the bottom.
/// Foundation only: Scripts/group-order-tests compiles it.
enum GroupOrderKeep {
    /// `order` as the user just left it, plus the groups of the `saved` order
    /// that were not in that list: hidden ones, and ones without channels
    /// today. Each goes back behind the group it followed. Past `limit`, what
    /// sync has room for, the last of the absent ones are dropped.
    static func keepAbsentGroups(saved: [String], order: [String], limit: Int) -> [String] {
        var shown = Set<String>()
        var result = order.filter { shown.insert($0).inserted }
        var seen = Set<String>()
        var previous: String?
        for name in saved where seen.insert(name).inserted {
            if !shown.contains(name) {
                let at = previous.flatMap { result.firstIndex(of: $0) }.map { $0 + 1 } ?? 0
                result.insert(name, at: at)
            }
            previous = name
        }
        var i = result.count - 1
        while result.count > limit, i >= 0 {
            if !shown.contains(result[i]) { result.remove(at: i) }
            i -= 1
        }
        return result
    }
}
