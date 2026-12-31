import Foundation

// The same cases as the Android BlackoutJudgeTest, BlackoutAutoWatchTest and BlackoutWalkerTest.
// Top-level variables in main.swift belong to the main actor, so whatever
// touches them has to as well.
var failures = 0
@MainActor func check(_ ok: Bool, _ name: String) {
    if !ok { failures += 1; print("FAIL: \(name)") }
}

func flat(_ v: UInt8) -> LumaFrame { LumaFrame(width: 4, height: 4, luma: Array(repeating: v, count: 16)) }
let still = [flat(80), flat(80), flat(80)]
let drifting = [flat(80), flat(82), flat(84)]
let otherStill = [flat(200), flat(200), flat(200)]
let moving = [flat(20), flat(90), flat(160)]

// Judge: only a still picture is ever a blackout.
check(BlackoutJudge.judge(moving, reference: flat(20)) == .live, "moving is live")
check(BlackoutJudge.judge(still, reference: flat(84)) == .blackout(.sameAsBlackout), "same slate")
check(BlackoutJudge.judge(drifting, reference: flat(84)) == .blackout(.sameAsBlackout), "same slate, drifting background")
check(BlackoutJudge.judge(drifting, reference: flat(200)) == .live, "another drifting picture is a slow live shot")
check(BlackoutJudge.judge([flat(2), flat(2)], reference: flat(200)) == .blackout(.blank), "blank")
check(BlackoutJudge.judge(still, reference: flat(200)) == .stillUnknown, "still card kept")
check(BlackoutJudge.judge([flat(80)], reference: flat(200)) == .unreadable, "one frame")
check(!BlackoutJudge.isStill([flat(40), flat(40), flat(120)]), "every pair has to be quiet")
check(!BlackoutJudge.isStill([flat(40), LumaFrame(width: 2, height: 8, luma: Array(repeating: 40, count: 16))]), "sizes differ")

// The automatic look: the looks, counted from 1 and 10 s apart, on which the feeds would be tried.
let zero = Date(timeIntervalSince1970: 0)
func walks(_ w: BlackoutAutoWatch, _ looks: [[LumaFrame]]) -> [Int] {
    var w = w
    return looks.enumerated().filter { w.observe($0.element, now: zero.addingTimeInterval(Double($0.offset) * 10)) }.map { $0.offset + 1 }
}
func times(_ n: Int, _ f: [LumaFrame]) -> [[LumaFrame]] { Array(repeating: f, count: n) }
func waiting(found: Bool) -> BlackoutAutoWatch { var w = BlackoutAutoWatch(); w.walkDone(found: found, now: zero); return w }
let fresh = BlackoutAutoWatch()
check(walks(fresh, times(30, moving)) == [], "a moving picture is never acted on")
check(walks(fresh, times(4, still)) == [3], "a still picture has to last")
check(walks(fresh, times(8, drifting)) == [7], "a drifting picture has to last longer")
check(walks(fresh, [still, drifting] + times(6, still)) == [7], "one drifting look is enough for that")
check(walks(fresh, [still, still] + times(3, otherStill)) == [5], "another picture starts the count again")
check(walks(fresh, [still, still, moving] + times(3, still)) == [6], "motion starts the count again")
check(walks(waiting(found: true), times(10, still)) == [9], "after switching it waits a minute")
check(walks(waiting(found: false), times(64, still)) == [63], "with nothing better it looks again after ten minutes")

// A picked feed that stops: what is asked for, by second.
func second(_ s: Int) -> Date { zero.addingTimeInterval(Double(s)) }
func stops(_ w: inout PinnedFeedWatch, _ from: Int, _ to: Int, playing: Bool = false, failed: Bool = false) -> [Int: PinnedFeedWatch.Action] {
    var out: [Int: PinnedFeedWatch.Action] = [:]
    for s in from...to {
        let a = w.observe(playing: playing, failed: failed, now: second(s))
        if a != .none { out[s] = a }
    }
    return out
}
@MainActor func pinnedTests() {
    var w = PinnedFeedWatch()
    check(stops(&w, 0, 600, playing: true).isEmpty, "a playing feed is left alone")
    w = PinnedFeedWatch()
    check(stops(&w, 0, 15).isEmpty && stops(&w, 16, 20, playing: true).isEmpty && stops(&w, 21, 36).isEmpty, "a short stall is left alone")
    w = PinnedFeedWatch()
    check(stops(&w, 0, 60) == [20: .tryOthers, 60: .backToChannel], "a long stall looks at the others and then gives up")
    w = PinnedFeedWatch()
    check(stops(&w, 0, 59, failed: true) == [0: .tryOthers], "a failed feed looks at once")
    w = PinnedFeedWatch()
    check(stops(&w, 0, 25) == [20: .tryOthers] && stops(&w, 26, 60, playing: true).isEmpty && stops(&w, 61, 90).isEmpty, "a shaky feed is not left every minute")
    w = PinnedFeedWatch()
    _ = stops(&w, 0, 20); w.restart()
    check(stops(&w, 70, 130) == [130: .backToChannel], "the minute starts again after a look")
    w = PinnedFeedWatch()
    _ = stops(&w, 0, 3)
    check(!w.standsStill(second(2)) && w.standsStill(second(3)), "a stopped picture is known as one")
    _ = stops(&w, 4, 4, playing: true)
    check(!w.standsStill(second(60)), "a playing picture is not")
}
pinnedTests()

