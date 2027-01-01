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

    /// `names` in the `saved` order. A name the saved order does not have goes
    /// to the end or, with `besideSimilar`, behind the last one of its `family`.
    /// It is placed among the whole saved order, so it also finds similar
    /// groups that have no channels today. Unsaved `pinned` names go first.
    static func arrange(_ names: [String], saved: [String], besideSimilar: Bool, pinned: Set<String> = []) -> [String] {
        guard !saved.isEmpty else { return names }
        var known = Set<String>()
        var all = saved.filter { known.insert($0).inserted }
        var families = besideSimilar ? all.map(family) : []
        for name in names where !known.contains(name) && !pinned.contains(name) {
            let start = besideSimilar ? family(name) : nil
            let last = start == nil ? nil : families.lastIndex(of: start)
            all.insert(name, at: last.map { $0 + 1 } ?? all.count)
            if besideSimilar { families.insert(start, at: last.map { $0 + 1 } ?? families.count) }
        }
        let present = Set(names)
        return names.filter { pinned.contains($0) && !known.contains($0) } + all.filter { present.contains($0) }
    }

    /// What a group's name starts with, when names are built like "Hockey | AHL",
    /// "US: Sports" or "|US| Sports"; nil for a plain name. Case does not count.
    static func family(_ name: String) -> String? {
        let from = name.drop { $0 == "|" || $0 == " " }
        guard let end = from.firstIndex(where: { $0 == "|" || $0 == ":" }) else { return nil }
        let start = from[..<end].trimmingCharacters(in: .whitespaces).lowercased()
        return start.isEmpty ? nil : start
    }
}
