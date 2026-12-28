"""Renders the alarm sounds: original pieces, and own arrangements of old songs whose melodies are free to use (traditional, or
the composer died more than 95 years ago), played on public-domain (CC0) recordings.

  python3 -I tools/make_sounds.py <samples> <out> [name ...]

<samples> is the folder written by tools/prep_samples.py. Every sound is a loop with no seam: notes that ring past the
end wrap round to the start, and all filtering is circular. The file holds PAD seconds more at both ends, so the small
delay an MP3 decoder adds does not matter. sounds.json gets the exact loop lengths, in samples at 44100 Hz.
"""
import sys, os, json, re, subprocess
import numpy as np
from scipy.ndimage import map_coordinates, spline_filter1d, minimum_filter1d, uniform_filter1d
from concurrent.futures import ProcessPoolExecutor

SR, PAD = 44100, .15
SRC = OUT = None
PC = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)
def n(s):                                            # 'F#4' -> 66; a trailing +15 / -15 is cents
    m = re.match(r'([A-G])([#b]?)(-?\d)([+-]\d+)?$', s)
    return 12 * (int(m[3]) + 1) + PC[m[1]] + {'#': 1, 'b': -1, '': 0}[m[2]] + (int(m[4]) / 100 if m[4] else 0)

# ---------- instruments ----------
_bank = {}
def bank(inst):
    if inst not in _bank:
        idx = [r for r in json.load(open(SRC + '/index.json')) if r['inst'] == inst]; b = []
        for r in idx:
            m = r.get('midi')
            if inst == 'piano': m = r['named'] + (0 if r['named'] < 84 else r['midi'] - r['named'])   # low strings only look flat
            b.append(dict(r, m=m, x=None))
        _bank[inst] = b
    return _bank[inst]
def data(r):
    if r['x'] is None:
        r['x'] = np.stack([spline_filter1d(c.astype(np.float64), order=3) for c in np.load(f"{SRC}/{r['inst']}__{r['key']}.npy")])
    return r['x']
def pick(inst, m, want=None):
    c = [r for r in bank(inst) if want is None or re.search(want, r['key'])]
    return min(c, key=lambda r: abs(r['m'] - m) - r.get('conf', 0) * .01)
def tone(inst, m, dur, want=None, rel=.12, decay=None, glide=0, vib=0, rate=5.2, cents=0, soft=0, r=None):
    """One note: resampled to the exact pitch, optionally sliding in, with vibrato, extra decay and a release."""
    r = r or pick(inst, m, want); x = data(r); L = int((dur + rel) * SR); t = np.arange(L) / SR
    c = np.full(L, (m - r['m']) * 100 + cents)
    if glide: c = c - glide * np.exp(-t / .035)
    if vib: c = c + vib * np.sin(2 * np.pi * rate * t) * np.clip((t - .16) / .25, 0, 1)
    pos = np.cumsum(2 ** (c / 1200)); pos -= pos[0]
    y = np.stack([map_coordinates(ch, [pos], order=3, prefilter=False, mode='constant') for ch in x])
    e = np.where(t < dur, 1, np.exp(-(t - dur) / (rel / 4)))
    if decay: e = e * np.exp(-t / decay)
    if soft: e = e * np.minimum(1, t / soft)
    e[-64:] *= np.linspace(1, 0, 64)
    return y * e
class Mix:
    def __init__(s, secs, seed=1):
        s.P = int(round(secs * SR)); s.b = np.zeros((2, s.P)); s.rng = np.random.default_rng(seed)
    def add(s, t, y, g=1., pan=0.):
        a = (pan + 1) * np.pi / 4; y = y * g * np.array([[np.cos(a)], [np.sin(a)]]) * 1.4142
        i = int(round(t * SR)) % s.P; k = y.shape[1]; o = 0
        while o < k:                                 # wrap round: this is what makes the loop seamless
            m = min(k - o, s.P - i); s.b[:, i:i + m] += y[:, o:o + m]; o += m; i = 0
    def eq(s, *pts):                                 # smooth curve through (Hz, dB)
        f = np.fft.rfftfreq(s.P, 1 / SR); lf = np.log2(np.maximum(f, 10)); F, D = zip(*pts)
        g = 10 ** (np.interp(lf, np.log2(F), D) / 20); s.b = np.fft.irfft(np.fft.rfft(s.b) * g, s.P); return s
    def room(s, secs, mix, dark=5000):
        k = int(secs * 1.2 * SR); t = np.arange(k) / SR; f = np.fft.rfftfreq(s.P, 1 / SR); out = s.b.copy()
        lp = 1 / (1 + (f / dark) ** 2) ** .5 * np.clip(f / 180, 0, 1); B = np.fft.rfft(s.b); rng = np.random.default_rng(5)
        for c in (0, 1):
            ir = rng.standard_normal(k) * np.exp(-6.9 * t / secs) * np.clip(t / .012, 0, 1)
            w = np.zeros(s.P); 
            for o in range(0, k, s.P): seg = ir[o:o + s.P]; w[:len(seg)] += seg
            W = np.fft.rfft(w); W /= np.sqrt((ir ** 2).sum()); out[c] += mix * np.fft.irfft((B[c] * .8 + B[1 - c] * .2) * W * lp, s.P)
        s.b = out; return s
    def warm(s, d):                                  # soft saturation: adds overtones, like a wooden body played hard
        r = np.sqrt((s.b ** 2).mean()) * 4; s.b = np.tanh(d * s.b / r) * r / d; return s
    def __iadd__(s, o): s.b = s.b + o.b; return s
    def gain(s, g): s.b = s.b * g; return s

def piano(M, t, m, dur, v=.7, pan=None):
    y = tone('piano', m, dur, want='_2' if v < .62 else '_3', rel=.35)
    M.add(t, y, v ** 1.4 * .9, (m - 60) / 60 if pan is None else pan)
def harp(M, t, m, dur=3, v=.7): M.add(t, tone('harp', m, dur, rel=.5), v * .8, (m - 64) / 40)
def vibes(M, t, m, dur=3, v=.7, pan=0): M.add(t, tone('vibes', m, dur, rel=.6), v * .8, pan)
def marimba(M, t, m, v=.7, pan=0): M.add(t, tone('marimba', m, 1.4, rel=.3), v, pan)
def bass(M, t, m, dur, v=.8): M.add(t, tone('bass', m, dur, want='_f' if v > .75 else '_m', rel=.12, decay=1.8), v, 0)
def oud(M, t, m, dur, v=.8, slide=None, least=.5):
    """Nylon strings in pairs, played with a pick on a fretless neck."""
    r = M.rng; d = min(max(dur * 1.5, least), 2.6); g = r.uniform(10, 26) if slide is None else slide; vb = 9 if dur > .45 else 0
    a = tone('guitar', m, d, decay=.95, glide=g, vib=vb, cents=-3.5, rel=.1); b = tone('guitar', m, d, decay=.8, glide=g, vib=vb, cents=4, rel=.1)
    M.add(t, a, v * .62, -.12); M.add(t + r.uniform(.005, .010), b, v * .5, .14)
    M.add(t + .001, tone('tranh', m, min(d, .8), want='_f|_mf', decay=.20, glide=g, cents=1, rel=.1), v * .30, 0)
    k = int(.03 * SR); q = np.arange(k) / SR
    pk = np.diff(r.standard_normal(k + 1)) * np.exp(-q / .0035); th = np.sin(2 * np.pi * 135 * q) * np.exp(-q / .02) * np.minimum(1, q / .002)
    M.add(t, np.stack([pk, pk]), v * .035); M.add(t, np.stack([th, th]), v * .16)
def kanun(M, t, m, dur=.6, v=.8, pan=None, least=.9):
    """Three strings per note, picked: a bright zither and a nylon harp together."""
    r = M.rng; d = min(max(dur * 2.2, least), 2.8); p = (m - 74) / 40 if pan is None else pan; o = 0
    for c in (-2.2, .4, 2.6):
        M.add(t + o, tone('tranh', m, d, want='_f|_mf', decay=.75, cents=c + r.uniform(-.6, .6), rel=.15), v * .30, p + c * .05); o += r.uniform(.0025, .0045)
    M.add(t, tone('harp', m, d, decay=.6, rel=.15), v * .42, p)
    k = int(.012 * SR); q = np.arange(k) / SR; pk = np.diff(r.standard_normal(k + 1)) * np.exp(-q / .0018); M.add(t, np.stack([pk, pk]), v * .05, p)
def hit(M, inst, t, want, v=.8, m=None, pan=0, dur=1.6):
    r = [r for r in bank(inst) if re.search(want, r['key'])][0]; x = np.load(f"{SRC}/{inst}__{r['key']}.npy")[:, :int(dur * SR)].astype(np.float64).copy()
    x[:, -400:] *= np.linspace(1, 0, 400); M.add(t, x, v, pan)