// URL.
check(BlackoutFeedURL.forHash("http://h:9191/proxy/ts/stream/abc?output_format=mpegts", "f00")
      == "http://h:9191/proxy/ts/stream/f00?output_format=mpegts", "hash url")
check(BlackoutFeedURL.forHash("http://h/proxy/ts/stream/abc?output_format=hls", "f00")
      == "http://h/proxy/ts/stream/f00?output_format=mpegts", "hls back to ts")
check(BlackoutFeedURL.forHash("http://h/live/1.ts", "f00") == nil, "not a proxy url")

// Marks expire.
@MainActor func markTests() {
    var now = Date()
    var marks = BlackoutFeedTracker(clock: { now })
    marks.markBlackedOut("c", 1)
    check(marks.isBlackedOut("c", 1) && !marks.isBlackedOut("d", 1), "marked per channel")
    now = now.addingTimeInterval(BlackoutFeedTracker.defaultTTL + 1)
    check(!marks.isBlackedOut("c", 1), "mark expired")
}
markTests()

// Walk.
@MainActor final class Fake: BlackoutWalkPorts {
    var pictures: [Int: [LumaFrame]] = [:]
    var dead: Set<Int> = []
    var readable = true
    var played: [Int] = []
    func sample() async -> [LumaFrame]? { readable ? pictures[played.last ?? 0] ?? still : nil }
    func play(_ feed: BlackoutFeed) async -> Bool { played.append(feed.id); return !dead.contains(feed.id) }
    func progress(position: Int, total: Int, feed: BlackoutFeed) {}
}
let feeds = (1...3).map { BlackoutFeed(id: $0, name: "F\($0)", hash: "h\($0)") }

// Locals, not globals: an actor-isolated global can't be passed inout to an
// async call.
@MainActor func walkTests() async {
    var t = BlackoutFeedTracker(), fake = Fake()
    func start(_ pictures: [Int: [LumaFrame]], dead: Set<Int> = []) { t = BlackoutFeedTracker(); fake = Fake(); fake.pictures = pictures; fake.dead = dead }
    func walk(from current: Int?, reference: UInt8 = 80, motion: Bool = false) async -> BlackoutWalkResult {
        var marks = t; defer { t = marks }
        return await BlackoutWalker.walk(channelID: "c", feeds: feeds, currentFeedID: current, reference: flat(reference),
                                         requireMotion: motion, tracker: &marks, ports: fake)
    }

    start([2: moving, 3: moving])
    check(await walk(from: 1) == .found(feeds[1], skipped: [feeds[0]]) && fake.played == [2], "stops at the first good feed")
    start([3: moving])
    check(await walk(from: 1) == .found(feeds[2], skipped: [feeds[0], feeds[1]]), "skips a blacked out feed")
    start([1: moving])
    check(await walk(from: 2) == .found(feeds[0], skipped: [feeds[1], feeds[2]]) && fake.played == [3, 1], "wraps around")
    start([3: moving], dead: [2])
    check(await walk(from: 1) == .found(feeds[2], skipped: [feeds[0], feeds[1]]), "a feed that will not play is skipped")
    check(!t.isBlackedOut("c", 2), "not playing now is no blackout")

    start([1: moving])
    check(await walk(from: nil) == .found(feeds[0], skipped: [feeds[1], feeds[2]]) && fake.played == [2, 3, 1],
          "when only the server knows the feed, the first is tried last")

    start([2: otherStill, 3: moving])
    check(await walk(from: 1) == .found(feeds[1], skipped: [feeds[0]]), "a different still picture is kept")
    check(await walk(from: 2, reference: 200) == .found(feeds[2], skipped: [feeds[1]]), "a second press goes on from there")

    start([2: otherStill, 3: moving])
    check(await walk(from: 1, motion: true) == .found(feeds[2], skipped: [feeds[0]]), "by itself it only takes a moving picture")
    check(feeds.allSatisfy { !t.isBlackedOut("c", $0.id) }, "a still picture proves nothing")
    start([2: otherStill])
    check(await walk(from: 1, motion: true) == .noneMoving && t.isBlackedOut("c", 3) && !t.isBlackedOut("c", 1), "it says when nothing moves")

    start([:], dead: [2])
    check(await walk(from: 1) == .allBlackedOut(skipped: feeds, notPlaying: [feeds[1]]), "all blacked out")
    fake.played = []
    _ = await walk(from: 1)
    check(fake.played == [2, 3], "a second press looks again")

    start([2: moving]); fake.readable = false
    check(await walk(from: 1) == .notCheckable && !t.isBlackedOut("c", 2), "an unreadable picture stops without a mark")
}
await walkTests()

if failures == 0 { print("ALL TESTS PASSED") } else { print("\(failures) FAILED"); exit(1) }
