import Foundation

// Manual order with groups that come and go, such as a day's sports leagues.
// The same cases as the Android GroupOrderTest.

@MainActor var failures = 0
@MainActor func check(_ got: [String], _ want: [String], _ name: String) {
    if got == want { print("ok    \(name)") } else { failures += 1; print("FAILED: \(name): \(got), expected \(want)") }
}
func keep(_ saved: [String], _ order: [String], limit: Int = 500) -> [String] {
    GroupOrderKeep.keepAbsentGroups(saved: saved, order: order, limit: limit)
}

check(keep(["All", "Hockey | NHL", "Hockey | AHL", "News", "Movies"], ["All", "Hockey | NHL", "Movies", "News"]),
      ["All", "Hockey | NHL", "Hockey | AHL", "Movies", "News"], "a group without channels keeps its place")
check(keep(["A", "x", "y", "C"], ["C", "A"]), ["C", "A", "x", "y"], "absent groups follow the group they were behind")
check(keep(["x", "A", "B"], ["B", "A"]), ["x", "B", "A"], "an absent group that was first stays first")
check(keep([], ["B", "A"]), ["B", "A"], "the first save is stored as it is")
check(keep(["A", "x", "B", "y", "z"], ["A", "B"], limit: 3), ["A", "x", "B"], "past the limit the last absent ones go")
check(keep(["A", "x", "B"], ["A", "B"], limit: 1), ["A", "B"], "a group on the list is never dropped")
check(keep(["A", "A", "x", "x"], ["A", "A"]), ["A", "x"], "a name is stored once")

print(failures == 0 ? "All group order tests passed" : "\(failures) FAILED")
exit(failures == 0 ? 0 : 1)
