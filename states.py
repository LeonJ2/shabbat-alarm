# The simulator cannot really stop a process, but it writes down what it would do. Prints every change of that decision.
import re, sys
last, n = {}, 0
short = lambda x: 'PAGE ' if 'WebContent' in x else 'SOUND' if 'WebKit.GPU' in x else 'NET  ' if 'Networking' in x else 'APP  '
for l in open(sys.argv[1], errors='replace'):
    t = l[11:23]
    if 'webapp' in l.lower() or 'Web.app' in l:
        m = re.search(r'Calculated state for (.*?): (running|none|unknown|terminat)[^ ]*.*?\(role: (\w+)\)', l)
        if m:
            k = re.sub(r'\{vt.*', '', m.group(1)); st = re.search(r': ((?:running|none|unknown|terminat)\S*) \(role: (\w+)\)', l); v = st.groups()
            if last.get(k) != v: last[k] = v; print(t, short(k), *v)
            continue
        if 'Suspending task' in l or 'Resuming task' in l: print(t, short(l), l.split(']')[-1].strip()[:60]); continue
        if 'Acquiring assertion' in l or 'nvalidat' in l and 'assertion' in l:
            d = re.search(r'RBSAssertionDescriptor\| "([^"]+)"', l); g = re.search(r'targeting \[?(\S+)', l)
            if d and n < 260: n += 1; print(t, 'RULE ', 'got' if 'Acquiring' in l else 'end', d.group(1), '->', g.group(1)[:70] if g else '')
            continue
    if re.search(r'Media Playback|updatePlayingMedia|udibleMedia|AudioSession::|setting category|nterruption|AudioOutputUnitStart|Host\[.*MUSIC', l) and 'MobileSafari' not in l and 'triald' not in l:
        if n < 700: n += 1; print(t, 'WEBKIT', re.sub(r'^.*?\] ', '', l[24:]).strip()[:200])
