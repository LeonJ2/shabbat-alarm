import SwiftUI
import AVFoundation

// Stands in for "another app that plays music": a normal, not mixing, playback session.
final class Music: ObservableObject {
    @Published var text = "idle"
    let engine = AVAudioEngine(), player = AVAudioPlayerNode()
    init() {
        NotificationCenter.default.addObserver(forName: AVAudioSession.interruptionNotification, object: nil, queue: .main) { n in
            let t = n.userInfo?[AVAudioSessionInterruptionTypeKey] as? UInt ?? 9
            self.text = t == 1 ? "INTERRUPTED" : "interruption over"; NSLog("MUSIC %@", self.text)
        }
    }
    func play() {
        do {
            let s = AVAudioSession.sharedInstance(); try s.setCategory(.playback, mode: .default); try s.setActive(true)
            let f = AVAudioFormat(standardFormatWithSampleRate: 44100, channels: 1)!, b = AVAudioPCMBuffer(pcmFormat: f, frameCapacity: 44100)!
            b.frameLength = 44100; for i in 0..<44100 { b.floatChannelData![0][i] = 0.1 * sinf(2 * .pi * 440 * Float(i) / 44100) }
            engine.attach(player); engine.connect(player, to: engine.mainMixerNode, format: f); try engine.start()
            player.scheduleBuffer(b, at: nil, options: .loops); player.play(); text = "music plays"
        } catch { text = "music failed: \(error)" }
        NSLog("MUSIC %@", text)
    }
}

@main struct HostApp: App {
    @StateObject var music = Music()
    var body: some Scene { WindowGroup { VStack(spacing: 40) { Text("Other app"); Text(music.text).accessibilityIdentifier("state"); Button("Play music") { music.play() } } } }
}
