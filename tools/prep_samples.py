"""Prepares the recordings for make_sounds.py: trims each to its first sound and measures its real pitch.

  python3 -I tools/prep_samples.py <lib> <samples>

<lib> holds checkouts of these CC0 (public domain) libraries, under these names:
  vcsl    github.com/sgossner/VCSL                          piano, zither, psaltery, harp, vibraphone, marimba, drums
  guitar  github.com/freepats/spanish-classical-guitar      nylon strings
  hang    github.com/freepats/hang-D-minor                  handpan
  dbass   github.com/sfzinstruments/dsmolken.double-bass    upright bass
"""
import sys, os, re, subprocess, json
import numpy as np
from concurrent.futures import ThreadPoolExecutor
LIB, OUT = sys.argv[1], sys.argv[2]; SR = 44100
PC = dict(c=0, d=2, e=4, f=5, g=7, a=9, b=11)
def midi(name):
    m = re.match(r'([A-Ga-g])(#|b)?(-?\d)', name); p = PC[m[1].lower()] + {'#':1, 'b':-1, None:0}[m[2]]
    return 12 * (int(m[3]) + 1) + p
def decode(path, secs):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-t', str(secs + 1), '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True)
    return np.frombuffer(r.stdout, '<f4').reshape(-1, 2).T.astype(np.float32)
def f0(x, guess):
    """Autocorrelation within +-1.3 octaves of the guess, then refined on the strongest low partials."""
    i = int(.12 * SR); seg = x[:, i:i + int(.55 * SR)].mean(0); seg = seg - seg.mean()
    if len(seg) < 8000: seg = x.mean(0)[:20000]
    n = len(seg); w = seg * np.hanning(n); F = np.fft.rfft(w, 1 << 18); P = np.abs(F) ** 2
    ac = np.fft.irfft(P)[:SR // 20]; ac = ac / (ac[0] + 1e-12)
    best = None
    for o in (-1, 0, 1):
        f = guess * 2 ** o; lo, hi = int(SR / (f * 1.045)), int(SR / (f * .957)) + 2
        if lo < 10 or hi >= len(ac): continue
        k = lo + int(np.argmax(ac[lo:hi])); s = ac[k] + (.02 if o == 0 else 0)
        if best is None or s > best[0] + (.06 if o == -1 else 0): best = (s, SR / k, o)
    f = best[1]; df = SR / (1 << 18); est = []; wt = []
    for h in (1, 2, 3, 4):
        a, b = int(f * h * .975 / df), int(f * h * 1.025 / df) + 2
        if b >= len(P): break
        k = a + int(np.argmax(P[a:b])); y0, y1, y2 = np.log(P[k - 1:k + 2] + 1e-20); d = .5 * (y0 - y2) / (y0 - 2 * y1 + y2 + 1e-20)
        est.append((k + d) * df / h); wt.append(P[k] ** .5 / h)
    return float(np.average(est, weights=wt)), best[2], float(best[0])
def job(a):
    inst, key, path, note, secs = a
    x = decode(path, secs); m = np.abs(x).max(0); pk = m.max()
    i = int(np.argmax(m > pk * .02)); i = max(0, i - int(.004 * SR)); x = x[:, i:i + int(secs * SR)].copy()
    n = min(len(x[0]), int(.02 * SR)); x[:, -n:] *= np.linspace(1, 0, n); r = {'inst': inst, 'key': key, 'peak': float(pk), 'secs': round(x.shape[1] / SR, 2)}
    x[:, :44] *= np.linspace(0, 1, 44)[:min(44, x.shape[1])]
    if note is not None:
        g = 440 * 2 ** ((note - 69) / 12); f, o, s = f0(x, g); r.update(midi=round(69 + 12 * np.log2(f / 440), 3), named=note, oct=o, conf=round(s, 2))
    np.save(os.path.join(OUT, f'{inst}__{key}.npy'), x / pk); return r
jobs = []; V = LIB + '/vcsl/'
def scan(d, rx, inst, secs, noted=True):
    for f in sorted(os.listdir(d)):
        m = re.search(rx, f)
        if m: jobs.append((inst, (m[1] + ('_' + m[2] if m.lastindex > 1 else '')).replace('#', 's'), os.path.join(d, f), midi(m[1]) if noted else None, secs))
scan(V + 'Chordophones/Zithers/Grand Piano, Steinway B/Sus', r'Close_([A-G]#?\d)_vl(\d)', 'piano', 9)
scan(V + 'Chordophones/Zithers/Dan Tranh/Normal', r'^([A-Ga-g]#?\d)_(f|mf)_', 'tranh', 5)
scan(V + 'Chordophones/Zithers/Psaltery, Bowed and Plucked/Pluck', r'Psaltery_([A-G]#?\d)_', 'psalt', 4)
scan(V + 'Chordophones/Composite Chordophones/Folk Harp', r'Normal_([A-G]#?\d)_', 'harp', 6)
scan(V + 'Idiophones/Struck Idiophones/Vibraphone/Soft Mallets', r'soft_([A-G]#?\d)_', 'vibes', 7)
scan(V + 'Idiophones/Struck Idiophones/Marimba', r'Outrigger_([A-G]#?\d)_', 'marimba', 3)
scan(LIB + '/guitar/samples', r'^([A-G]#?\d)\.flac', 'guitar', 6)
scan(LIB + '/hang/samples', r'^([A-G]b?\d)_(\d+)\.flac', 'hang', 5)
scan(LIB + '/dbass/pizz', r'pizz_([a-g]b?\d)_(f|m)a\.wav', 'bass', 5)
scan(V + 'Membranophones/Struck Membranophones/Darbuka', r'Darbuka_(\d)_hit_vl(\d)_rr1', 'darb', 2, False)
scan(V + 'Membranophones/Struck Membranophones/Frame Drum', r'(HDrum[LS]_[A-Za-z]+)_v?(\d|rr1)', 'frame', 3, False)
scan(V + 'Idiophones/Struck Idiophones/Tambourine 1', r'Tamb1_(Hit|Shake)_(v\d|rr\d)', 'tamb', 2, False)
with ThreadPoolExecutor(4) as ex: res = list(ex.map(job, jobs))
json.dump(res, open(os.path.join(OUT, 'index.json'), 'w'))
by = {}
for r in res: by.setdefault(r['inst'], []).append(r)
for k, v in by.items():
    print('==', k, len(v))
    if 'midi' in v[0]:
        print('  ', ' '.join(f"{r['key']}:{r['midi']:.2f}({(r['midi'] - r['named'] - 12 * r['oct']) * 100:+.0f}c{'' if r['oct'] == 0 else ' oct%+d' % r['oct']},{r['conf']})" for r in v)[:1500])
    else: print('  ', ' '.join(r['key'] + f"/{r['secs']}s" for r in v))
