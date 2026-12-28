# The simulator cannot really stop a process, but it writes down what it would do. Prints every change of that decision for the
# web app and the processes behind it, and when the phone's sound output starts and stops.
import re, sys
last, n, m2 = {}, 0, 0
def short(x): return 'PAGE  ' if 'WebContent' in x else 'SOUND ' if 'WebKit.GPU' in x else 'NET   ' if 'Networking' in x else 'VIEW  ' if 'SafariViewService' in x else 'APP   ' if 'webapp' in x else 'OTHER ' if 'phone.Host' in x else ''
for l in open(sys.argv[1], errors='replace'):
    t = l[11:23]
    if 'Calculated state for' in l:
        m = re.search(r'Calculated state for (.*?): ((?:running|none|unknown|terminat)\S*) \(role: (\w+)\)', l)
        if m and short(m.group(1)):
            k = re.sub(r'\{vt.*', '', m.group(1)); v = m.groups()[1:]
            if last.get(k) != v: last[k] = v; print(t, short(k), *v)
        continue
    if re.search(r'Suspending task|Resuming task', l) and short(l): print(t, short(l), l.split(']')[-1].strip()[:60]); continue
    if re.search(r'updateAudibleMediaAssertions|Successfully took RBS|Failed to|beginInterruption|endInterruption|setCategory\(|setPreferredBufferSize|HOST MUSIC|MUSIC ', l) and 'MobileSafari' not in l and 'triald' not in l:
        if n < 260: n += 1; print(t, 'WEBKIT', re.sub(r'^.*?\] ', '', l[24:]).strip()[:190])
        continue
    if re.search(r'coreaudio|AURemoteIO|AudioToolbox', l) and re.search(r'(?i)\bstart|\bstop|IOContext|RunIO', l) and 'triald' not in l:
        if m2 < 200: m2 += 1; print(t, 'OUTPUT', l[24:].strip()[:210])
