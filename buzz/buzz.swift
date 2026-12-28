// Plays the real page in Safari's engine on a Mac and records what leaves the speaker, to measure how each sound ends.
import AppKit
import AVFoundation
import WebKit
setvbuf(stdout, nil, _IOLBF, 0)
final class Ear {
    let engine = AVAudioEngine(), lock = NSLock(); var data: [Float] = [], marks: [(Double, Int)] = [], rate = 48000.0
    func start() throws {
        let n = engine.inputNode, f = n.outputFormat(forBus: 0); rate = f.sampleRate; print("listening", f)
        n.installTap(onBus: 0, bufferSize: 1024, format: f) { b, when in
            let wall = Date().timeIntervalSince1970 - (CACurrentMediaTime() - AVAudioTime.seconds(forHostTime: when.hostTime)), d = b.floatChannelData!, c = Int(b.format.channelCount)
            self.lock.lock(); self.marks.append((wall, self.data.count))
            for i in 0..<Int(b.frameLength) { var x: Float = 0; for k in 0..<c where abs(d[k][i]) > abs(x) { x = d[k][i] }; self.data.append(x) }
            self.lock.unlock()
        }
        try engine.start()
    }
    func index(_ t: Double) -> Int { let m = marks.last { $0.0 <= t } ?? marks[0]; return max(0, min(data.count, m.1 + Int((t - m.0) * rate))) }
    func levels(_ a: Double, _ b: Double) -> [Int] { lock.lock(); defer { lock.unlock() }; var out: [Int] = [], t = a; while t < b { let i = index(t), j = index(t + 0.01); var p: Float = 0; for k in i..<max(i, j) { p = max(p, abs(data[k])) }; out.append(p < 0.00001 ? -99 : Int((20 * log10(p)).rounded())); t += 0.01 }; return out }
    func save(_ a: Double, _ b: Double, _ name: String) {
        lock.lock(); let s = Array(data[index(a)..<max(index(a), index(b))]); lock.unlock(); var w = Data(); func u32(_ v: UInt32) { withUnsafeBytes(of: v.littleEndian) { w.append(contentsOf: $0) } }; func u16(_ v: UInt16) { withUnsafeBytes(of: v.littleEndian) { w.append(contentsOf: $0) } }
        w.append("RIFF".data(using: .ascii)!); u32(UInt32(36 + s.count * 2)); w.append("WAVEfmt ".data(using: .ascii)!); u32(16); u16(1); u16(1); u32(UInt32(rate)); u32(UInt32(rate) * 2); u16(2); u16(16); w.append("data".data(using: .ascii)!); u32(UInt32(s.count * 2))
        for x in s { u16(UInt16(bitPattern: Int16(max(-1, min(1, x)) * 32767))) }
        try? w.write(to: URL(fileURLWithPath: name))
    }
}
final class Page: NSObject, WKScriptMessageHandler, WKNavigationDelegate {
    var view: WKWebView!, win: NSWindow!, log: [(Double, String)] = [], loaded = false
    func userContentController(_ c: WKUserContentController, didReceive m: WKScriptMessage) { if let a = m.body as? [Any], a.count == 2, let t = a[0] as? Double, let s = a[1] as? String { log.append((t / 1000, s)) } }
    func webView(_ w: WKWebView, didFinish n: WKNavigation!) { loaded = true }
    func open(_ url: String, _ seed: String) {
        win?.orderOut(nil); view?.loadHTMLString("", baseURL: nil); log = []; loaded = false
        let c = WKWebViewConfiguration(); c.mediaTypesRequiringUserActionForPlayback = []; c.websiteDataStore = .nonPersistent(); c.userContentController.add(self, name: "log"); c.userContentController.addUserScript(WKUserScript(source: seed, injectionTime: .atDocumentStart, forMainFrameOnly: true))
        view = WKWebView(frame: NSRect(x: 0, y: 0, width: 390, height: 844), configuration: c); view.customUserAgent = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148"; view.navigationDelegate = self
        win = NSWindow(contentRect: NSRect(x: 50, y: 50, width: 390, height: 844), styleMask: [.titled], backing: .buffered, defer: false); win.isReleasedWhenClosed = false; win.contentView = view; win.makeKeyAndOrderFront(nil); view.load(URLRequest(url: URL(string: url)!))
    }
    func js(_ s: String) { view.evaluateJavaScript(s) { r, e in if let e = e { print("JS ERROR", s.prefix(60), e) } } }
}
let app = NSApplication.shared; app.setActivationPolicy(.regular); app.activate(ignoringOtherApps: true)
let ear = Ear(), page = Page()
let CLICK = "const q = s => { const e = document.querySelector(s); if (!e) throw Error('no ' + s); e.click(); };"
let HIDE = "Object.defineProperty(document, 'hidden', { configurable:true, get:() => true }); document.dispatchEvent(new Event('visibilitychange'));"
// name, steps (seconds after the page has loaded), how long to listen, which event marks the end
let CASES: [(String, [(Double, String)], Double)] = [
    ("ring ends by itself, app open", [(1, "q('#openTest')"), (1.5, "q('#whens button[data-w=\"0\"]')")], 20),
    ("ring ends by itself, phone locked", [(1, "q('#openTest')"), (1.5, "q('#whens button[data-w=\"0\"]')"), (3, HIDE)], 22),
    ("ring stopped by hand", [(1, "q('#openTest')"), (1.5, "q('#whens button[data-w=\"0\"]')"), (6.3, "q('#stop')")], 13),
    ("preview stopped by hand", [(1, "q('#alarms .open')"), (1.5, "q('#openSounds')"), (2, "q('#list button[data-s=\"grand\"]')"), (5.3, "q('#list button[data-s=\"grand\"]')")], 12),
    ("preview ends by itself", [(1, "q('#alarms .open')"), (1.5, "q('#openSounds')"), (2, "q('#list button[data-s=\"deep\"]')")], 19),
    ("one preview after another", [(1, "q('#alarms .open')"), (1.5, "q('#openSounds')"), (2, "q('#list button[data-s=\"grand\"]')"), (4, "q('#list button[data-s=\"duet\"]')"), (6, "q('#list button[data-s=\"classic\"]')"), (8, "q('#sounds .done')")], 14),
    ("waits on hold after the ring, phone locked", [(1, "q('#openTest')"), (1.5, "q('#whens button[data-w=\"0\"]')"), (3, HIDE + "__pretend(180)")], 24),
]
let builds = CommandLine.arguments[1].split(separator: ",").map(String.init), out = CommandLine.arguments[2], only = CommandLine.arguments.count > 3 ? CommandLine.arguments[3].split(separator: ",").map { Int($0)! } : []
func pause(_ s: Double) { RunLoop.main.run(until: Date().addingTimeInterval(s)) }
do { try ear.start() } catch { print("CANNOT LISTEN", error); exit(1) }
pause(1)
for b in builds { for (n, c) in CASES.enumerated() where only.isEmpty || only.contains(n) {
    page.open("http://localhost:8080/\(b)/", "localStorage.clear(); localStorage.setItem('shabbat-alarm-version', JSON.stringify({ v:\(b.dropFirst()), at:Date.now() })); localStorage.setItem('shabbat-alarm', JSON.stringify({ way:0, sure:true, alarms:[{ id:1, time:'08:00', days:[(new Date().getDay() + 4) % 7], on:true, sound:'sunrise', len:10 }] }));")
    var w = 0.0; while !page.loaded && w < 20 { pause(0.1); w += 0.1 }; let t0 = Date().timeIntervalSince1970
    for (at, s) in c.1 { pause(max(0, t0 + at - Date().timeIntervalSince1970)); page.js("{" + CLICK + s + "}") }
    pause(max(0, t0 + c.2 - Date().timeIntervalSince1970))
    print("CASE \(b) | \(c.0)"); for (t, s) in page.log { print(String(format: "  %.3f %@", t - t0, s)) }
    let l = ear.levels(t0, t0 + c.2); print("LEVELS", l.map(String.init).joined(separator: " "))
    ear.save(t0, t0 + c.2, "\(out)/\(b)-\(n).wav")
} }
exit(0)
