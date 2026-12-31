import AVFoundation
try AVAudioSession.sharedInstance().setCategory(.playback); try AVAudioSession.sharedInstance().setActive(true)
let p = try AVAudioPlayer(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1]))
if CommandLine.arguments.count > 2 { print("played:", p.play(), Date().timeIntervalSince1970); Thread.sleep(forTimeInterval: 16.5); print("at", p.currentTime, p.isPlaying) }
else { for _ in 0..<3 { p.currentTime = 0; print("played:", p.play(), Date().timeIntervalSince1970); Thread.sleep(forTimeInterval: 1.5); print("at", p.currentTime, p.isPlaying) } }
