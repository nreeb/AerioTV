import Foundation

var failures = 0
@MainActor func check(_ ok: Bool, _ name: String) {
    if !ok { failures += 1; print("FAIL: \(name)") }
}

let base = "http://127.0.0.1:\(CommandLine.arguments[1])"
let list = URL(string: base + "/list.m3u")!
@MainActor func ask(_ path: String) async throws -> String {
    let (data, _) = try await URLSession.shared.data(from: URL(string: base + path)!)
    return String(decoding: data, as: UTF8.self)
}

// An unchanged playlist is not sent again, and stays known.
let first = try await M3UParser.download(url: list)
check(first.channels?.first?.name == "Channel 1", "the first load has the list")
check(first.version != nil, "and its version")
let second = try await M3UParser.download(url: list, known: first.version)
check(second.channels == nil, "unchanged: no list")
check(second.version == first.version, "unchanged: same version")
let sentAfterTwo = try await ask("/sent")
check(sentAfterTwo == "1", "sent once, not \(sentAfterTwo) times")

// A changed one is.
_ = try await ask("/put/2")
let third = try await M3UParser.download(url: list, known: second.version)
check(third.channels?.first?.name == "Channel 2", "changed: the new list")
check(third.version != nil && third.version != first.version, "changed: a new version")

// That download was never shown: asking with the version on screen still gets it.
let again = try await M3UParser.download(url: list, known: first.version)
check(again.channels?.first?.name == "Channel 2", "a list that was not shown is sent again")

// A refresh the user asks for, and the other callers, always get the list.
let full = try await M3UParser.fetchAndParse(url: list)
check(full.count == 1, "a full load is never answered with unchanged")

// A server that names no version is always loaded in full.
_ = try await ask("/tags/off")
let plain = try await M3UParser.download(url: list, known: third.version)
check(plain.channels?.count == 1, "no version: the list")
check(plain.version == nil, "no version: nothing to ask with next time")

if failures == 0 { print("ALL TESTS PASSED") } else { print("\(failures) FAILED"); exit(1) }
