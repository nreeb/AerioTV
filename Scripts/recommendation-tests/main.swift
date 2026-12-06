import Foundation

// Unit tests for Shared/Recommendations.swift. Mirrors RecommendationsTest.kt.
var failures = 0
func check(_ cond: @autoclosure () -> Bool, _ name: String) {
    if cond() { print("PASS \(name)") } else { print("FAIL \(name)"); failures += 1 }
}
func t(_ key: String, _ tags: String..., year: Int? = nil, rating: Double? = nil) -> RecoTitle {
    RecoTitle(key: key, tags: Set(tags), year: year, rating: rating)
}
func sig(_ title: RecoTitle, _ w: Double = 1, age: Double = 0) -> RecoSignal {
    RecoSignal(title: title, weight: w, ageDays: age)
}
let watched = [sig(t("a", "action", "thriller")), sig(t("b", "action", "sci-fi")), sig(t("c", "action"))]

check(Recommendations.rank(signals: Array(watched.prefix(2)), candidates: [t("x", "action")], exclude: []).isEmpty,
      "hidden below minimum signals")

let cands = [t("a", "action"), t("x", "action", "thriller"), t("y", "romance"), t("z", "sci-fi")]
check(Recommendations.rank(signals: watched, candidates: cands, exclude: ["a"]).map(\.key) == ["x", "z"],
      "ranks overlap and excludes watched")

check(Recommendations.rank(signals: watched,
                           candidates: [t("wide", "action", "x1", "x2", "x3", "x4"), t("tight", "action")],
                           exclude: []).first?.key == "tight", "tight match beats many-tag title")

let aged = [sig(t("o1", "horror"), age: 400), sig(t("o2", "horror"), age: 400),
            sig(t("n1", "comedy"), age: 1), sig(t("n2", "comedy"), age: 1)]
check(Recommendations.rank(signals: aged, candidates: [t("h", "horror"), t("c", "comedy")], exclude: []).first?.key == "c",
      "recent watches outweigh old ones")

check(Recommendations.watchWeight(positionMs: 60_000, durationMs: 7_200_000, finished: false) == 0, "abandoned watch has no weight")
check(Recommendations.watchWeight(positionMs: 0, durationMs: 0, finished: true) == 1, "finished weighs 1")
check(Recommendations.watchWeight(positionMs: 4_000_000, durationMs: 7_200_000, finished: false) == 0.8, "half watched weighs 0.8")

let many = (1...30).map { t("c\($0)", "action") }
check(Recommendations.rank(signals: watched, candidates: many, exclude: [], limit: 20).count == 12, "one tag cannot fill the row")

check(Recommendations.tokens("Action, Sci-Fi / Thriller", "EN") == ["action", "sci-fi", "thriller", "en"], "tokens split and fold")

if failures > 0 { print("\(failures) FAILED"); exit(1) }
print("all passed")
