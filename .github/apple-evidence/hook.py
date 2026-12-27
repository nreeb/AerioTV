"""FORK-ONLY. Adds a made-up Dispatcharr playlist to the runner's checkout, never committed. Used after inject_hooks.py."""
import pathlib
p = pathlib.Path('App/AerioApp.swift'); s = p.read_text()
a = '        guard let m3u = argument("-uiTestM3U") else { return }\n'
assert s.count(a) == 1, 'the playlist hook is not there'
p.write_text(s.replace(a, '''        if let base = argument("-uiTestDispatcharr") {
            let context = ModelContext(container)
            let existing = (try? context.fetch(FetchDescriptor<ServerConnection>())) ?? []
            if existing.contains(where: { $0.baseURL == base }) { return }
            let server = ServerConnection(name: "Test Server", type: .dispatcharrAPI, baseURL: base, apiKey: "testkey", isActive: true)
            server.isVerified = true
            server.lastConnected = Date()
            server.vodEnabled = false
            server.epgRetentionDays = 3
            context.insert(server)
            try? context.save()
            return
        }
''' + a))
print('hook: made-up Dispatcharr')

# Types channel numbers in the guide, through the function every key press goes through, one digit at a time.
p = pathlib.Path('App/AerioApp.swift'); s = p.read_text()
a = '        if let base = argument("-uiTestDispatcharr") {\n'
assert s.count(a) == 1, 'the made-up Dispatcharr hook is not there'
s = s.replace(a, '        if let numbers = argument("-uiTestType") { UITestDigits.start(numbers) }\n' + a)
p.write_text(s + """
/// CI only, never committed. The OK press is the call the app makes for it: commit().
@MainActor enum UITestDigits {
    nonisolated static func say(_ s: String) { FileHandle.standardError.write(Data(("[DIGITS] " + s + "\\n").utf8)) }
    nonisolated static func start(_ numbers: String) {
        // The app's own log lines go the same way as these, at once and in order.
        dup2(2, 1); setvbuf(stdout, nil, _IONBF, 0)
        Task { @MainActor in
            let entry = ChannelNumberEntry.shared
            say("the app takes \\(ChannelNumberEntry.maxDigits) digits")
            while entry.activeScope != .guide { try? await Task.sleep(for: .milliseconds(500)) }
            say("guide ready")
            try? await Task.sleep(for: .seconds(30))
            for n in numbers.split(separator: ",").map(String.init) {
                var refused = 0
                for c in n {
                    if !entry.handle(character: c, source: "test") { refused += 1 }
                    try? await Task.sleep(for: .milliseconds(400))
                }
                say("typed \\(n), shown \\(entry.digits.isEmpty ? "nothing" : entry.digits), refused \\(refused)")
                try? await Task.sleep(for: .seconds(4))
                entry.commit()
                try? await Task.sleep(for: .milliseconds(300))
                say("pressed OK after \\(n), message \\(entry.message ?? "none")")
                try? await Task.sleep(for: .seconds(7))
            }
            say("done")
        }
    }
}
""")
print('hook: types channel numbers')
