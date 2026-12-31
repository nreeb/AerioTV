import Foundation

// Manual order with groups that come and go, such as a day's sports leagues.
// The same cases as the Android GroupOrderTest.

var failures = 0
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

// Where a group goes that the saved order does not name. The same cases as the Android NewGroupPlaceTest.
let leagues = ["All", "Hockey | NHL", "Hockey | OHL", "News"]
let today = ["All", "Hockey | WHL", "Hockey | NHL", "Hockey | OHL", "News", "Kids"]
check(GroupOrderKeep.arrange(today, saved: leagues, besideSimilar: false),
      ["All", "Hockey | NHL", "Hockey | OHL", "News", "Hockey | WHL", "Kids"], "a new group goes to the bottom")
check(GroupOrderKeep.arrange(today, saved: leagues, besideSimilar: true),
      ["All", "Hockey | NHL", "Hockey | OHL", "Hockey | WHL", "News", "Kids"], "with the option, behind the last similar one")
check(GroupOrderKeep.arrange(["News", "Hockey | AHL", "Hockey | WHL"], saved: ["Hockey | NHL", "News"], besideSimilar: true),
      ["Hockey | AHL", "Hockey | WHL", "News"], "it finds similar groups without channels today")
check(GroupOrderKeep.arrange(["favorites", "All", "News", "Kids"], saved: ["News", "All"], besideSimilar: true, pinned: ["favorites", "All"]),
      ["favorites", "News", "All", "Kids"], "an unsaved pinned row goes first, a saved one keeps its place")
check(GroupOrderKeep.arrange(["B", "A"], saved: [], besideSimilar: true), ["B", "A"], "nothing saved, nothing moved")
check(["Hockey | AHL", "|US| Sports", "us: News", "Movies", "favorites"].map { GroupOrderKeep.family($0) ?? "none" },
      ["hockey", "us", "us", "none", "none"], "names are similar by their start")

print(failures == 0 ? "All group order tests passed" : "\(failures) FAILED")
exit(failures == 0 ? 0 : 1)
