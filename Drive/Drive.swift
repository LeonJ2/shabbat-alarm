import XCTest

final class Drive: XCTestCase {
    let board = XCUIApplication(bundleIdentifier: "com.apple.springboard")
    let env = ProcessInfo.processInfo.environment
    override func setUp() { continueAfterFailure = true }

    @discardableResult func get(_ path: String) -> String {
        let s = DispatchSemaphore(value: 0); var r = ""
        URLSession.shared.dataTask(with: URL(string: "http://localhost:8080/" + (path.contains("%20") ? path : path.addingPercentEncoding(withAllowedCharacters: .urlQueryAllowed)!))!) { d, _, _ in r = d.flatMap { String(data: $0, encoding: .utf8) } ?? ""; s.signal() }.resume()
        _ = s.wait(timeout: .now() + 10); return r
    }
    func say(_ s: String) { get("log?m=phone&e=" + s) }
    func nap(_ s: Double) { Thread.sleep(forTimeInterval: s) }
    func lock() { XCUIDevice.shared.perform(Selector(("pressLockButton"))); say("LOCK pressed") }
    func post(_ n: String) { CFNotificationCenterPostNotification(CFNotificationCenterGetDarwinNotifyCenter(), CFNotificationName(n as CFString), nil, nil, true); say("POSTED " + n) }
    func home() { XCUIDevice.shared.press(.home) }

    func icon() -> XCUIElement? {
        for page in 0..<6 {
            let i = board.icons["Shabbat Alarm"].firstMatch
            if i.exists && i.isHittable { return i }
            if page < 5 { board.swipeLeft(); nap(0.7) }
        }
        return nil
    }
    func addThroughSafari() {                             // the real way: Share, Add to Home Screen, Add
        let safari = XCUIApplication(bundleIdentifier: "com.apple.mobilesafari"); safari.activate(); nap(4)
        for t in ["Continue", "Not Now", "Close"] where safari.buttons[t].firstMatch.exists { safari.buttons[t].firstMatch.tap(); nap(1) }
        let share = safari.buttons["ShareButton"].firstMatch
        if !share.waitForExistence(timeout: 10) { say("no share button: " + safari.buttons.allElementsBoundByIndex.prefix(30).map { $0.identifier + "/" + $0.label }.joined(separator: ", ")); return }
        share.tap(); nap(3)
        let add = safari.descendants(matching: .any).matching(NSPredicate(format: "label == 'Add to Home Screen'")).firstMatch
        for _ in 0..<5 { if add.exists && add.isHittable { break }; safari.swipeUp(); nap(1) }
        if !add.exists { say("no Add to Home Screen row"); return }
        add.tap(); nap(3)
        let ok = safari.buttons["Add"].firstMatch
        if ok.waitForExistence(timeout: 8) { ok.tap(); say("added through Safari") } else { say("no Add button") }
        nap(3)
    }
    func center() { XCUIApplication(bundleIdentifier: "com.apple.springboard").coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).tap() }

    func testAdd() {
        home(); nap(2); home(); nap(1)
        if icon() == nil { say("icon is missing, adding through Safari"); addThroughSafari(); home(); nap(2) } else { say("icon is there") }
        say(icon() == nil ? "STILL NO ICON" : "icon ok")
    }

    func testModes() {
        for mode in (env["MODES"] ?? "none").split(separator: ",").map(String.init) {
            let ring = Double(env["RING"] ?? "70")!
            get("set?mode=\(mode)&ring=\(Int(ring))"); say("===== \(mode)")
            home(); nap(1); home(); nap(1.5)
            guard let i = icon() else { say("no icon"); XCTFail("no icon"); return }
            i.tap(); var t0 = Date()
            for _ in 0..<40 { if get("seen?m=\(mode)&e=page%20opened") == "yes" { break }; nap(0.5) }   // a slow machine: wait for the page
            for n in 0..<8 { nap(1.5); center(); t0 = Date(); nap(1.5); if get("seen?m=\(mode)&e=ARM") == "yes" { say("TAPPED, try \(n + 1)"); break } }
            nap(4)
            home(); say("HOME"); nap(5)
            let other = XCUIApplication(bundleIdentifier: "test.phone.Host"); other.activate(); say("OTHER APP open"); nap(5)
            if mode.contains("music") { other.buttons["Play music"].tap(); nap(4); say("other app says: " + other.staticTexts["state"].label) }
            if !mode.contains("nolock") { lock() }
            var last = ring + (mode.hasPrefix("app") ? 42 : 22)
            if let c = mode.components(separatedBy: "call_").dropFirst().first {              // a phone call: from, to, in seconds after the alarm time
                let n = c.split(separator: "_").compactMap { Double($0) }
                for (t, what) in zip(n, ["test.call.begin", "test.call.end"]) { nap(max(0, ring + t - Date().timeIntervalSince(t0))); post(what) }
                last += max(0, n.last ?? 0) + 12
            }
            if mode.contains("twice") { last += 120 }
            nap(max(1, last - Date().timeIntervalSince(t0)))
            say("other app says: " + (other.staticTexts["state"].exists ? other.staticTexts["state"].label : "-"))
            home(); nap(1); home(); nap(2); board.swipeUp(); nap(1); home(); nap(1.5)
            if let j = icon() { j.tap(); say("OPENED AGAIN"); nap(6) }
            home(); nap(1)
            XCUIApplication(bundleIdentifier: "com.apple.webapp").terminate(); XCUIApplication(bundleIdentifier: "com.apple.WebKit.PushBundle").terminate(); nap(2)
        }
        say("ALL DONE")
    }
}