def tremolo(play, M, t, m, dur, v, step=.075, **k):
    c = max(1, int(round(dur / step)))
    for i in range(c): play(M, t + i * dur / c + M.rng.uniform(-.004, .004), m, dur / c, v * (.62 + .38 * (i % 2 == 0)) * (.8 + .2 * np.sin(np.pi * i / c)), **k)

# ---------- melodies as text: "G4:1" = note:beats, "-:1" = rest, "~" = tremolo ----------
def tune(play, M, text, beat, t0=0., v=.8, up=0, trem=.075, hum=.004, tr=None, **k):
    t = t0; tr = tr or {}
    for w in text.replace('|', ' ').split():
        a, d = w.split(':'); d = float(d) * beat
        if a != '-':
            for q in a.split('+'):
                f = q.startswith('~'); q = q.lstrip('~'); m = n(q) + up; m += tr.get(int(round(m)) % 12, 0); acc = 1.08 if abs((t - t0) / beat % 1) < .02 else .94
                if f: tremolo(play, M, t, m, d, v * acc, trem, **k)
                else: play(M, t + abs(M.rng.normal(0, hum)), m, d, v * acc, **k)
        t += d
    return t
def fill(a, b):                                      # three scale steps that lead from one beat note to the next
    d = b - a
    return {4: (1, 2, 3), -4: (-1, -2, -3), 3: (1, 3, 2), -3: (-1, -3, -2), 2: (-1, 0, 1), -2: (1, 0, -1), 1: (1, 2, 0), -1: (-1, 1, 0), 0: (1, 0, -1),
            5: (1, 2, 4), -5: (-1, -2, -4), 6: (2, 3, 5), -6: (-1, -2, -4), 7: (2, 4, 6), -7: (-2, -4, -6)}[d]

# ---------- the pieces ----------
def sunrise():
    B = 60 / 92; M = Mix(32 * B)
    left = ['D2 A2 D3 F#3 A3 F#3 D3 A2', 'C#2 A2 C#3 E3 A3 E3 C#3 A2', 'B1 F#2 B2 D3 F#3 D3 B2 F#2', 'F#2 C#3 F#3 A3 C#4 A3 F#3 C#3',
            'G1 D2 G2 B2 D3 G3 D3 B2', 'F#2 A2 D3 F#3 A3 F#3 D3 A2', 'E2 B2 E3 G3 B3 G3 E3 B2', 'A1 E2 A2 D3 E3 A3 G3 E3']
    for b, l in enumerate(left):
        for i, x in enumerate(l.split()): piano(M, (b * 4 + i / 2) * B, n(x), (4 - i / 2) * B + .3, .78 if i == 0 else .5)
        piano(M, b * 4 * B, n(l.split()[0]) - (12 if n(l.split()[0]) > 34 else 0), 4 * B, .72)
    tune(piano, M, 'F#5+D5:1.5 E5:.5 D5+A4:1 A4:1 | E5+C#5:1.5 D5:.5 C#5+A4:1 A4:1 | D5+B4:1.5 C#5:.5 B4+F#4:1 F#4:1 | C#5+A4:1 B4:1 A4+F#4:1 C#5:1 |'
         'B4+G4:1.5 C#5:.5 D5+B4:1 G5:1 | F#5+D5:1.5 E5:.5 D5+A4:1 A5:1 | G5+E5:1 F#5:1 E5+B4:1 B4:1 | D5+A4:1 C#5:.5 D5:.5 E5+C#5:1 A5:1', B, v=.9, up=0)
    return M.room(1.8, .20), dict(bass=.55)
