// FORK-ONLY. Plays the Mac's sound into the virtual device "BlackHole 2ch", records it there and writes the time of every beep.
// sound <file>. A beep counts after half a second of silence; its time is the device's own time stamp for that sample.
import CoreAudio
import Foundation

setvbuf(stdout, nil, _IONBF, 0)
func address(_ s: AudioObjectPropertySelector) -> AudioObjectPropertyAddress {
    AudioObjectPropertyAddress(mSelector: s, mScope: kAudioObjectPropertyScopeGlobal, mElement: kAudioObjectPropertyElementMain)
}
let system = AudioObjectID(kAudioObjectSystemObject)
var a = address(kAudioHardwarePropertyDevices), size: UInt32 = 0
AudioObjectGetPropertyDataSize(system, &a, 0, nil, &size)
var ids = [AudioObjectID](repeating: 0, count: Int(size) / MemoryLayout<AudioObjectID>.size)
AudioObjectGetPropertyData(system, &a, 0, nil, &size, &ids)
func name(_ id: AudioObjectID) -> String {
    var a = address(kAudioObjectPropertyName), s: Unmanaged<CFString>?, n = UInt32(MemoryLayout<Unmanaged<CFString>?>.size)
    AudioObjectGetPropertyData(id, &a, 0, nil, &n, &s); return (s?.takeRetainedValue() as String?) ?? "?"
}
print("devices:", ids.map(name))
guard var device = ids.first(where: { name($0).contains("BlackHole") }) else { print("NO VIRTUAL DEVICE"); exit(1) }
for s in [kAudioHardwarePropertyDefaultOutputDevice, kAudioHardwarePropertyDefaultInputDevice, kAudioHardwarePropertyDefaultSystemOutputDevice] {
    var a = address(s); print("default device:", AudioObjectSetPropertyData(system, &a, 0, nil, UInt32(MemoryLayout<AudioObjectID>.size), &device))
}
var rate = 0.0, n = UInt32(MemoryLayout<Double>.size); a = address(kAudioDevicePropertyNominalSampleRate)
AudioObjectGetPropertyData(device, &a, 0, nil, &n, &rate); print("rate:", rate)

FileManager.default.createFile(atPath: CommandLine.arguments[1], contents: nil)
let file = FileHandle(forWritingAtPath: CommandLine.arguments[1])!
func write(_ t: Double, _ s: String) { file.write(Data((String(format: "%.3f ", t) + s + "\n").utf8)) }
let queue = DispatchQueue(label: "sound")
var quiet = 1e9, loudest: Float = 0, told = Date().timeIntervalSince1970, buffers = 0
var proc: AudioDeviceIOProcID?
let made = AudioDeviceCreateIOProcIDWithBlock(&proc, device, queue) { now, input, inputTime, _, _ in
    let list = UnsafeMutableAudioBufferListPointer(UnsafeMutablePointer(mutating: input))
    guard let b = list.first, let data = b.mData?.assumingMemoryBound(to: Float.self), b.mNumberChannels > 0 else { return }
    buffers += 1
    let ch = Int(b.mNumberChannels), frames = Int(b.mDataByteSize) / 4 / ch
    let age = Double(AudioConvertHostTimeToNanos(AudioGetCurrentHostTime())) / 1e9 - Double(AudioConvertHostTimeToNanos(inputTime.pointee.mHostTime)) / 1e9
    let start = Date().timeIntervalSince1970 - age
    for i in 0..<frames {
        let v = abs(data[i * ch]); loudest = max(loudest, v)
        if v > 0.02 { if quiet > 0.5 { write(start + Double(i) / rate, "BEEP") }; quiet = 0 } else { let q = quiet; quiet += 1 / rate; if q < 0.1, quiet >= 0.1 { write(start + Double(i) / rate - 0.1, "BEEP ENDED") } }
    }
    if start - told > 60 { write(start, String(format: "LEVEL %.3f in %d buffers", loudest, buffers)); told = start; loudest = 0 }
}
guard made == noErr, let proc else { print("cannot record:", made); exit(1) }
print("recording:", AudioDeviceStart(device, proc)); write(Date().timeIntervalSince1970, "RECORDING")
dispatchMain()
