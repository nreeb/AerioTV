import Foundation

var failures = 0
@MainActor func check(_ ok: Bool, _ what: String) {
    if ok { print("ok   \(what)") } else { failures += 1; print("FAIL \(what)") }
}

@MainActor func future(_ toServer: Bool) -> String { RecordHelp.ways(toServer: toServer).first { $0.title == "A future show" }?.text ?? "" }
check(future(true).contains("choose Record"), "a server that records can schedule")
check(future(false).contains("can't schedule ahead"), "anything else cannot")
check(RecordHelp.noRecordings(toServer: true, isTv: true)
      == "To record, hold Select on a channel or guide program and choose Record, or use the Record button in the player.",
      "Apple TV names the remote")
check(RecordHelp.noRecordings(toServer: false, isTv: false)
      == "To record what is on now, press and hold a channel or guide program and choose Record, or tap Record in the player.",
      "without a server only what is on now")

if failures > 0 { print("\(failures) failure(s)"); exit(1) }
print("ALL TESTS PASSED")