def scales():
    B = 60 / 100; M = Mix(32 * B); C = [0, 2, 4, 5, 7, 9, 11]; deg = lambda d: 60 + 12 * (d // 7) + C[d % 7]
    beats = [0, 4, 7, 11, 12, 9, 7, 5, 3, 7, 10, 14, 15, 11, 8, 4, 7, 9, 11, 14, 12, 10, 7, 5, 8, 10, 12, 15, 13, 11, 8, 6, 0]
    for i in range(32):
        for j, d in enumerate((0,) + fill(beats[i], beats[i + 1])):
            piano(M, (i + j / 4) * B, deg(beats[i] + d), B * .5, .92 if j == 0 else .68)
    for b, (r, c) in enumerate([('C2', 'E3 G3 C4'), ('A1', 'E3 A3 C4'), ('F1', 'F3 A3 C4'), ('G1', 'F3 G3 B3'), ('E2', 'G3 C4 E4'), ('F1', 'F3 A3 C4'), ('D2', 'F3 A3 D4'), ('G1', 'F3 G3 B3')]):
        piano(M, b * 4 * B, n(r), 2 * B, .85); piano(M, b * 4 * B, n(r) + 12, 2 * B, .8); piano(M, (b * 4 + 2) * B, n(r) + 7 if r != 'E2' else n('G2'), 2 * B, .72)
        for q in (1, 2, 3):
            for x in c.split(): piano(M, (b * 4 + q) * B, n(x), B * .8, .52)
    return M.room(1.5, .16), dict(bass=.6)
def waltz():
    B = .375; M = Mix(48 * B)
    ch = ['A1 E3+A3+C4', 'E2 E3+A3+C4', 'G#1 E3+G#3+D4', 'A1 E3+A3+C4', 'D2 F3+A3+D4', 'E2 E3+A3+C4', 'E1 E3+G#3+D4', 'A1 E3+A3+C4', 'F1 F3+A3+C4', 'C2 E3+G3+C4', 'G1 F3+G3+B3', 'C2 E3+G3+C4', 'D2 F3+A3+D4', 'E2 E3+A3+C4', 'E1 E3+G#3+D4', 'A1 E3+A3+C4']
    for b, c in enumerate(ch):
        r, k = c.split(); piano(M, b * 3 * B, n(r), 2.6 * B, .85); piano(M, b * 3 * B, n(r) + 12, 2.6 * B, .7)
        for q in (1, 2):
            for x in k.split('+'): piano(M, (b * 3 + q) * B, n(x), B * .8, .5)
    tune(piano, M, 'E5:1 A5:1.5 B5:.5 | C6:1 B5:.5 A5:.5 E5:1 | D5:1 G#5:1.5 A5:.5 | B5:.5 C6:.5 A5:2 | F5:1 A5:1 D6:1 | C6:1.5 B5:.5 A5:1 | G#5:1 B5:1 E5:1 | A5:2 E5:.5 G5:.5 |'
         'A5+F5:1 C6:1.5 A5:.5 | G5+E5:1 E5:1 G5:1 | F5:1 D5:1 B5+G5:1 | C6+E5:2 B5:.5 A5:.5 | A5+F5:1 F5:1 D5:1 | C5:1 E5:1 A5:1 | G#5:.5 A5:.5 B5:.5 C6:.5 D6:.5 B5:.5 | A5+C5:3', B, v=.95)
    return M.room(1.9, .2), dict(bass=.55)
def grand():
    B = 60 / 88; M = Mix(32 * B)
    ch = [('C2', 'G3 C4 Eb4'), ('Ab1', 'Ab3 C4 Eb4'), ('Eb2', 'G3 Bb3 Eb4'), ('Bb1', 'F3 Bb3 D4'), ('F1', 'Ab3 C4 F4'), ('C2', 'G3 C4 Eb4'), ('Ab1', 'Ab3 C4 Eb4'), ('G1', 'G3 B3 D4')]
    for b, (r, c) in enumerate(ch):
        for t, d, v in ((0, 1.4, 1), (1.5, .5, .8), (2, 1.4, .95), (3.5, .5, .8)):
            piano(M, (b * 4 + t) * B, n(r), d * B, v); piano(M, (b * 4 + t) * B, n(r) - (12 if n(r) >= 36 else -12), d * B, v * .85)
        for q in range(8):
            for x in c.split(): piano(M, (b * 4 + q / 2) * B, n(x), B * .55, .62 if q % 2 == 0 else .48)
        bass(M, b * 4 * B, n(r), 1.4 * B, .55); bass(M, (b * 4 + 2) * B, n(r), 1.2 * B, .5)
    tune(piano, M, 'G5+G4:2 F5:1 Eb5:1 | Eb5+Eb4:2 C5:1 Eb5:1 | G5+G4:2 Bb5:1 G5:1 | F5+F4:2 D5:1 F5:1 | Ab5+Ab4:2 G5:1 F5:1 | G5+G4:2 Eb5:1 G5:1 | C6+C5:2 Bb5:1 Ab5:1 | G5+G4:1 D5:1 G5:.5 B5:.5 D6:1', B, v=1.0)
    return M.room(1.7, .18), dict(bass=.8)
OUDEQ = ((40, -8), (90, -1), (130, 2), (260, 2), (450, 2), (800, 5), (1500, 7), (2600, 9), (4200, 8), (7000, 2), (11000, -4), (16000, -12))
HIJ_G = {8: .12, 11: -.12}                            # hijaz: the step above the home note a little high, the third a little low
def oud_solo():
    B = 60 / 100; M = Mix(32 * B); L = Mix(32 * B)
    tune(oud, M, 'G3:1 ~D4:1 C4:.5 B3:.5 C4:1 | B3:.5 Ab3:.5 G3:1 Ab3:.5 B3:.5 C4:1 | D4:1 Eb4:.5 D4:.5 C4:.5 D4:.5 B3:1 | C4:.5 B3:.5 Ab3:.5 B3:.5 ~G3:2 |'
         'G4:1 F4:.5 Eb4:.5 D4:.25 Eb4:.25 D4:.25 C4:.25 ~D4:1 | Eb4:.5 D4:.5 C4:.5 B3:.5 C4:.25 D4:.25 C4:.25 B3:.25 C4:1 | B3:.5 C4:.5 D4:.5 C4:.5 B3:.5 Ab3:.5 B3:.5 Ab3:.5 | G3:1 D3:.5 G3:.5 ~G3:2', B, v=.95, tr=HIJ_G)
    for b in range(8):
        r = ['G2', 'G2', 'G2', 'G2', 'G2', 'C3', 'G2', 'G2'][b]; oud(M, b * 4 * B, n(r), 2.4 * B, .62, 0); oud(M, (b * 4 + 2) * B, n('D3' if r == 'G2' else 'G2'), 1.5 * B, .42, 0)
        bass(L, b * 4 * B, n(r) - 12, 2.2 * B, .7); bass(L, (b * 4 + 2) * B, n(r) - 5 - (12 if r == 'C3' else 0), 1.2 * B, .45); hit(L, 'frame', b * 4 * B, 'HDrumL_Hit_2', .22)
    M.warm(1.1).eq(*OUDEQ).room(1.0, .16, 4000)
    M += L; return M, dict(bass=.7)
MAQSUM = [(0, 'D'), (.5, 'T'), (1.5, 'T'), (2, 'D'), (3, 'T')]
def darbuka(M, bars, B, v=.6, fills=(3, 7)):
    for b in range(bars):
        for t, k in MAQSUM: hit(M, 'darb', (b * 4 + t) * B, '1_2' if k == 'D' else '3_2', v if k == 'D' else v * .62, pan=.1)
        for t in (1, 2.5, 3.5, 3.75): hit(M, 'darb', (b * 4 + t) * B, '4_1', v * .28, pan=-.2)
        if b in fills:
            for i, t in enumerate((3.25, 3.5, 3.75)): hit(M, 'darb', (b * 4 + t) * B, '3_1' if i % 2 else '4_2', v * .5, pan=.2)
def oud_dance():
    B = 60 / 116; M = Mix(32 * B); L = Mix(32 * B)
    tune(oud, M, 'G3:.5 Bb3:.5 D4:.5 G4:.5 F4:.5 Eb4:.5 D4:1 | C4:.5 D4:.5 Eb4:.5 D4:.5 C4:.5 Bb3:.5 A3:1 | Bb3:.5 C4:.5 D4:.5 C4:.5 Bb3:.5 A3:.5 G3:1 | A3:.25 Bb3:.25 A3:.25 G3:.25 F#3:.5 A3:.5 ~G3:2 |'
         'G4:.5 G4:.5 F4:.5 G4:.5 A4:.5 G4:.5 F4:1 | F4:.5 F4:.5 Eb4:.5 F4:.5 G4:.5 F4:.5 Eb4:1 | Eb4:.5 D4:.5 C4:.5 Eb4:.5 D4:.5 C4:.5 Bb3:.5 A3:.5 | Bb3:.25 A3:.25 Bb3:.25 C4:.25 A3:.5 F#3:.5 ~G3:2', B, v=.98)
    darbuka(L, 8, B, .55)
    for b, r in enumerate(['G1 D2', 'C2 D2', 'G1 D2', 'D2 G1', 'G1 F2', 'Bb1 Eb2', 'C2 G1', 'D2 G1']):
        a, c = r.split(); bass(L, b * 4 * B, n(a), 1.3 * B, .9); bass(L, (b * 4 + 1.5) * B, n(a), .4 * B, .55); bass(L, (b * 4 + 2) * B, n(c), 1.6 * B, .85)
    M.warm(1.1).eq(*OUDEQ).room(.8, .12, 4500)
    M += L; return M, dict(bass=.7)
def oud_bayat():
    B = 60 / 88; M = Mix(32 * B); L = Mix(32 * B); q = {11: -.5}      # home note A; its second step sits between Bb and B
    tune(oud, M, 'A3:.5 B3:.5 C4:.5 D4:.5 ~D4:1 C4:.5 B3:.5 | C4:.5 D4:.5 C4:.5 B3:.5 ~A3:2 | E4:.5 F4:.5 E4:.5 D4:.5 C4:.25 D4:.25 C4:.25 B3:.25 C4:1 | D4:.5 C4:.5 B3:.5 C4:.5 ~A3:2 |'
         'A4:1 G4:.5 F4:.5 E4:.25 F4:.25 E4:.25 D4:.25 ~E4:1 | F4:.5 E4:.5 D4:.5 C4:.5 D4:.25 E4:.25 D4:.25 C4:.25 D4:1 | C4:.5 D4:.5 E4:.5 D4:.5 C4:.5 B3:.5 C4:.5 B3:.5 | A3:1 E3:.5 A3:.5 ~A3:2', B, v=.95, tr=q)
    for b in range(8):
        r = 'A2 A2 A2 A2 A2 D3 A2 A2'.split()[b]; oud(M, b * 4 * B, n(r), 2.4 * B, .6, 0); oud(M, (b * 4 + 2) * B, n('E3' if r == 'A2' else 'A2'), 1.5 * B, .4, 0)
        bass(L, b * 4 * B, n(r) - 12, 2.2 * B, .75); bass(L, (b * 4 + 2.5) * B, n(r) - 12, 1.2 * B, .5)
        for t, w, v in ((0, 'HDrumL_Hit_3', .34), (1.5, 'HDrumS_HitMuted_2', .16), (2, 'HDrumL_Hit_2', .24), (3, 'HDrumS_HitMuted_3', .18)): hit(L, 'frame', (b * 4 + t) * B, w, v)
    M.warm(1.1).eq(*OUDEQ).room(1.1, .17, 4000)
    M += L; return M, dict(bass=.7)
KEQ = ((40, -30), (120, -14), (220, -2), (400, 1), (800, 1.5), (1600, 0), (3200, 2.5), (6000, 3), (10000, 0), (16000, -8))
def kanun_solo():
    B = 60 / 96; M = Mix(32 * B); L = Mix(32 * B); H = {3: .12, 6: -.12}
    s = ('D4:.25 Eb4:.25 F#4:.25 G4:.25 A4:.25 Bb4:.25 C5:.25 D5:.25 ~D5:2 | C5:.5 Bb4:.5 A4:.5 G4:.5 ~A4:2 | Bb4:.25 A4:.25 G4:.25 F#4:.25 G4:.25 A4:.25 Bb4:.25 C5:.25 A4:1 G4:.5 F#4:.5 | G4:.5 F#4:.5 Eb4:.5 F#4:.5 ~D4:2 |'
         'D5:.25 Eb5:.25 F#5:.25 G5:.25 A5:1 G5:.25 F#5:.25 Eb5:.25 D5:.25 ~F#5:1 | G5:.5 F#5:.5 Eb5:.5 D5:.5 Eb5:.25 D5:.25 C5:.25 Bb4:.25 A4:1 | Bb4:.5 C5:.5 D5:.5 C5:.5 Bb4:.25 A4:.25 G4:.25 F#4:.25 G4:.5 F#4:.5 | Eb4:.25 F#4:.25 Eb4:.25 D4:.25 Eb4:.5 F#4:.5 ~D4:2')
    tune(kanun, M, s, B, v=.95, tr=H); tune(kanun, M, s.replace('~', ''), B, t0=.012, v=.42, up=-12, tr=H)
    for b, r in enumerate(['D2', 'G1', 'G1', 'D2', 'D2', 'G1', 'G1', 'D2']):
        bass(L, b * 4 * B, n(r), 2 * B, .85); bass(L, (b * 4 + 2) * B, n(r) + 7 if r == 'G1' else n('A1'), 1.5 * B, .6); hit(L, 'frame', b * 4 * B, 'HDrumL_Hit_2', .24); hit(L, 'frame', (b * 4 + 2) * B, 'HDrumS_HitMuted_2', .15)
    M.eq(*KEQ).room(1.5, .2, 7000); M += L; return M, dict(bass=.65)
def kanun_runs():
    B = 60 / 108; M = Mix(32 * B); L = Mix(32 * B); S = [0, 2, 4, 5, 7, 9, 11]; deg = lambda d: 65 + 12 * (d // 7) + S[d % 7]
    beats = [0, 4, 7, 11, 11, 8, 6, 4, 5, 9, 12, 14, 12, 10, 7, 5, 7, 9, 11, 14, 13, 11, 8, 6, 7, 10, 12, 10, 11, 8, 6, 4, 0]
    for i in range(32):
        for j, d in enumerate((0,) + fill(beats[i], beats[i + 1])): kanun(M, (i + j / 4) * B, deg(beats[i] + d), B * .4, .95 if j == 0 else .62)
        kanun(M, i * B + .01, deg(beats[i]) - 12, B, .5)
    for b, r in enumerate(['F1', 'C2', 'D2', 'Bb1', 'F1', 'C2', 'Bb1', 'C2']):
        bass(L, b * 4 * B, n(r), 1.4 * B, .9); bass(L, (b * 4 + 1.5) * B, n(r), .4 * B, .5); bass(L, (b * 4 + 2) * B, n(r) + 7, 1.6 * B, .75)
        for t, w, v in ((0, 'HDrumL_Hit_3', .28), (1, 'HDrumS_HitMuted_2', .16), (2, 'HDrumL_Hit_2', .2), (3, 'HDrumS_HitMuted_3', .18)): hit(L, 'frame', (b * 4 + t) * B, w, v)
        for q in range(8): hit(L, 'tamb', (b * 4 + q / 2) * B, 'Hit_v1', .05 if q % 2 else .025, pan=.3, dur=.5)
    M.eq(*KEQ).room(1.3, .18, 7000); M += L; return M, dict(bass=.65)
def duet():
    B = 60 / 104; O, K, L = Mix(32 * B), Mix(32 * B, 2), Mix(32 * B); T = {8: .10, 11: -.10}
    end = 'G4:1 F#4:.5 Eb4:.5 D4:.5 Eb4:.5 F#4:.5 D4:.5 | Eb4:.5 D4:.5 C4:.5 B3:.5 C4:1 D4:1 | Eb4:.25 D4:.25 C4:.25 B3:.25 C4:.5 B3:.5 Ab3:.5 B3:.5 C4:.5 Ab3:.5 | B3:.5 Ab3:.5 G3:1 '
    tune(oud, O, 'G3:.5 B3:.5 C4:.5 D4:.5 Eb4:.25 D4:.25 C4:.25 D4:.25 B3:1 | C4:.5 B3:.5 Ab3:.5 B3:.5 ~G3:2 | -:8 |' + end + '~G3:2', B, v=.98, tr=T)
    tune(kanun, K, '-:8 | D5:.5 Eb5:.5 F#5:.5 G5:.5 F#5:.25 Eb5:.25 D5:.25 Eb5:.25 C5:1 | D5:.5 C5:.5 B4:.5 Ab4:.5 B4:1 ~G4:1', B, v=.95, tr=T)
    tune(kanun, K, end + '-:2', B, t0=16 * B, v=.8, up=12, tr=T)
    tune(kanun, K, 'G4:.25 Ab4:.25 B4:.25 C5:.25 D5:.25 Eb5:.25 F#5:.25 G5:.25', B, t0=30 * B, v=.85, tr=T)
    darbuka(L, 8, B, .5)
    for b, r in enumerate(['G1', 'G1', 'G1', 'G1', 'G1', 'C2', 'F1', 'G1']):
        bass(L, b * 4 * B, n(r), 1.4 * B, .95); bass(L, (b * 4 + 1.5) * B, n(r), .4 * B, .55); bass(L, (b * 4 + 2) * B, n(r) + 7, 1.6 * B, .8); hit(L, 'frame', b * 4 * B, 'HDrumL_Hit_3', .22)
    O.warm(1.1).eq(*OUDEQ).room(1.0, .14, 4500); K.eq(*KEQ).room(1.3, .18, 7000)
    O += K; O += L; return O, dict(bass=.7)
def deep():
    B = 60 / 108; M = Mix(32 * B); L = Mix(32 * B)
    riff = [('A1', 'C2 D2 E2'), ('A1', 'C2 D2 G2'), ('F1', 'A1 C2 F2'), ('G1', 'B1 D2 E2')] * 2
    for b, (r, w) in enumerate(riff):
        w = w.split(); r = n(r)
        for t, m, d, v in ((0, r, 1.2, 1), (1.5, r, .45, .8), (2, n(w[0]), .5, .85), (2.5, n(w[1]), .5, .85), (3, n(w[2]), .9, .95)):
            bass(L, (b * 4 + t) * B, m, d * B, v); piano(L, (b * 4 + t) * B, m, d * B, v * .8, 0)
        for t in (0, 2.5): hit(L, 'frame', (b * 4 + t) * B, 'HDrumL_Hit_3', .5)
        for t in (1, 3): hit(L, 'frame', (b * 4 + t) * B, 'HDrumS_Hit_3', .3)
        c = ['A4 C5 E5 A5', 'A4 C5 E5 G5', 'A4 C5 F5 A5', 'B4 D5 G5 B5'][b % 4].split()
        for q, k in enumerate((0, 2, 1, 3, 2, 1, 3, 2, 0, 2, 1, 3, 2, 3, 1, 2)): marimba(M, (b * 4 + q / 4) * B, n(c[k]), .62 if q % 4 == 0 else .4, .4 * np.sin(q))
    M.room(1.2, .16); M += L; return M, dict(bass=1.0)
def drums():
    B = 60 / 120; M = Mix(32 * B); L = Mix(32 * B); darbuka(M, 8, B, .95, (1, 3, 5, 7))
    for b in range(8):
        for t, w, v in ((0, 'HDrumL_Hit_3', .8), (2, 'HDrumL_Hit_3', .65), (3.5, 'HDrumL_Hit_2', .45)): hit(M, 'frame', (b * 4 + t) * B, w, v)
        for q in range(16): hit(M, 'tamb', (b * 4 + q / 4) * B, 'Hit_v1', .11 if q % 4 == 2 else .045, pan=.35, dur=.5)
        r = ['D2', 'D2', 'G1', 'A1'][b % 4]
        for t, d in ((0, 1.2), (1.5, .4), (2, .9), (3, .8)): bass(L, (b * 4 + t) * B, n(r) + (7 if t == 3 else 0), d * B, .85)
        if b % 4 == 3:
            for i in range(8): hit(M, 'darb', (b * 4 + 2 + i / 4) * B, '3_2' if i % 2 == 0 else '4_2', .35 + .06 * i, pan=-.3 + .08 * i)
    M.room(.9, .14); M += L; return M, dict(bass=.9)
def handpan():
    E = .25; M = Mix(96 * E); L = Mix(96 * E); r = M.rng
    bars = ['D4 A4 F4 C5 A4 F4 E4 A4', 'D4 A4 F4 D5 A4 F4 G4 A4', 'A3 G4 E4 C5 G4 E4 A4 G4', 'A3 G4 E4 C5 A4 G4 F4 E4', 'D4 F4 Bb4 D5 Bb4 F4 A4 F4', 'D4 F4 Bb4 C5 Bb4 F4 G4 F4'] * 2
    for b, l in enumerate(bars):
        for i, x in enumerate(l.split()):
            o = [q for q in bank('hang') if q['key'].startswith(x + '_') and q['oct'] == 0]; y = tone('hang', n(x) + .05, 2.6, r=o[int(r.integers(len(o)))], rel=.6)
            M.add((b * 8 + i) * E + abs(r.normal(0, .004)), y, .95 if i == 0 else .72 if i in (3, 6) else .5, .25 * np.sin(i * 1.3))
        a = 'D2 D2 A1 A1 Bb1 Bb1'.split()[b % 6]; bass(L, b * 8 * E, n(a), 4 * E, .85); bass(L, (b * 8 + 5) * E, n(a) + 12, 2 * E, .45); hit(L, 'frame', b * 8 * E, 'HDrumL_Hit_2', .3)
    M.room(1.8, .18); M += L; return M, dict(bass=.8)
def harp_song():
    B = 60 / 84; M = Mix(32 * B)
    ch = ['F2 C3 F3 A3 C4 F4 A4 C5', 'D2 A2 D3 F3 A3 D4 F4 A4', 'Bb2 F3 Bb3 D4 F4 Bb4 D5 F5', 'C3 G3 C4 E4 G4 C5 E5 G5', 'A2 E3 A3 C4 E4 A4 C5 E5', 'D3 A3 D4 F4 A4 D5 F5 A5', 'G2 D3 G3 Bb3 D4 G4 Bb4 D5', 'C3 G3 C4 E4 G4 Bb4 C5 E5']
    top = ['A5 G5 F5 C5', 'F5 E5 D5 A4', 'D5 F5 Bb5 A5', 'G5 E5 C5 E5', 'E5 G5 A5 G5', 'F5 A5 G5 F5', 'D5 F5 G5 Bb5', 'G5 F5 E5 C5']
    for b, c in enumerate(ch):
        w = c.split()
        for i, x in enumerate(w): harp(M, (b * 4 + i / 4) * B, n(x), 3.4, .6 + .04 * i)
        for i, x in enumerate(w[::-1][1:7]): harp(M, (b * 4 + 2 + i / 4 + .5) * B, n(x), 2.2, .42)
        for i, x in enumerate(top[b].split()): harp(M, (b * 4 + i) * B, n(x), 2.4, .95)
        bass(M, b * 4 * B, n(w[0]) - (12 if n(w[0]) > 40 else 0), 2.6 * B, .5)
    return M.room(2.0, .22, 6500), dict(bass=.6)
def bright():
    B = 60 / 126; M = Mix(32 * B); L = Mix(32 * B)
    tune(lambda M, t, m, d, v: marimba(M, t, m, v), M, ' | '.join(['G5:.5 B5:.5 D6:.5 B5:.5 G5:.5 A5:.5 B5:1', 'E5:.5 G5:.5 B5:.5 G5:.5 E5:.5 F#5:.5 G5:1', 'C5:.5 E5:.5 G5:.5 E5:.5 C6:.5 B5:.5 A5:1', 'D5:.5 F#5:.5 A5:.5 F#5:.5 D6:.5 C6:.5 A5:1'] * 2), B, v=1.0)
    for b, (r, c) in enumerate([('G1', 'B3 D4 G4'), ('E2', 'B3 E4 G4'), ('C2', 'C4 E4 G4'), ('D2', 'A3 D4 F#4')] * 2):
        for t in (0, 1.5, 3): bass(L, (b * 4 + t) * B, n(r), .9 * B, .9 if t == 0 else .65); marimba(M, (b * 4 + t) * B, n(r) + 12, .8)
        for t in (.5, 1.5, 2.5, 3.5):
            for x in c.split(): marimba(M, (b * 4 + t) * B, n(x), .38, -.3)
        for x in c.split(): vibes(M, b * 4 * B, n(x) + 12, 3.4 * B, .3, .3)
        for t in (1, 3): hit(L, 'frame', (b * 4 + t) * B, 'HDrumS_HitMuted_3', .2)
        hit(L, 'frame', b * 4 * B, 'HDrumL_Hit_2', .3)
    M.room(1.2, .16); M += L; return M, dict(bass=.8)
def chimes():
    B = 60 / 76; M = Mix(24 * B)
    s = 'E5:1 C5:1 D5:1 G4:3 | G4:1 D5:1 E5:1 C5:3 | A4:1 C5:1 E5:1 D5:3 | G5:1 E5:1 D5:1 C5:3'
    tune(lambda M, t, m, d, v: vibes(M, t, m, 4.5, v, .2), M, s, B, v=1.0); tune(lambda M, t, m, d, v: vibes(M, t, m, 4.5, v, -.2), M, s, B, v=.45, up=12)
    tune(lambda M, t, m, d, v: harp(M, t, m, 4, v), M, s, B, v=.5, up=-12)
    for b, r in enumerate(['C2', 'G1', 'C2', 'A1', 'F1', 'G1', 'C2', 'C2']): bass(M, b * 3 * B, n(r), 2.6 * B, .55)
    ch = dict(C2='G3 C4 E4 G4 E4 C4', G1='G3 B3 D4 G4 D4 B3', A1='A3 C4 E4 A4 E4 C4', F1='A3 C4 F4 A4 F4 C4')
    for b, r in enumerate(['C2', 'G1', 'C2', 'A1', 'F1', 'G1', 'C2', 'C2']):       # a soft harp moves under the long notes
        for i, x in enumerate(ch[r].split()): harp(M, (b * 3 + i / 2) * B, n(x), 2.2, .42 if b % 2 == 0 else .6)
    return M.room(2.6, .3, 6000), dict(bass=.6)
def classic():
    M = Mix(8.); t0 = np.arange(int(.09 * SR)) / SR; y = sum(a * np.sin(2 * np.pi * f * t0) for f, a in ((1025, .5), (2050, 1), (4100, .28), (512.5, .35)))
    y = y * np.minimum(1, t0 / .003) * np.minimum(1, (.09 - t0) / .006)
    for s in range(8):
        for k in range(4): M.add(s + k * .13, np.stack([y, y]))
    return M.room(.3, .06), dict(bass=0, level=0)
# ---------- famous old songs: oud below, kanun above, the same melody, each in its own way ----------
def beat(M, text, step, bars, v=.6, every=None):      # one sign per step: D deep, T sharp, t and k light, . nothing;  every: other bars, by number
    for b in range(bars):
        x = ((every or {}).get(b) or text).replace(' ', '')
        for i, c in enumerate(x):
            if c != '.': w, g, p = dict(D=('1_2', 1, .1), T=('3_2', .62, .1), t=('4_2', .40, .2), k=('4_1', .28, -.2))[c]; hit(M, 'darb', (b * len(x) + i) * step, w, v * g, pan=p)
def drum(M, text, step, bars, v=.3):                  # frame drum: D deep, d softer, m muted
    x = text.replace(' ', '')
    for b in range(bars):
        for i, c in enumerate(x):
            if c != '.': w, g = dict(D=('HDrumL_Hit_3', 1), d=('HDrumL_Hit_2', .8), m=('HDrumS_HitMuted_3', .6))[c]; hit(M, 'frame', (b * len(x) + i) * step, w, v * g)
def jingle(M, text, step, bars, v=.05):
    x = text.replace(' ', '')
    for b in range(bars):
        for i, c in enumerate(x):
            if c != '.': hit(M, 'tamb', (b * len(x) + i) * step, 'Hit_v1', v * (1 if c == 'x' else .5), pan=.3, dur=.5)
def low(L, text, beat_, v=.8): tune(bass, L, text, beat_, v=v, hum=0)
def takht(O, K, L, wet=1.1, bass_=.65):               # the two instruments, each with its own colour, over the drums and the bass
    O.warm(1.1).eq(*OUDEQ).room(wet, .14, 4500); K.eq(*KEQ).room(wet + .3, .18, 7000)
    o = kweight(O.b); K.gain(10 ** ((o - 2 - kweight(K.b)) / 20)); O += K        # the kanun 2 dB below the oud, drums and bass 8 dB below both
    L.gain(10 ** ((kweight(O.b) - 8 - kweight(L.b)) / 20)); O += L; return O, dict(bass=bass_)
def voice(play, M, text, B, size, level, octave='-', up=0, under=0, **k):
    """A melody bar by bar (`size` beats each): level 1 to 9 per bar, octave "^" = one higher; `under`: how loud the octave below goes along."""
    for i, bar in enumerate(text.split('|')):
        v, u, t = int(level[i % len(level)]) / 9, up + 12 * (octave[i % len(octave)] == '^'), i * size * B
        tune(play, M, bar, B, t0=t, v=v, up=u, **k)
        if under: tune(play, M, bar.replace('~', ''), B, t0=t + .012, v=v * under, up=u - 12, **k)

def lamma():                                          # Lamma Bada Yatathanna: Andalusian, 10/8 (samai thaqil), nahawand on G
    B = 60 / 66; O, K, L = Mix(25 * B), Mix(25 * B, 2), Mix(25 * B, 3)
    a, b = 'A4:.25 Bb4:.25 C5:.25 Bb4:.25 Bb4:.25 A4:.25 A4:.25 G4:.25 G4:.25 F#4:.25', 'Bb4:.75 A4:.25 A4:.25 G4:.25 G4:.25 F#4:.25'
    voice(kanun, K, f'~G4:1 {a} ~G4:1 D4:.5 | G4:.5 F#4:.25 G4:.25 {a} ~G4:1 A4:.25 Bb4:.25 | ~C5:1 D5:.25 C5:.25 {b} ~G4:1 A4:.5 |'
            f'~F#4:1 G4:.5 Eb4:.75 D4:.25 Eb4:.25 D4:.25 Eb4:.25 F#4:.25 ~D4:1 Eb5:.25 D5:.25 | C5:.5 Bb4:.25 C5:.25 D5:.5 {b} ~G4:1 D4:.5', B, 5, '78768', '-^-^^', under=.42)
    a, b = 'A3:.25 Bb3:.25 C4:.25 Bb3:.25 Bb3:.25 A3:.25 A3:.25 G3:.25 G3:.25 F#3:.25', 'Bb3:.5 Bb3:.25 A3:.25 A3:.25 G3:.25 G3:.25 F#3:.25'
    voice(oud, O, f'G3:.5 D3:.25 G3:.25 {a} G3:.5 G2:.25 G3:.25 D3:.5 | G3:.5 G3:.25 G3:.25 {a} G3:.5 D3:.25 G3:.25 A3:.25 Bb3:.25 | C4:.5 C4:.25 C4:.25 D4:.5 {b} G3:.5 D3:.25 G3:.25 A3:.5 |'
                 f'F#3:.5 F#3:.25 F#3:.25 G3:.5 Eb3:.5 Eb3:.25 D3:.25 Eb3:.25 D3:.25 Eb3:.25 F#3:.25 D3:.5 A2:.25 D3:.25 Eb4:.25 D4:.25 | C4:.5 C4:.25 C4:.25 D4:.5 {b} G3:.5 G2:.25 G3:.25 D3:.5', B, 5, '96979')
    g = 'G1:1 D2:.5 G1:1 D2:.5 D2:.5 G1:1 D2:.5'
    low(L, f'{g} | {g} | C2:1 G1:.5 C2:1 D2:.5 D2:.5 G1:1 D2:.5 | D2:1 A1:.5 D2:1 A1:.5 A1:.5 D2:1 D2:.5 | C2:1 G1:.5 C2:1 D2:.5 D2:.5 G1:1 D2:.5', B, .82)
    beat(L, 'D..k ..T. k.D. D.T. k.k.', B / 4, 5, .62, {4: 'D..k ..T. k.D. D.T. tktk'}); drum(L, 'D... .... ..D. d... ....', B / 4, 5, .26); jingle(L, 'x.o.o.x.o.o.x.o.x.o.', B / 4, 5, .05)
    return takht(O, K, L, 1.2)
def helwa():                                          # El Helwa Di: Sayed Darwish (1892-1923), hijaz on A, maqsum
    B = 60 / 118; O, K, L = Mix(48 * B), Mix(48 * B, 2), Mix(48 * B, 3); T = {10: .12, 1: -.12}
    m = ['A4:.5 D5:.5 C#5:.5 D5:.5 E5:1 F5:.5 E5:.5', 'D5:1 E5:.5 D5:.5 C#5:1 D5:.5 C#5:.5', 'Bb4:.5 A4:.5 C#5:.5 Bb4:.5 A4:2', 'A4:.5 D5:.5 C#5:.5 D5:.5 E5:1 E5:1', 'E5:.5 E5:.5 A5:1 E5:1 E5:1', 'F5:.5 E5:.5 D5:.5 E5:.5 F5:2',
         'F5:.5 F5:1 E5:.5 F5:1 F5:.5 E5:.5', 'F5:1 G5:.5 F5:.5 E5:1 E5:.5 D5:.5', 'E5:1 F5:.5 E5:.5 D5:1 D5:.5 C#5:.5', 'D5:1 E5:.5 D5:.5 C#5:1 Bb4:1', 'C#5:.5 C#5:.5 D5:1 Bb4:1.5 Bb4:.5', 'Bb4:.5 A4:.5 C#5:.5 Bb4:.5 A4:2']
    k = list(m); k[2] = 'Bb4:.5 A4:.5 C#5:.5 Bb4:.5 A4:.25 Bb4:.25 C#5:.25 D5:.25 E5:.25 D5:.25 C#5:.25 Bb4:.25'; k[4] = 'E5:.5 E5:.5 ~A5:1 ~E5:1 ~E5:1'; k[5] = 'F5:.5 E5:.5 D5:.5 E5:.5 F5:.25 E5:.25 D5:.25 C#5:.25 D5:.25 E5:.25 F5:.25 G5:.25'
    k[11] = 'Bb4:.5 A4:.5 C#5:.5 Bb4:.5 A5:.5 G5:.25 F5:.25 E5:.25 D5:.25 C#5:.25 Bb4:.25'
    voice(kanun, K, ' | '.join(k), B, 4, '667888777888', '-', under=.42, tr=T); m[2] = m[2].replace('A4:2', '~A4:2'); m[5] = m[5].replace('F5:2', '~F5:2'); m[11] = m[11].replace('A4:2', '~A4:2')
    voice(oud, O, ' | '.join(m), B, 4, '999667999888', up=-12, tr=T)
    r = 'A1 E2|D2 A1|G1 A1|A1 A1|A1 E2|D2 A1|D2 D2|D2 A1|A1 D2|D2 G1|G1 G1|G1 A1'.split('|')
    low(L, ' '.join('{0}:1.5 {0}:.5 {1}:2'.format(*x.split()) for x in r), B, .88)
    beat(L, 'DTkTD.Tk', B / 2, 12, .6, {5: 'DTkTDtTt', 11: 'DTkTTtTt'}); drum(L, 'D...d...', B / 2, 12, .24); jingle(L, 'xoxoxoxo', B / 2, 12, .05)
    return takht(O, K, L, .9, .7)
def shalabiya():                                      # El Bint el Shalabiya: traditional, nahawand on C
    B = 60 / 86; O, K, L = Mix(24 * B), Mix(24 * B, 2), Mix(24 * B, 3)
    m = ['-:.5 G4:.5 G4:.5 G4:.5', 'Ab4:.25 G4:.25 F4:.25 Ab4:.25 G4:1', '-:.5 G4:.5 Ab4:.5 C5:.5', 'B4:.25 Ab4:.25 Ab4:.25 G4:.25 F4:1', '-:.5 Ab4:.25 G4:.25 Ab4:.5 G4:.25 F4:.25', 'G4:.5 F4:.25 Eb4:.25 G4:.25 F4:.25 Eb4:.25 D4:.25', 'C4:.5 D4:.25 Eb4:.25 F4:.25 Eb4:.25 Eb4:.25 D4:.25', 'D4:.25 C4:.25 C4:.25 B3:.25 C4:.25 D4:.25 Eb4:.25 F4:.25',
         'G4:.5 Ab4:.25 G4:.25 Ab4:.5 G4:.25 F4:.25', 'G4:.5 F4:.25 Eb4:.25 G4:.25 F4:.25 Eb4:.25 D4:.25', 'C4:.5 D4:.25 Eb4:.25 F4:.25 Eb4:.25 Eb4:.25 D4:.25', 'D4:.25 C4:.25 C4:.25 B3:.25 C4:1']
    o = list(m); o[0] = 'C4:.25 G3:.25 G4:.5 G4:.5 G4:.5'; o[1] = 'Ab4:.25 G4:.25 F4:.25 Ab4:.25 ~G4:1'; o[2] = 'C4:.25 G3:.25 G4:.5 Ab4:.5 C5:.5'; o[3] = 'B4:.25 Ab4:.25 Ab4:.25 G4:.25 ~F4:1'; o[4] = 'F4:.25 C4:.25 Ab4:.25 G4:.25 Ab4:.5 G4:.25 F4:.25'; o[11] = 'D4:.25 C4:.25 C4:.25 B3:.25 C4:.5 G3:.25 C4:.25'
    k = list(m); k[1] = 'Ab4:.25 G4:.25 F4:.25 Ab4:.25 G4:.25 C5:.25 B4:.25 C5:.25'; k[3] = 'B4:.25 Ab4:.25 Ab4:.25 G4:.25 F4:.25 G4:.25 Ab4:.25 Bb4:.25'; k[0] = 'C5:.5 G4:.5 G4:.5 G4:.5'; k[2] = 'D5:.25 C5:.25 G4:.5 Ab4:.5 C5:.5'; k[4] = 'C5:.5 Ab4:.25 G4:.25 Ab4:.5 G4:.25 F4:.25'; k[11] = 'D4:.25 C4:.25 C4:.25 B3:.25 C4:.25 D4:.25 Eb4:.25 F4:.25'
    voice(kanun, K, ' | '.join(k), B, 2, '676766778888', up=12, under=.42); voice(oud, O, ' | '.join(o), B, 2, '999999998888')
    low(L, 'C2:.75 C2:.25 G1:1 | C2:.75 C2:.25 G1:1 | C2:.75 C2:.25 G1:1 | F1:.75 F1:.25 C2:1 | F1:.75 F1:.25 F1:1 | G1:.75 G1:.25 G1:1 | C2:.75 C2:.25 F1:1 | G1:1 C2:1 | F1:.75 F1:.25 F1:1 | G1:.75 G1:.25 G1:1 | C2:.75 C2:.25 F1:1 | G1:1 C2:1', B, .88)
    beat(L, 'D.Tk ..T. D..k T.k.', B / 4, 6, .6, {5: 'D.Tk ..T. D.tk TtTt'}); drum(L, 'D... .... d... ....', B / 4, 6, .26); jingle(L, 'xoxoxoxo', B / 2, 6, .05)
    return takht(O, K, L, 1.0, .7)
def banat():                                          # Ya Banat Iskandaria, in Istanbul "Uskudar'a Gider Iken": traditional, nahawand on D
    B = 60 / 88; O, K, L = Mix(32 * B), Mix(32 * B, 2), Mix(32 * B, 3)
    a = 'D4:.75 A4:.25 A4:.5 A4:.5 | Bb4:.25 A4:.25 Bb4:.25 D5:.25 A4:.75 A4:.25 | G4:.75 G4:.25 F4:.5 G4:.5 | A4:.25 Bb4:.25 A4:.25 G4:.25 F4:.25 E4:.25 D4:.5'
    b = 'D4:.75 E4:.25 F4:.5 G4:.5 | A4:.25 Bb4:.25 A4:.25 G4:.25 F4:.25 E4:.25 D4:.5 | E4:.25 F4:.25 F4:.25 E4:.25 G4:.25 F4:.25 E4:.25 '
    c, e = b + 'D4:.25 | E4:.25 F4:.25 E4:.25 D4:.25 C#4:.25 B3:.25 A3:.5', b + 'C#4:.25 | '
    voice(kanun, K, f'{a} | {a} | {c} | {e} D4:.25 A4:.25 D5:.25 C#5:.25 D5:.25 A4:.25 F4:.25 E4:.25'.replace('A4:.75 A4:.25', '~A4:.75 A4:.25'), B, 2, '6666888877778888', '----^^^^----^^^^', under=.42)
    voice(oud, O, f'{a} | {a} | {c} | {e} D4:.5 A3:.25 D4:.25 ~D4:1'.replace('D4:.75', 'D4:.25 D3:.25 D4:.25'), B, 2, '9999666699998888', up=-12)
    d, g, x = 'D2:.75 D2:.25 A1:1', 'G1:.75 G1:.25 G1:1', 'A1:.75 A1:.25 D2:1'
    low(L, ' '.join([d, d, g, x] * 2 + [d, x, g, 'A1:.75 A1:.25 A1:1', d, x, 'G1:.75 G1:.25 A1:1', d]), B, .85)
    beat(L, 'D..T..Tk', B / 4, 16, .6, {7: 'D..T.tTt', 15: 'D.tTtkTt'}); drum(L, 'D...d...', B / 4, 16, .24); jingle(L, 'xoxo', B / 2, 16, .05)
    return takht(O, K, L, 1.0, .7)
def zein():                                           # Ah Ya Zein: traditional, hijaz on C
    B = 60 / 120; O, K, L = Mix(44 * B), Mix(44 * B, 2), Mix(44 * B, 3); T = {1: .12, 4: -.12}
    m = ['G4:3 E4:.5 F4:.5', 'G4:3 E4:.5 F4:.5', 'G4:.5 Ab4:.5 G4:.5 F4:.5 G4:.5 Ab4:.5 G4:.5 F4:.5', 'E4:3 Ab4:.5 G4:.5', 'F4:3 E4:.5 F4:.5', 'G4:.5 Ab4:.5 G4:.5 F4:.5 E4:.5 Db4:.5 C4:1', 'G4:.5 F4:.5 F4:.5 E4:.5 E4:.5 Db4:.5 Db4:.5 C4:.5', 'C4:3 E4:.5 F4:.5']
    m += m[5:7] + ['C4:3 E4:.5 F4:.5']; k, o = list(m), list(m)
    k[0] = '~G4:1.5 Ab4:.25 G4:.25 F4:.25 E4:.25 F4:.5 E4:.5 F4:.5'; k[1] = '~G4:1.5 Ab4:.25 Bb4:.25 Ab4:.25 G4:.25 F4:.5 E4:.5 F4:.5'; k[3] = '~E4:1.5 F4:.25 E4:.25 Db4:.25 C4:.25 Db4:.5 Ab4:.5 G4:.5'; k[4] = '~F4:1.5 G4:.25 F4:.25 E4:.25 Db4:.25 E4:.5 E4:.5 F4:.5'
    k[7] = '~C4:1.5 Db4:.25 E4:.25 F4:.25 G4:.25 Ab4:.5 E4:.5 F4:.5'; k[10] = 'C4:.5 C5:.25 Bb4:.25 Ab4:.25 G4:.25 F4:.25 E4:.25 Db4:.25 C4:.25 Db4:.5 E4:.5 F4:.5'
    for i, r in ((0, 'G4:.5 C4:.5 G4:.5 C4:.5 ~G4:1'), (1, 'G4:.5 C4:.5 G4:.5 C4:.5 ~G4:1'), (3, 'E4:.5 C4:.5 E4:.5 C4:.5 ~E4:1'), (4, 'F4:.5 C4:.5 F4:.5 C4:.5 ~F4:1'), (7, 'C4:.5 G3:.5 C4:.5 G3:.5 ~C4:1'), (10, 'C4:.5 G3:.5 C4:.5 G3:.5 ~C4:1')): o[i] = r + ' ' + ' '.join(o[i].split()[1:])
    voice(kanun, K, ' | '.join(k), B, 4, '77778888777', up=12, under=.42, tr=T); voice(oud, O, ' | '.join(o), B, 4, '99998888999', tr=T)
    r = 'C2 C2|C2 G1|C2 C2|C2 C2|F1 F1|C2 C2|G1 F1|C2 C2|C2 C2|G1 F1|C2 G1'.split('|')
    low(L, ' '.join('{0}:1 {0}:1 {1}:2'.format(*x.split()) for x in r), B, .88)
    beat(L, 'DDkTD.Tk', B / 2, 11, .6, {3: 'DDkTDtTt', 7: 'DDkTDtTt', 10: 'DDkTTtTt'}); drum(L, 'D...d...', B / 2, 11, .26); jingle(L, 'xoxoxoxo', B / 2, 11, .05)
    return takht(O, K, L, .9, .7)
def shahnaz():                                        # Longa Shahnaz: Santuri Edhem Efendi (1855-1926), here on D
    B = 60 / 132; O, K, L = Mix(48 * B), Mix(48 * B, 2), Mix(48 * B, 3); T = {3: .1, 6: -.1, 10: .1, 1: -.1}
    q = lambda t: ' '.join(x + ':.25' for x in t.split())
    run1, run2 = q('A5 G5 F5 A5 G5 F5 E5 G5 F5 E5 D5 F5 E5 D5 C#5 E5'), q('D5 C#5 Bb4 D5 C#5 Bb4 A4 G#4 A4 Bb4 A4 G#4 F4 E4') + ' D4:.5'
    arp = q('A4 C#5 E5 C#5 ' * 3)
    m = ['A4:1 C#5:1 E5:1 A5:1', 'A4:1 C#5:1 E5:1 G5:1', run1, run2, arp + ' A5:1', arp + ' G5:1', run1, 'D5:.75 F5:.25 A5:.5 F5:.5 D5:.5 A4:.5 D5:1',
         'A5:1 A5:1 A5:.5 A5:.5 C6:.25 Bb5:.25 A5:.5', q('G#5 A5 G#5 A5 G#5 A5 G#5 F5') + ' G#5:.5 A5:.5 ' + q('Bb5 D6 C6 Bb5'), q('A5 C6 Bb5 A5 G#5 Bb5 A5 G#5 F5 E5') + ' D5:.5 ' + q('F5 E5 D5 C#5'), 'D5:.75 F5:.25 A5:.5 F5:.5 D5:.5 ' + q('E5 F5 E5 D5 C#5 Bb4')]
    k = list(m); k[0] = 'A4:.5 A4:.25 A4:.25 C#5:.5 C#5:.25 C#5:.25 E5:.5 E5:.25 E5:.25 ~A5:1'; k[1] = 'A4:.5 A4:.25 A4:.25 C#5:.5 C#5:.25 C#5:.25 E5:.5 E5:.25 E5:.25 ~G5:1'; k[4] = arp + ' ~A5:1'; k[5] = arp + ' ~G5:1'; k[8] = '~A5:1 ~A5:1 A5:.5 A5:.5 C6:.25 Bb5:.25 A5:.5'
    voice(kanun, K, ' | '.join(k), B, 4, '887788786677', '----^^------', up=-7, under=.42, tr=T, hum=.002, least=.6); voice(oud, O, ' | '.join(m), B, 4, '998888889988', up=-19, tr=T, hum=.002, least=.28)
    r = 'D2 D2|D2 C2|G1 C2|G1 D2|D2 D2|D2 C2|G1 C2|G1 D2|D2 D2|D2 D2|D2 G1|G1 A1'.split('|')
    low(L, ' '.join('{0}:.75 {0}:.75 {0}:.5 {1}:.75 {1}:.75 {1}:.5'.format(*x.split()) for x in r), B, .85)
    beat(L, 'D..T..Tk', B / 4, 24, .55, {7: 'D..T.tTt', 15: 'D..T.tTt', 23: 'D.tTtkTt'}); drum(L, 'D...', B / 2, 24, .24); jingle(L, 'xoxo', B / 2, 24, .05)
    return takht(O, K, L, .8, .7)
def sham():                                           # Ya Mal El Sham: traditional, rast on C; the steps E and B sit between flat and natural
    B = 60 / 104; O, K, L = Mix(32 * B), Mix(32 * B, 2), Mix(32 * B, 3); T = {4: -.5, 11: -.5}
    m = ['-:.5 C5:.5 C5:.5 B4:.5 C5:.75 B4:.25 A4:1', 'B4:1 C5:.5 C5:.5 B4:.75 A4:.25 G4:1', 'C5:.5 B4:.5 A4:.5 G4:.5 G4:.5 F4:.5 E4:.5 D4:.25 E4:.25', 'F4:.5 G4:.5 G4:.5 F4:.5 E4:.75 D4:.25 C4:.25 G4:.25 A4:.25 B4:.25']
    v = ['C5:.5 C5:.5 C5:.5 B4:.5 C5:.25 D5:.25 C5:.25 B4:.25 A4:.25 B4:.25 A4:.5', 'B4:.25 C5:.25 A4:.25 B4:.25 C5:.25 D5:.25 C5:.25 D5:.25 B4:.25 C5:.25 A4:.25 B4:.25 G4:.5 A4:.25 B4:.25',
         'C5:.5 B4:.5 A4:.5 G4:.5 G4:.25 A4:.25 G4:.25 F4:.25 E4:.5 D4:.25 E4:.25', 'F4:.5 G4:.25 A4:.25 G4:.25 A4:.25 F4:.25 G4:.25 E4:.25 F4:.25 D4:.25 E4:.25 C4:.25 G4:.25 A4:.25 B4:.25']
    k = ' | '.join(m + v).replace('A4:1', '~A4:1').replace('G4:1', '~G4:1'); o = ' | '.join(['C5:.25 G4:.25' + m[0][4:]] + m[1:] + m).replace('| -:.5', '| C5:.25 G4:.25')
    voice(kanun, K, k, B, 4, '66778888', '----^^^^', under=.42, tr=T); voice(oud, O, o, B, 4, '99997777', up=-12, tr=T)
    low(L, ' '.join('{0}:1.5 {0}:.5 {1}:2'.format(*x.split()) for x in ('C2 F1|G1 G1|C2 G1|F1 C2|' * 2).strip('|').split('|')), B, .88)
    beat(L, 'DTkTD.Tk', B / 2, 8, .6, {3: 'DTkTDtTt', 7: 'DTkTTtTt'}); drum(L, 'D...d...', B / 2, 8, .24); jingle(L, 'xoxoxoxo', B / 2, 8, .05)
    return takht(O, K, L, .9, .7)
def hava():                                           # Hava Nagila: a Hasidic tune of the 19th century, hijaz on E
    B = 60 / 132; O, K, L = Mix(48 * B), Mix(48 * B, 2), Mix(48 * B, 3); T = {5: .1, 8: -.1}
    a = 'E4:1 E4:1.5 G#4:.5 F4:.5 E4:.5 | G#4:1 G#4:1.5 B4:.5 A4:.5 G#4:.5 | A4:1 A4:1.5 C5:.5 B4:.5 A4:.5 | G#4:1 F4:.25 E4:.25 F4:.5 '
    b = 'G#4:.5 G#4:1 F4:.5 E4:.5 E4:.5 E4:1 | F4:.5 F4:1 E4:.5 D4:.5 D4:.5 D4:1 | D4:1 F4:1.5 E4:.5 D4:.5 D4:.5 | G#4:1 F4:.25 E4:.25 F4:.5 '
    x = f'{a} G#4:2 | {a} E4:2 | {b} E4:2'
    k = x.replace('E4:2', 'E4:.5 E4:.25 F4:.25 G#4:.25 A4:.25 B4:.25 C5:.25', 1).replace('E4:1.5', '~E4:1.5').replace('G#4:1.5', '~G#4:1.5').replace('A4:1.5', '~A4:1.5').replace('G#4:2', '~G#4:2')
    voice(kanun, K, k, B, 4, '666677778888', '--------^^^^', under=.42, tr=T); voice(oud, O, x.replace('E4:1.5', 'E4:.5 B3:.5 E4:.5').replace('G#4:1.5', 'G#4:.5 E4:.5 G#4:.5').replace('A4:1.5', 'A4:.5 E4:.5 A4:.5').replace('G#4:2', '~G#4:2').replace('E4:2', '~E4:2'), B, 4, '999988887777', up=-12, tr=T)
    r = 'E1 B1|E1 B1|A1 E1|E1 E1|E1 B1|E1 B1|A1 E1|E1 E1|E1 B1|D2 A1|D2 A1|E1 E1'.split('|')
    low(L, ' '.join('{0}:1 {0}:.5 {0}:.5 {1}:1 {0}:1'.format(*y.split()) for y in r), B, .88)
    beat(L, 'D..T..Tk', B / 4, 24, .56, {7: 'D..T.tTt', 15: 'D..T.tTt', 23: 'D.tTtkTt'}); drum(L, 'D.d.', B / 2, 24, .24); jingle(L, 'oxox', B / 2, 24, .055)
    return takht(O, K, L, .8, .7)
PIECES = dict(sunrise=sunrise, scales=scales, waltz=waltz, grand=grand, oud=oud_solo, ouddance=oud_dance, bayat=oud_bayat, kanun=kanun_solo, kanunruns=kanun_runs, duet=duet,
              deep=deep, drums=drums, handpan=handpan, harp=harp_song, bright=bright, chimes=chimes, classic=classic,
              lamma=lamma, helwa=helwa, shalabiya=shalabiya, banat=banat, zein=zein, sham=sham, shahnaz=shahnaz, hava=hava)

# ---------- mastering ----------
def kweight(b):                                      # loudness as people hear it (ITU-R BS.1770 weighting, ungated)
    f = np.fft.rfftfreq(b.shape[1], 1 / SR); z = np.exp(-2j * np.pi * f / SR)
    H = lambda B, A: (B[0] + B[1] * z + B[2] * z * z) / (1 + A[0] * z + A[1] * z * z)
    f4 = f / 230; phone = f4 ** 2 / np.sqrt(1 + f4 ** 4)     # a phone speaker gives almost nothing below about 230 Hz
    h = phone * H((1.5308412300, -2.6509799952, 1.1690790799), (-1.6636551133, .7125954281)) * H((1., -2., 1.), (-1.9891696736, .9891990357))
    P = np.abs(np.fft.rfft(b) * h) ** 2; return -.691 + 10 * np.log10(2 * P.sum() / b.shape[1] ** 2 + 1e-20)
def master(M, bass=.6, loud=-13., level=.55):
    b = M.b; P = M.P; f = np.fft.rfftfreq(P, 1 / SR)
    hp = (f / 42) ** 2 / (1 + (f / 42) ** 2); F = np.fft.rfft(b) * hp; b = np.fft.irfft(F, P)
    if bass:                                         # small speakers cannot move the lowest notes: add their overtones, which the ear hears as bass
        lo = np.fft.irfft(F.mean(0) / (1 + (f / 165) ** 4), P); r = np.sqrt((lo ** 2).mean()) * 3 + 1e-9
        h = np.tanh(2.4 * lo / r + .25) - np.tanh(.25); H = np.fft.rfft(h) * ((f / 150) ** 4 / (1 + (f / 150) ** 4)) / (1 + (f / 900) ** 4)
        b = b + bass * r * .34 * np.fft.irfft(H, P)
        g = 10 ** (np.interp(np.log2(np.maximum(f, 10)), np.log2([10, 60, 120, 240, 420, 700, 20000]), [-2, 0, 2.2, 2.6, 1.2, 0, 0]) / 20); b = np.fft.irfft(np.fft.rfft(b) * g, P)
    if level:                                        # lift the quiet moments: an alarm should not fade away
        e = np.sqrt(uniform_filter1d(uniform_filter1d((b ** 2).mean(0), int(.5 * SR), mode='wrap'), int(.35 * SR), mode='wrap')) + 1e-9
        b = b * np.clip((np.sqrt((b ** 2).mean()) / e) ** level, .5, 2.4)
    g = 10 ** ((loud - kweight(b)) / 20); c = .80
    for _ in range(3):                               # look-ahead limiter, wrapping round the loop
        y = b * g; pk = np.abs(y).max(0); k = np.minimum(1, c / np.maximum(pk, 1e-9)); w = int(.006 * SR) | 1
        k = minimum_filter1d(k, w, mode='wrap'); k = uniform_filter1d(uniform_filter1d(k, w, mode='wrap'), int(.02 * SR) | 1, mode='wrap'); y = y * k
        y = np.clip(y, -.84, .84); g *= 10 ** ((loud - kweight(y)) / 20)
    return y, float((k < .7).mean())
def job(name):
    r = PIECES[name](); M, o = r; y, lim = master(M, **o); e = int(PAD * SR); idx = np.arange(-e, M.P + e) % M.P
    pcm = (np.clip(y[:, idx], -1, 1) * 32767).astype('<i2').T.tobytes()
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 's16le', '-ar', str(SR), '-ac', '2', '-i', '-', '-c:a', 'libmp3lame', '-b:a', '160k', f'{OUT}/{name}.mp3'], input=pcm, check=True)
    np.save(f'{SRC}/../loop_{name}.npy', y.astype(np.float32)); return name, M.P, float(np.abs(y).max()), float(kweight(y)), lim
if __name__ == '__main__':
    SRC, OUT = sys.argv[1:3]; names = sys.argv[3:] or list(PIECES)
    with ProcessPoolExecutor(4) as ex: res = list(ex.map(job, names))
    p = SRC + '/../lengths.json'; d = json.load(open(p)) if os.path.exists(p) else {}
    for a, P, pk, l, q in res: d[a] = P; print(f'{a:10s} {P / SR:6.2f} s  peak {pk:.2f}  loudness {l:.1f}  limited over 3 dB {q:.1%}')
    json.dump(d, open(p, 'w'))
