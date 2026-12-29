import Foundation

var failures = 0
@MainActor func check(_ ok: Bool, _ what: String) {
    print((ok ? "ok    " : "FAILED: ") + what)
    if !ok { failures += 1 }
}

let t = Date(timeIntervalSince1970: 1_800_000_000)
let feed = "http://guide.test/guide.xml"
var log = GuideFeedLog(keepFor: 1800)

check(!log.wasReadLately(feed, at: t), "a feed never read is downloaded")
log.noteRead(feed, at: t)
check(log.wasReadLately(feed, at: t), "not downloaded again right after it was read")
check(log.wasReadLately(feed, at: t.addingTimeInterval(1799)), "not downloaded again for 30 minutes")
check(!log.wasReadLately(feed, at: t.addingTimeInterval(1800)), "downloaded again after 30 minutes")
check(!log.wasReadLately("http://guide.test/other.xml", at: t), "another feed has its own time")
check(!log.wasReadLately(feed, at: t.addingTimeInterval(-60)), "a clock set back does not block a download")

// Twenty channels the feed does not know, asked for one after another.
var downloads = 0
log.forgetAll()
for n in 0..<20 {
    let now = t.addingTimeInterval(Double(n))
    if !log.wasReadLately(feed, at: now) { downloads += 1; log.noteRead(feed, at: now) }
}
check(downloads == 1, "twenty unknown channels cost one download, not twenty (\(downloads))")

log.forgetAll()
check(!log.wasReadLately(feed, at: t), "a refresh by the person downloads again")

print(failures == 0 ? "ALL TESTS PASSED" : "\(failures) FAILED")
exit(failures == 0 ? 0 : 1)
