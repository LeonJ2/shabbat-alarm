import AVFoundation
// Listens to what the Mac's speaker gets (BlackHole hands it back) and writes down when there is sound.
let engine = AVAudioEngine(), node = engine.inputNode, format = node.outputFormat(forBus: 0)
var peak: Float = 0, on = false, quiet = 0, n = 0
let lock = NSLock()
func say(_ s: String) {
    var c = URLComponents(string: "http://localhost:8080/log")!; c.queryItems = [URLQueryItem(name: "m", value: "SPEAKER"), URLQueryItem(name: "e", value: s)]
    URLSession.shared.dataTask(with: c.url!) { _, _, _ in }.resume()
}
node.installTap(onBus: 0, bufferSize: 2048, format: format) { b, _ in
    guard let d = b.floatChannelData else { return }
    var p: Float = 0
    for c in 0..<Int(b.format.channelCount) { for k in 0..<Int(b.frameLength) { p = max(p, abs(d[c][k])) } }
    lock.lock(); peak = max(peak, p); lock.unlock()
}
do { try engine.start(); say("listening \(format)") } catch { say("cannot listen: \(error)") }
Timer.scheduledTimer(withTimeInterval: 0.25, repeats: true) { _ in
    lock.lock(); let p = peak; peak = 0; lock.unlock(); n += 1
    if p > 0.002 { quiet = 0; if !on { on = true; say(String(format: "SOUND starts, level %.3f", p)) } else if n % 20 == 0 { say(String(format: "sound, level %.3f", p)) } }
    else { quiet += 1; if on && quiet >= 5 { on = false; say("SILENCE since about 1 s") } }
}
RunLoop.main.run()
