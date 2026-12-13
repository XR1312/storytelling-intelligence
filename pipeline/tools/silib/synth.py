#!/usr/bin/env python3
"""Procedural audio for the pipeline (step 4 "配音与配乐"): sound effects, ambience loops and background music.
Pure numpy: no samples, no services, nothing to license.

    python synth.py list
    python synth.py sfx bell out.wav
    python synth.py amb night out.wav [--seconds 20]
    python synth.py bgm moonlit out.wav [--seed 3] [--bars 16]      a preset, composed from the seed
    python synth.py bgm score.json out.wav                           a score written by hand / by the LLM (简谱)
    python synth.py score moonlit score.json [--seed 3]              write the composed score so it can be edited

Score format (JSON) - melodies are written in numbered notation (简谱), movable do:
    {"bpm": 60, "key": "D", "meter": 4, "bars": 8, "reverb": 0.3, "loop": true,
     "tracks": [
       {"inst": "guqin", "vol": 0.9, "octave": 0, "notes": "5, 6, 1 2 | 3 - 2 1 | 6, - - 0 | ..."},
       {"inst": "pad",   "vol": 0.4, "octave": -1, "chords": "1 | 6 | 4 | 5"},
       {"inst": "drums", "vol": 0.5, "pattern": ["k...h...s...h...", "....w......w...."]} ]}
    notes:   1-7 scale degrees, 0 rest, ' octave up, , octave down, # / b before the digit, _ halves the length (八分音符),
             . dotted, - holds the previous note one more beat, | bar line (optional)
    chords:  one token per bar: a degree (diatonic triad on it); "5s" = open fifth + second (no third: 古风), - = hold
    pattern: 16 steps per bar: k kick  s snare  h hat  w woodblock (木鱼)  t drum (堂鼓)  c clap  r shaker  . rest
    insts:   guqin pipa xiao dizi erhu piano pad strings bell marimba chip bass drums
"""
import json
import math
import os
import re
import sys
import wave

import numpy as np

SR = 44100
TAU = 2.0 * math.pi


# ----------------------------------------------------------------------------- basics
def sec(s):
    return max(1, int(round(s * SR)))


def taxis(n):
    return np.arange(n) / SR


def _fast_len(n):
    return 1 << int(math.ceil(math.log2(max(n, 2))))


def filt(x, lo=None, hi=None, order=2, circular=False):
    """Zero-phase band filter (Butterworth-shaped magnitude) in the frequency domain. lo: high-pass corner, hi: low-pass corner."""
    n = len(x)
    m = n if circular else _fast_len(n)
    X = np.fft.rfft(x, m)
    f = np.fft.rfftfreq(m, 1.0 / SR)
    H = np.ones_like(f)
    if hi:
        H /= np.sqrt(1.0 + (f / hi) ** (2 * order))
    if lo:
        H /= np.sqrt(1.0 + (lo / np.maximum(f, 1e-6)) ** (2 * order))
    return np.fft.irfft(X * H, m)[:n]


def partials(freq, n, amps, decays=None, ratios=None, inharm=0.0):
    """Sum of sine partials. freq: Hz (scalar or array of n). amps[k]: level of partial k+1; ratios: frequency ratios
    (default harmonic 1, 2, 3 ...); decays[k]: time constant in seconds; inharm: string stiffness."""
    t = taxis(n)
    scalar = np.isscalar(freq)
    ph = TAU * (freq * t if scalar else np.cumsum(freq) / SR)
    top = freq if scalar else float(np.max(freq))
    out = np.zeros(n)
    for k, a in enumerate(amps):
        r = ratios[k] if ratios is not None else (k + 1) * math.sqrt(1.0 + inharm * (k + 1) ** 2)
        if a == 0.0 or r * top > SR * 0.45:
            continue
        p = a * np.sin(r * ph)
        if decays is not None:
            p *= np.exp(-t / decays[k])
        out += p
    return out


def adsr(n, a=0.01, d=0.1, s=0.7, r=0.2):
    """Envelope of n samples; the release takes the last r seconds."""
    rn = min(sec(r), n)
    body = n - rn
    e = np.full(n, float(s))
    an = min(sec(a), body)
    if an > 0:
        e[:an] = np.linspace(0.0, 1.0, an, endpoint=False)
    dn = min(sec(d), max(body - an, 0))
    if dn > 0:
        e[an:an + dn] = np.linspace(1.0, s, dn, endpoint=False)
    level = e[body - 1] if body > 0 else 1.0
    e[body:] = np.linspace(level, 0.0, rn)
    return e


def fade(x, a=0.003, r=0.01):
    n = len(x)
    an, rn = min(sec(a), n // 2), min(sec(r), n // 2)
    x = x.copy()
    x[:an] *= np.linspace(0, 1, an)
    x[n - rn:] *= np.linspace(1, 0, rn)
    return x


def norm(x, peak=0.85):
    m = float(np.max(np.abs(x))) if len(x) else 0.0
    return x * (peak / m) if m > 1e-9 else x


def reverb_tail(x, seconds=1.6, seed=7, damp=3800.0, circular=False):
    """Mono in, stereo out: only the reverberation (convolution with two decaying noise tails).
    circular=True folds the tail back into the buffer, which keeps a loop seamless."""
    r = np.random.default_rng(seed)
    n = len(x)
    m = sec(seconds)
    out = []
    for _ in range(2):
        h = r.standard_normal(m) * np.exp(-6.9 * taxis(m) / seconds)
        h = filt(h, 180.0, damp)
        h[:sec(0.012)] = 0.0
        h /= math.sqrt(float(np.sum(h * h))) + 1e-9
        if circular:
            hh = np.zeros(n)
            for i in range(0, m, n):
                seg = h[i:i + n]
                hh[:len(seg)] += seg
            out.append(np.fft.irfft(np.fft.rfft(x) * np.fft.rfft(hh), n))
        else:
            L = _fast_len(n + m)
            out.append(np.fft.irfft(np.fft.rfft(x, L) * np.fft.rfft(h, L), L)[:n + m])
    return np.stack(out, axis=1)


def reverb(x, seconds=1.6, mix=0.25, seed=7):
    """Mono in, stereo out, dry + wet (the result is `seconds` longer than x)."""
    wet = reverb_tail(x, seconds, seed)
    dry = np.concatenate([x, np.zeros(len(wet) - len(x))])
    return np.stack([dry, dry], axis=1) + wet * mix


def stereo(x, pan=0.0):
    if x.ndim == 2:
        return x
    a = (pan + 1.0) * math.pi / 4.0
    return np.stack([x * math.cos(a) * 1.414, x * math.sin(a) * 1.414], axis=1)


def write_wav(path, x, peak=None):
    x = np.asarray(x, dtype=np.float64)
    if peak:
        x = norm(x, peak)
    x = np.clip(x, -1.0, 1.0)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(1 if x.ndim == 1 else x.shape[1])
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32767.0).astype("<i2").tobytes())
    return path


def place(buf, x, at, gain=1.0, wrap=False):
    """Mix x into buf at sample `at`. wrap=True: what runs over the end comes back in at the start (seamless loops)."""
    n = len(buf)
    at = int(at)
    if wrap:
        at %= n
        k = min(len(x), n - at)
        buf[at:at + k] += x[:k] * gain
        rest = x[k:]
        while len(rest):
            k = min(len(rest), n)
            buf[:k] += rest[:k] * gain
            rest = rest[k:]
    else:
        if at >= n:
            return
        k = min(len(x), n - at)
        if at < 0:
            x, k, at = x[-at:], min(len(x) + at, n), 0
        if k > 0:
            buf[at:at + k] += x[:k] * gain


# ----------------------------------------------------------------------------- instruments: (freq Hz, seconds, velocity) -> mono
def i_pluck(f, dur, vel=0.8, bright=1.0, sustain=1.0, slide=0.0, pos=0.19):
    n = sec(dur + 1.5 * sustain)
    t = taxis(n)
    K = int(max(3, min(22, SR * 0.45 / f)))
    k = np.arange(1, K + 1)
    amps = np.sin(np.pi * k * pos) / k ** (1.2 / bright)
    decays = (2.3 * sustain) / (1.0 + 0.07 * k * k) * (220.0 / f) ** 0.35
    fr = f * (1.0 + slide * np.exp(-t / 0.07)) if slide else f
    x = partials(fr, n, amps, decays, inharm=0.00012)
    x *= np.minimum(t / 0.003, 1.0)
    m = min(sec(dur), n - 1)
    x[m:] *= np.exp(-(t[m:] - t[m]) / (0.8 * sustain))
    return x * vel


def i_guqin(f, dur, vel=0.8):
    return i_pluck(f, dur, vel, bright=0.8, sustain=1.5, slide=-0.012, pos=0.14)


def i_pipa(f, dur, vel=0.8):
    return i_pluck(f, dur, vel * 0.9, bright=1.5, sustain=0.45, pos=0.09)


def i_wind(f, dur, vel=0.7, breath=0.06, vib=0.012, harm=(1.0, 0.4, 0.12, 0.05, 0.02), attack=0.07, seed=0):
    n = sec(dur + 0.22)
    t = taxis(n)
    v = 1.0 + vib * np.sin(TAU * 5.1 * t) * np.clip((t - 0.22) / 0.45, 0.0, 1.0)
    x = partials(f * v, n, harm)
    # breath: mostly at the onset of the note, a trace of air while it sounds
    nz = filt(np.random.default_rng(seed + int(f)).standard_normal(n), f * 1.4, f * 6.0) * breath * (0.35 + 1.4 * np.exp(-t / 0.09))
    return (x + nz) * adsr(n, attack, 0.14, 0.86, 0.2) * vel


def i_xiao(f, dur, vel=0.7):          # 箫: dark, breathy
    return i_wind(f, dur, vel, breath=0.09, vib=0.011, harm=(1.0, 0.3, 0.08, 0.03), attack=0.09)


def i_dizi(f, dur, vel=0.7):          # 笛: bright, with the buzz of the membrane
    return i_wind(f, dur, vel * 0.8, breath=0.04, vib=0.014, harm=(1.0, 0.62, 0.34, 0.2, 0.12, 0.07), attack=0.035)


def i_erhu(f, dur, vel=0.7):
    n = sec(dur + 0.16)
    t = taxis(n)
    v = 1.0 + 0.017 * np.sin(TAU * 5.6 * t) * np.clip((t - 0.14) / 0.3, 0.0, 1.0)
    glide = 1.0 - 0.03 * np.exp(-t / 0.045)
    k = np.arange(1, 15)
    amps = (1.0 / k) * (1.0 + 1.6 * np.exp(-((k * f - 1150.0) / 600.0) ** 2))      # nasal formant
    x = partials(f * v * glide, n, amps)
    return x * adsr(n, 0.06, 0.1, 0.9, 0.14) * vel * 0.55


def i_piano(f, dur, vel=0.7):
    n = sec(dur + 0.9)
    t = taxis(n)
    K = int(max(3, min(16, SR * 0.45 / f)))
    k = np.arange(1, K + 1)
    amps = (1.0 / k ** 1.25) * (0.75 + 0.25 * np.cos(k * 1.7))
    decays = 2.0 / (1.0 + 0.1 * k) * (261.6 / f) ** 0.5
    x = partials(f, n, amps, decays, inharm=0.0004)
    x *= np.minimum(t / 0.002, 1.0)
    m = min(sec(dur), n - 1)
    x[m:] *= np.exp(-(t[m:] - t[m]) / 0.22)
    return x * vel * 0.9


def i_pad(f, dur, vel=0.5, bright=1500.0):
    n = sec(dur + 1.3)
    amps = [1.0 / k for k in range(1, 9)]
    x = sum(partials(f * d, n, amps) for d in (0.996, 1.0, 1.0045)) / 3.0
    x = filt(x, None, bright)
    return x * adsr(n, 0.45, 0.3, 0.85, 1.2) * vel * 0.6


def i_strings(f, dur, vel=0.5):
    return i_pad(f, dur, vel, bright=2600.0)


def i_bell(f, dur, vel=0.6):          # celesta-like chime
    n = sec(max(dur, 0.2) + 1.2)
    x = partials(f, n, [1.0, 0.5, 0.22, 0.16, 0.08, 0.05], [1.5, 0.9, 0.55, 0.32, 0.2, 0.14], [1.0, 2.0, 3.01, 4.2, 5.43, 6.8])
    return x * np.minimum(taxis(n) / 0.002, 1.0) * vel * 0.7


def i_marimba(f, dur, vel=0.7):
    n = sec(0.75)
    x = partials(f, n, [1.0, 0.28, 0.07], [0.28, 0.08, 0.04], [1.0, 3.93, 9.2])
    return x * np.minimum(taxis(n) / 0.002, 1.0) * vel


def i_chip(f, dur, vel=0.5, duty=0.5):   # band-limited pulse wave
    n = sec(dur + 0.03)
    K = int(max(1, min(40, SR * 0.45 / f)))
    amps = [(2.0 / (k * math.pi)) * math.sin(math.pi * k * duty) for k in range(1, K + 1)]
    return partials(f, n, amps) * adsr(n, 0.004, 0.05, 0.7, 0.03) * vel * 0.55


def i_bass(f, dur, vel=0.7):
    n = sec(dur + 0.12)
    x = partials(f, n, [1.0, 0.45, 0.18, 0.07], [1.4, 0.8, 0.45, 0.3])
    return x * adsr(n, 0.006, 0.08, 0.8, 0.1) * vel


INSTRUMENTS = {"guqin": i_guqin, "pipa": i_pipa, "pluck": i_pluck, "xiao": i_xiao, "dizi": i_dizi, "flute": i_wind, "erhu": i_erhu,
               "piano": i_piano, "pad": i_pad, "strings": i_strings, "bell": i_bell, "marimba": i_marimba, "chip": i_chip, "bass": i_bass}


# ----------------------------------------------------------------------------- percussion
def p_kick(vel=1.0):
    n = sec(0.32)
    t = taxis(n)
    f = 46.0 + 110.0 * np.exp(-t / 0.035)
    return np.sin(TAU * np.cumsum(f) / SR) * np.exp(-t / 0.11) * vel


def p_snare(vel=1.0, seed=1):
    n = sec(0.22)
    t = taxis(n)
    nz = filt(np.random.default_rng(seed).standard_normal(n), 1200.0, 8000.0) * np.exp(-t / 0.06)
    return (nz * 0.9 + np.sin(TAU * 190.0 * t) * np.exp(-t / 0.05) * 0.5) * vel * 0.7


def p_hat(vel=1.0, seed=2):
    n = sec(0.07)
    return filt(np.random.default_rng(seed).standard_normal(n), 6500.0, None) * np.exp(-taxis(n) / 0.018) * vel * 0.35


def p_wood(vel=1.0, f=820.0):
    n = sec(0.16)
    t = taxis(n)
    return (np.sin(TAU * f * t) + 0.4 * np.sin(TAU * f * 2.71 * t)) * np.exp(-t / 0.028) * vel * 0.7


def p_tom(vel=1.0, f=105.0):
    n = sec(0.55)
    t = taxis(n)
    fr = f * (1.0 + 0.5 * np.exp(-t / 0.03))
    body = np.sin(TAU * np.cumsum(fr) / SR) * np.exp(-t / 0.16)
    skin = filt(np.random.default_rng(5).standard_normal(n), 300.0, 2500.0) * np.exp(-t / 0.02) * 0.4
    return (body + skin) * vel


def p_clap(vel=1.0, seed=3):
    n = sec(0.2)
    t = taxis(n)
    e = sum(np.exp(-np.maximum(t - d, 0.0) / 0.012) * (t >= d) for d in (0.0, 0.011, 0.023)) + 0.6 * np.exp(-t / 0.07)
    return filt(np.random.default_rng(seed).standard_normal(n), 900.0, 4200.0) * e * vel * 0.4


def p_shaker(vel=1.0, seed=4):
    n = sec(0.09)
    t = taxis(n)
    return filt(np.random.default_rng(seed).standard_normal(n), 4500.0, 11000.0) * np.sin(np.pi * np.minimum(t / 0.08, 1.0)) ** 2 * vel * 0.3


DRUMS = {"k": p_kick, "s": p_snare, "h": p_hat, "w": p_wood, "t": p_tom, "c": p_clap, "r": p_shaker}


# ----------------------------------------------------------------------------- score
SEMI = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
MAJOR = [0, 2, 4, 5, 7, 9, 11]
TOKEN = re.compile(r"([#b]?)([0-7])([',]*)(_*)(\.?)|(-)|(\|)")


def key_freq(key):
    """Frequency of 1 (do) in the middle octave for a key name such as D, F#, Bb."""
    k = key.strip()
    s = SEMI[k[0].upper()] + (1 if k[1:2] == "#" else -1 if k[1:2] == "b" else 0)
    if s > 7:                 # keep do between G3 and F#4 so melodies sit in a comfortable register
        s -= 12
    return 261.6256 * 2.0 ** (s / 12.0)


def parse_notes(text):
    """简谱 -> [(start beat, beats, semitones above do | None)]"""
    out, pos = [], 0.0
    for m in TOKEN.finditer(text):
        acc, deg, octs, halves, dot, hold, bar = m.groups()
        if bar:
            continue
        if hold:
            if out:
                out[-1] = (out[-1][0], out[-1][1] + 1.0, out[-1][2])
            pos += 1.0
            continue
        beats = 1.0 / (2 ** len(halves)) * (1.5 if dot else 1.0)
        d = int(deg)
        if d == 0:
            pitch = None
        else:
            pitch = MAJOR[d - 1] + (1 if acc == "#" else -1 if acc == "b" else 0) + 12 * (octs.count("'") - octs.count(","))
        out.append((pos, beats, pitch))
        pos += beats
    return out


def parse_chords(text, meter):
    out, bar = [], 0
    for tok in text.replace("|", " ").split():
        if tok == "-":
            if out:
                out[-1] = (out[-1][0], out[-1][1] + meter, out[-1][2])
        else:
            m = re.match(r"([1-7])([',]*)(s?)", tok)
            if m:
                d = int(m.group(1)) - 1
                shift = 12 * (m.group(2).count("'") - m.group(2).count(","))
                root = MAJOR[d] + shift
                if m.group(3):                       # open voicing: root, fifth, ninth
                    pitches = [root, root + 7, root + 14]
                else:                                # diatonic triad
                    pitches = [root, MAJOR[(d + 2) % 7] + (12 if d + 2 >= 7 else 0) + shift, MAJOR[(d + 4) % 7] + (12 if d + 4 >= 7 else 0) + shift]
                out.append((bar * meter, float(meter), pitches))
        bar += 1
    return out


def render_score(score, seed=0):
    """-> stereo float array. A looping score comes out exactly bars * meter beats long and wraps seamlessly."""
    bpm = float(score.get("bpm", 72))
    meter = int(score.get("meter", 4))
    bars = int(score.get("bars", 8))
    loop = bool(score.get("loop", True))
    beat = 60.0 / bpm
    do = key_freq(score.get("key", "C"))
    n = sec(bars * meter * beat)
    total = n if loop else n + sec(3.0)
    rnd = np.random.default_rng(seed + 11)
    mix = np.zeros((total, 2))
    wet_send = np.zeros(total)
    swing = float(score.get("swing", 0.0))
    for ti, tr in enumerate(score.get("tracks", [])):
        inst = tr.get("inst", "piano")
        vol = float(tr.get("vol", 0.7))
        buf = np.zeros(total)
        if inst == "drums":
            pats = tr.get("pattern") or []
            pats = [pats] if isinstance(pats, str) else pats
            step = beat * meter / 16.0
            for pat in pats:
                cells = [c for c in pat if not c.isspace()]
                if not cells:
                    continue
                for b in range(bars):
                    for i in range(16):
                        ch = cells[(b * 16 + i) % len(cells)] if len(cells) > 16 else cells[i % len(cells)]
                        if ch in DRUMS:
                            at = (b * 16 + i) * step + (swing * step if i % 2 else 0.0)
                            v = (1.0 if i % 4 == 0 else 0.78) * (0.92 + 0.16 * rnd.random())
                            place(buf, DRUMS[ch](v), sec(at) - 1, 1.0, wrap=loop)
        else:
            fn = INSTRUMENTS.get(inst, i_piano)
            base = do * 2.0 ** int(tr.get("octave", 0))
            events = []
            if tr.get("notes"):
                events += [(s, d, [p]) for s, d, p in parse_notes(tr["notes"]) if p is not None]
            if tr.get("chords"):
                events += parse_chords(tr["chords"], meter)
            human = float(tr.get("human", 0.006))
            for s, d, pitches in events:
                if s >= bars * meter:
                    continue
                for j, p in enumerate(pitches):
                    f = base * 2.0 ** (p / 12.0)
                    v = 0.78 + 0.22 * rnd.random()
                    if abs(s - round(s / meter) * meter) < 1e-6:
                        v = min(1.0, v + 0.1)                                # the first beat of a bar leans in
                    at = s * beat + rnd.normal(0.0, human) + j * float(tr.get("strum", 0.0))
                    place(buf, fn(f, d * beat * float(tr.get("gate", 0.96)), v), max(sec(max(at, 0.0)) - 1, 0), 1.0, wrap=loop)
        buf *= vol
        mix += stereo(buf, float(tr.get("pan", 0.0)))
        wet_send += buf * float(tr.get("send", 1.0 if inst != "drums" else 0.35))
    amount = float(score.get("reverb", 0.25))
    if amount > 0:
        wet = reverb_tail(wet_send, float(score.get("reverb_time", 2.2)), seed=3, circular=loop)
        mix += wet[:total] * amount
    mix = np.tanh(mix / (np.max(np.abs(mix)) + 1e-9) * 1.25) / math.tanh(1.25)       # gentle glue
    if not loop:
        e = np.ones(total)
        e[n:] = np.linspace(1.0, 0.0, total - n) ** 2
        mix *= e[:, None]
    return norm(mix, 0.8)


# ----------------------------------------------------------------------------- composer: preset + seed -> score
PENTA = {"gong": ([1, 2, 3, 5, 6], 1, 5), "yu": ([6, 1, 2, 3, 5], 6, 3), "zhi": ([5, 6, 1, 2, 3], 5, 2), "shang": ([2, 3, 5, 6, 1], 2, 6),
         "major": ([1, 2, 3, 4, 5, 6, 7], 1, 5), "minor": ([6, 7, 1, 2, 3, 4, 5], 6, 3)}
RHYTHMS = {
    "slow": [[2, 2], [3, 1], [1, 1, 2], [4], [2, 1, 1], [1, 3], [1.5, 0.5, 2]],
    "mid": [[1, 1, 1, 1], [1.5, 0.5, 1, 1], [1, 1, 2], [0.5, 0.5, 1, 2], [2, 0.5, 0.5, 1], [1, 0.5, 0.5, 2], [1, 1, 1.5, 0.5]],
    "fast": [[0.5, 0.5, 0.5, 0.5, 1, 1], [1, 0.5, 0.5, 1, 1], [0.5, 0.5, 1, 0.5, 0.5, 1], [1, 1, 0.5, 0.5, 1], [0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 1],
             [1.5, 0.5, 0.5, 0.5, 1]],
}
PROGRESSIONS = {"gong": ["1s 6,s 4,s 5,s", "1s 5,s 6,s 5,s", "1s 2s 6,s 5,s"], "yu": ["6,s 4,s 5,s 6,s", "6,s 5,s 4,s 3,s", "6,s 2s 5,s 6,s"],
                "zhi": ["5,s 1s 4,s 5,s", "5,s 6,s 1s 5,s"], "shang": ["2s 5,s 1s 2s"],
                "major": ["1 6, 4, 5,", "1 5, 6, 4,", "1 4, 5, 1", "4, 5, 3, 6,"], "minor": ["6, 4, 5, 3,", "6, 4, 1 5,", "6, 5, 4, 5,"]}
PRESETS = {
    # name: tempo, key, mode, lead, rhythm feel, extras
    "ancient_calm": dict(bpm=60, key="D", mode="gong", lead="guqin", feel="slow", second="xiao", pad=0.32, title="古风·宁静"),
    "moonlit": dict(bpm=52, key="E", mode="yu", lead="xiao", feel="slow", second="guqin", pad=0.36, title="月夜·清幽"),
    "ancient_joy": dict(bpm=104, key="G", mode="zhi", lead="dizi", feel="fast", second="pipa", drums=["w...w...w...w.w.", "........t......."], pad=0.0, title="古风·欢快"),
    "sorrow": dict(bpm=56, key="A", mode="yu", lead="erhu", feel="slow", second="guqin", pad=0.34, title="哀婉"),
    "tense": dict(bpm=88, key="D", mode="minor", lead="strings", feel="mid", bass=True, drums=["t.......t..t....", "....r.r.....r.r."], pad=0.4, title="紧张"),
    "warm": dict(bpm=76, key="F", mode="major", lead="piano", feel="mid", pad=0.3, bass=True, title="温馨"),
    "playful": dict(bpm=116, key="C", mode="major", lead="marimba", feel="fast", bass=True, drums=["k...h...k.k.h...", "....c.......c..."], pad=0.0, title="俏皮"),
    "meme": dict(bpm=132, key="F", mode="major", lead="chip", feel="fast", bass=True, drums=["k..hk..hk..hk.hh", "....s.......s..."], pad=0.0, title="魔性洗脑"),
    "office": dict(bpm=96, key="Bb", mode="major", lead="piano", feel="mid", bass=True, drums=["k.....h.k...h...", "....r...r...r.r."], pad=0.25, title="日常·写字楼"),
    "mystery": dict(bpm=66, key="B", mode="minor", lead="bell", feel="slow", pad=0.42, title="悬疑"),
    "sad_piano": dict(bpm=60, key="A", mode="minor", lead="piano", feel="slow", pad=0.35, title="伤感"),
    "hopeful": dict(bpm=84, key="G", mode="major", lead="piano", feel="mid", second="strings", pad=0.3, bass=True, title="希望"),
}


def _jianpu(deg, octv, beats):
    s = str(deg) + ("'" * octv if octv > 0 else "," * (-octv))
    whole = int(beats)
    frac = beats - whole
    if beats == 0.5:
        return s + "_"
    if beats == 0.25:
        return s + "__"
    if beats == 1.5:
        return s + "."
    if beats == 0.75:
        return s + "_."
    out = s + " -" * (whole - 1)
    if frac == 0.5:                       # e.g. 2.5 beats: hold, then a tied half is written as a repeat
        out += " " + s + "_"
    return out


def _up(deg, octv, steps):
    """The scale degree `steps` diatonic steps above (deg, octave)."""
    d = deg + steps
    while d > 7:
        d -= 7
        octv += 1
    return d, octv


def _tok(deg, octv, tail=""):
    return "%d%s%s" % (deg, "'" * octv if octv > 0 else "," * (-octv), tail)


SUSTAINED = ("xiao", "dizi", "erhu", "strings", "pad", "flute")


def compose(preset="ancient_calm", seed=1, bars=16):
    """Write a small piece: four-bar phrases A A' B A' over a chord loop. The same preset + seed gives the same piece.
    The result is an ordinary score (简谱), so it can be edited by hand before rendering."""
    P = PRESETS[preset]
    r = np.random.default_rng(seed * 7919 + sum(map(ord, preset)))
    scale, tonic, half = PENTA[P["mode"]]
    ladder = sorted(((d, o) for o in (-1, 0, 1) for d in scale), key=lambda x: MAJOR[x[0] - 1] + 12 * x[1])
    home = ladder.index((tonic, 0 if tonic <= 3 else -1))
    lo, hi = max(home - 2, 0), min(home + 7, len(ladder) - 1)
    cells = RHYTHMS[P["feel"]]
    prog = PROGRESSIONS[P["mode"]][int(r.integers(len(PROGRESSIONS[P["mode"]])))].split()

    def walk(idx, rhythm, lift=0):
        out = []
        for beats in rhythm:
            idx = int(np.clip(idx + int(r.choice([-2, -1, -1, 0, 1, 1, 2])), lo, hi))
            if idx > home + 4 + lift and r.random() < 0.6:
                idx -= 2
            if idx < home - 1 and r.random() < 0.6:
                idx += 2
            out.append([idx, beats])
        return out, idx

    def phrase(start, end_degree, head=None, lift=0):
        if head is None:
            b1, idx = walk(start, cells[int(r.integers(len(cells)))], lift)
            b2, idx = walk(idx, cells[int(r.integers(len(cells)))], lift)
        else:
            b1, b2 = [list(x) for x in head[0]], [list(x) for x in head[1]]
        shift = int(r.choice([-1, 1, 2]))
        b3 = [[int(np.clip(i + shift, lo, hi)), beats] for i, beats in b1]          # bar 3 echoes bar 1 a step away
        ends = [[2, 2]] if P["feel"] == "slow" else [[1, 1, 2], [1.5, 0.5, 2], [0.5, 0.5, 1, 2]]
        rh = ends[int(r.integers(len(ends)))]
        b4, idx = walk(b3[-1][0], rh[:-1], lift)
        cand = [i for i, (d, o) in enumerate(ladder) if d == end_degree and lo <= i <= hi]
        b4.append([min(cand, key=lambda i: abs(i - idx)), rh[-1]])                  # the phrase comes to rest
        return [b1, b2, b3, b4]

    A = phrase(home + 1, half)
    A2 = phrase(home + 1, tonic, head=A[:2])
    B = phrase(min(home + 3, hi), half, lift=2)
    plan = [A, A2, B, A2]
    line = []
    for i in range(bars):
        bar = plan[(i // 4) % 4][i % 4]
        toks = []
        for j, (idx, beats) in enumerate(bar):
            d, o = ladder[idx]
            if P["feel"] != "slow" and j > 0 and beats <= 0.5 and r.random() < 0.12:
                toks.append("0_")
            else:
                toks.append(_jianpu(d, o, beats))
        line.append(" ".join(toks))
    lead_up = 1 if P["lead"] in ("dizi", "bell", "marimba", "chip") else 0
    tracks = [{"inst": P["lead"], "vol": 0.9, "octave": lead_up, "notes": " | ".join(line), "pan": -0.1}]
    roots = []
    for i in range(bars):
        m = re.match(r"([1-7])([',]*)", prog[i % len(prog)])
        roots.append((int(m.group(1)), m.group(2).count("'") - m.group(2).count(",")))
    if P.get("pad"):
        tracks.append({"inst": "pad", "vol": P["pad"], "octave": 0, "chords": " | ".join(prog[i % len(prog)] for i in range(bars)), "pan": 0.15})
    if P.get("second"):
        second = []
        for i, (d, o) in enumerate(roots):
            f = _up(d, o, 4)
            h = _up(d, o, 7)
            if P["second"] in SUSTAINED:                       # a long tone under the melody
                x = f if i % 2 else h
                second.append(_tok(x[0], x[1]) + " - - -")
            elif P["feel"] == "fast":
                second.append(" ".join(_tok(x[0], x[1], "_") for x in ((d, o), f, h, f, (d, o), f, h, f)))
            else:                                              # broken chord answering in the gaps
                second.append("0 %s %s %s" % (_tok(d, o), _tok(*f), _tok(*h)) if i % 2 == 0 else "%s - %s -" % (_tok(d, o), _tok(*f)))
        tracks.append({"inst": P["second"], "vol": 0.3 if P["second"] in SUSTAINED else 0.42, "octave": 0, "notes": " | ".join(second), "pan": 0.3})
    if P.get("bass"):
        bass = []
        for d, o in roots:
            f = _up(d, o, 4)
            if P["feel"] == "fast":
                bass.append("%s %s %s %s %s %s" % (_tok(d, o), _tok(d, o, "_"), _tok(d, o, "_"), _tok(*f), _tok(d, o, "_"), _tok(d, o, "_")))
            else:
                bass.append("%s - %s %s" % (_tok(d, o), _tok(d, o), _tok(*f)))
        tracks.append({"inst": "bass", "vol": 0.6, "octave": -1, "notes": " | ".join(bass)})
    if P.get("drums"):
        tracks.append({"inst": "drums", "vol": 0.5, "pattern": P["drums"]})
    return {"title": P["title"], "preset": preset, "seed": seed, "bpm": P["bpm"], "key": P["key"], "meter": 4, "bars": bars,
            "reverb": 0.34 if P["feel"] == "slow" else 0.18, "loop": True, "tracks": tracks}


def bgm(name_or_score, seed=1, bars=16):
    if isinstance(name_or_score, dict):
        return render_score(name_or_score, seed)
    if os.path.exists(name_or_score):
        with open(name_or_score, encoding="utf-8") as f:
            return render_score(json.load(f), seed)
    return render_score(compose(name_or_score, seed, bars), seed)


# ----------------------------------------------------------------------------- sound effects
def _seq(notes, inst=i_bell, gap=0.09, vel=0.7):
    total = sec(gap * len(notes) + 1.6)
    buf = np.zeros(total)
    for i, f in enumerate(notes):
        place(buf, inst(f, 0.3, vel), sec(i * gap) - 1)
    return buf


def s_ui_tick():
    n = sec(0.05)
    t = taxis(n)
    return np.sin(TAU * 1700.0 * t) * np.exp(-t / 0.008) * 0.6


def s_ui_select():
    return _seq([880.0, 1318.5], i_marimba, 0.06)[:sec(0.5)]


def s_ui_back():
    return _seq([784.0, 523.3], i_marimba, 0.06, 0.55)[:sec(0.5)]


def s_objective():
    return _seq([587.3, 880.0, 1174.7], i_bell, 0.12, 0.6)


def s_solved():
    return _seq([523.3, 659.3, 784.0, 1046.5, 1318.5, 1568.0], i_bell, 0.085, 0.65)


def s_fail():
    n = sec(0.5)
    t = taxis(n)
    e = ((t < 0.16) | ((t > 0.22) & (t < 0.42))).astype(float)
    return filt(i_chip(98.0, 0.5, 0.9, 0.3)[:n] * e, None, 900.0) * 1.4


def s_pickup():
    n = sec(0.28)
    t = taxis(n)
    f = 620.0 + 1100.0 * (t / 0.28) ** 0.6
    return (np.sin(TAU * np.cumsum(f) / SR) * np.exp(-t / 0.12) * 0.7 + np.pad(i_bell(1760.0, 0.1, 0.4), (sec(0.1), 0))[:n] * 0.6)


def s_toast():
    return i_bell(880.0, 0.3, 0.6)


def s_bell():           # 铜钟
    n = sec(3.2)
    t = taxis(n)
    f = 392.0
    x = partials(f, n, [0.5, 1.0, 0.55, 0.3, 0.42, 0.18, 0.14, 0.1, 0.06], [3.0, 2.2, 1.6, 1.1, 1.3, 0.7, 0.5, 0.35, 0.25],
                 [0.5, 1.0, 1.19, 1.5, 2.0, 2.51, 2.66, 3.01, 4.1])
    x *= 1.0 + 0.12 * np.sin(TAU * 2.3 * t)                              # slow beating, as in a cast bell
    strike = filt(np.random.default_rng(1).standard_normal(n), 900.0, 5000.0) * np.exp(-t / 0.012) * 0.5
    return (x + strike) * np.minimum(t / 0.002, 1.0)


def s_gong():           # 锣
    n = sec(3.5)
    t = taxis(n)
    r = np.random.default_rng(2)
    ratios = sorted(r.uniform(1.0, 9.0, 26))
    x = partials(110.0, n, [1.0 / (1 + 0.25 * k) for k in range(26)], [2.6 / (1 + 0.12 * k) for k in range(26)], ratios)
    bloom = 1.0 - 0.6 * np.exp(-t / 0.25)
    return x * bloom * np.minimum(t / 0.004, 1.0)


def s_ignite():         # a lamp catches fire
    n = sec(0.9)
    t = taxis(n)
    r = np.random.default_rng(3)
    whoosh = filt(r.standard_normal(n), 250.0, 2600.0) * np.exp(-((t - 0.13) / 0.11) ** 2)
    crack = np.zeros(n)
    for at in r.uniform(0.2, 0.85, 9):
        place(crack, filt(r.standard_normal(sec(0.012)), 1500.0, None) * np.exp(-taxis(sec(0.012)) / 0.003), sec(at), r.uniform(0.2, 0.6))
    return whoosh * 0.9 + crack * 0.5


def s_door():           # wooden door: creak, then it comes to rest
    n = sec(1.5)
    t = taxis(n)
    f = 95.0 + 45.0 * np.sin(TAU * 0.9 * t + 0.4) + 14.0 * np.sin(TAU * 7.0 * t)
    ph = np.cumsum(f) / SR
    saw = 2.0 * (ph - np.floor(ph + 0.5))
    creak = filt(saw, 500.0, 2600.0) * np.clip(np.sin(np.pi * np.minimum(t / 1.15, 1.0)), 0, 1) ** 0.6 * (0.6 + 0.4 * np.sin(TAU * 11.0 * t) ** 2)
    thud = np.pad(p_tom(0.8, 70.0), (sec(1.12), 0))[:n]
    return creak * 0.55 + thud * 0.7


def s_chest():
    n = sec(0.8)
    buf = np.zeros(n)
    place(buf, p_wood(0.9, 1500.0), sec(0.0))
    place(buf, p_wood(0.6, 2300.0), sec(0.07))
    place(buf, s_door()[sec(0.25):sec(0.75)] * 0.8, sec(0.14))
    return buf


def s_stone():          # stone grinding on stone
    n = sec(1.3)
    t = taxis(n)
    r = np.random.default_rng(4)
    x = filt(r.standard_normal(n), 60.0, 700.0) * (0.55 + 0.45 * np.abs(np.sin(TAU * 6.5 * t + np.cumsum(r.standard_normal(n)) * 0.002)))
    return x * np.sin(np.pi * t / 1.3) ** 0.5 * 1.2


def s_splash():
    n = sec(0.9)
    t = taxis(n)
    r = np.random.default_rng(5)
    x = filt(r.standard_normal(n), 400.0, 6000.0) * (np.exp(-t / 0.05) + 0.5 * np.exp(-((t - 0.15) / 0.12) ** 2))
    for at in r.uniform(0.1, 0.7, 8):
        f0 = r.uniform(600, 1800)
        m = sec(0.05)
        place(x, np.sin(TAU * np.cumsum(f0 * (1 + 2.0 * taxis(m) / 0.05)) / SR) * np.exp(-taxis(m) / 0.015) * 0.25, sec(at))
    return x * 0.8


def s_paper():
    n = sec(0.6)
    t = taxis(n)
    r = np.random.default_rng(6)
    e = np.zeros(n)
    for at in r.uniform(0.0, 0.5, 14):
        e += np.exp(-np.abs(t - at) / r.uniform(0.008, 0.03)) * r.uniform(0.3, 1.0)
    return filt(r.standard_normal(n), 2500.0, 9000.0) * e * 0.35


def s_whoosh():
    n = sec(0.55)
    t = taxis(n)
    x = np.random.default_rng(7).standard_normal(n)
    lo = filt(x, 200.0, 900.0)
    hi = filt(x, 900.0, 4000.0)
    m = t / 0.55
    return (lo * (1 - m) + hi * m) * np.sin(np.pi * m) ** 1.5 * 1.3


def s_pop():
    n = sec(0.09)
    t = taxis(n)
    return np.sin(TAU * np.cumsum(260.0 + 900.0 * np.exp(-t / 0.012)) / SR) * np.exp(-t / 0.02)


def s_thud():
    return p_tom(1.0, 62.0)


def s_coin():
    return _seq([1975.5, 2637.0], i_bell, 0.07, 0.5)[:sec(0.9)]


def s_boing():          # cartoon spring
    n = sec(0.7)
    t = taxis(n)
    f = 180.0 * (1.0 + 0.55 * np.sin(TAU * 13.0 * t) * np.exp(-t / 0.25)) * (1.0 + 0.8 * t)
    return np.sin(TAU * np.cumsum(f) / SR) * np.exp(-t / 0.28)


def s_sad_trombone():   # wah wah wah waaah
    out = np.zeros(sec(2.6))
    for i, (f, d) in enumerate([(293.7, 0.42), (277.2, 0.42), (261.6, 0.42), (246.9, 1.1)]):
        n = sec(d)
        t = taxis(n)
        fr = f * (1.0 - 0.02 * t / d) * (1.0 + (0.012 * np.sin(TAU * 5.5 * t) if i == 3 else 0.0))
        x = partials(fr, n, [1.0 / k for k in range(1, 12)])
        wah = filt(x, None, 700.0) * 0.6 + filt(x, 500.0, 1700.0) * (0.3 + 0.7 * np.sin(np.pi * t / d))
        place(out, wah * adsr(n, 0.04, 0.05, 0.9, 0.08), sec(i * 0.45))
    return out


def s_notify():         # a work-chat message arrives
    return _seq([1174.7, 1568.0, 1174.7], i_marimba, 0.085, 0.7)[:sec(0.7)]


def s_alarm():
    out = np.zeros(sec(1.3))
    for i in range(4):
        place(out, i_chip(1975.5, 0.09, 0.6, 0.5), sec(i * 0.16 + (0.3 if i >= 2 else 0.0)))
    return out


def s_keyboard():
    r = np.random.default_rng(8)
    out = np.zeros(sec(1.2))
    at = 0.0
    while at < 1.1:
        m = sec(0.03)
        click = filt(r.standard_normal(m), 1200.0, 6000.0) * np.exp(-taxis(m) / 0.006)
        place(out, click, sec(at), r.uniform(0.4, 0.8))
        at += r.uniform(0.06, 0.16)
    return out


def s_rimshot():        # ba-dum-tss
    out = np.zeros(sec(1.6))
    place(out, p_tom(0.9, 150.0), sec(0.0))
    place(out, p_tom(1.0, 110.0), sec(0.18))
    n = sec(1.1)
    t = taxis(n)
    place(out, filt(np.random.default_rng(9).standard_normal(n), 5000.0, None) * np.exp(-t / 0.3) * 0.5, sec(0.42))
    place(out, p_snare(0.8), sec(0.42))
    return out


def s_camera():
    out = np.zeros(sec(0.25))
    place(out, p_wood(0.6, 2600.0), 0)
    place(out, p_hat(1.4), sec(0.05))
    place(out, p_wood(0.5, 1900.0), sec(0.11))
    return out


def s_cash():           # cha-ching
    out = np.zeros(sec(1.4))
    place(out, p_wood(0.8, 1300.0), 0)
    place(out, s_keyboard()[:sec(0.12)], sec(0.04))
    place(out, _seq([2093.0, 2637.0, 3136.0], i_bell, 0.045, 0.5), sec(0.2))
    return out


def s_heartbeat():
    out = np.zeros(sec(1.0))
    place(out, p_kick(1.0), 0)
    place(out, p_kick(0.7), sec(0.24))
    return filt(out, None, 160.0) * 2.0


def s_step():
    n = sec(0.16)
    t = taxis(n)
    return filt(np.random.default_rng(10).standard_normal(n), 120.0, 1400.0) * np.exp(-t / 0.035) * 0.8


def s_swish():
    return s_whoosh()[:sec(0.3)] * 0.8


SFX = {"UI_Tick": s_ui_tick, "UI_Select": s_ui_select, "UI_Back": s_ui_back, "Objective": s_objective, "Solved": s_solved, "Fail": s_fail,
       "Pickup": s_pickup, "Toast": s_toast, "Bell": s_bell, "Gong": s_gong, "Ignite": s_ignite, "Door": s_door, "Chest": s_chest,
       "Stone": s_stone, "Splash": s_splash, "Paper": s_paper, "Whoosh": s_whoosh, "Pop": s_pop, "Thud": s_thud, "Coin": s_coin,
       "Boing": s_boing, "SadTrombone": s_sad_trombone, "Notify": s_notify, "Alarm": s_alarm, "Keyboard": s_keyboard, "Rimshot": s_rimshot,
       "Camera": s_camera, "Cash": s_cash, "Heartbeat": s_heartbeat, "Step": s_step, "Swish": s_swish}
SFX_INFO = {"UI_Tick": "对话推进的轻响", "UI_Select": "选择确认", "UI_Back": "返回/取消", "Objective": "新目标提示", "Solved": "谜题解开", "Fail": "操作错误",
            "Pickup": "获得物品", "Toast": "提示条", "Bell": "铜钟", "Gong": "锣", "Ignite": "点灯/点火", "Door": "木门开合", "Chest": "箱子/机关",
            "Stone": "石头摩擦", "Splash": "水花", "Paper": "纸张/衣物", "Whoosh": "风声掠过", "Pop": "气泡/弹出", "Thud": "重物落地", "Coin": "钱币",
            "Boing": "弹簧(搞笑)", "SadTrombone": "失落长号(搞笑)", "Notify": "消息提示音", "Alarm": "闹钟", "Keyboard": "键盘敲击", "Rimshot": "冷笑话鼓点",
            "Camera": "快门", "Cash": "收银", "Heartbeat": "心跳", "Step": "脚步", "Swish": "挥动"}


def sfx(name):
    x = SFX[name]()
    return fade(norm(x, 0.8), 0.001, 0.02)


# ----------------------------------------------------------------------------- ambience loops (seamless)
def _bed(n, r, lo, hi, swell=0.0, rate=0.1):
    x = filt(r.standard_normal(n), lo, hi, circular=True)
    if swell:
        k = max(1, int(round(rate * n / SR)))                 # whole cycles so the loop closes
        x *= 1.0 - swell + swell * (0.5 + 0.5 * np.sin(TAU * k * np.arange(n) / n + r.uniform(0, TAU)))
    return x / (np.std(x) + 1e-9)


def a_night(seconds=20.0, seed=1):       # crickets and a little air
    n = sec(seconds)
    r = np.random.default_rng(seed)
    out = _bed(n, r, 80.0, 700.0, 0.6, 0.12) * 0.035
    for c in range(5):
        f = r.uniform(3900.0, 5200.0)
        period = r.uniform(0.55, 1.1)
        m = sec(0.016)
        pulse = np.sin(TAU * f * taxis(m)) * np.sin(np.pi * np.arange(m) / m) ** 2
        chirp = np.zeros(sec(0.11))
        for j in range(int(r.integers(2, 5))):
            place(chirp, pulse, sec(j * 0.024))
        count = int(seconds / period)
        level = r.uniform(0.02, 0.06)
        for i in range(count):
            place(out, chirp, sec(i * seconds / count + r.uniform(0, 0.03)), level * r.uniform(0.7, 1.0), wrap=True)
    return out


def a_wind(seconds=20.0, seed=2):
    n = sec(seconds)
    r = np.random.default_rng(seed)
    return _bed(n, r, 90.0, 600.0, 0.7, 0.15) * 0.12 + _bed(n, r, 500.0, 2200.0, 0.85, 0.22) * 0.04


def a_birds(seconds=20.0, seed=3):
    n = sec(seconds)
    r = np.random.default_rng(seed)
    out = _bed(n, r, 150.0, 1500.0, 0.5, 0.1) * 0.02
    for _ in range(int(seconds * 1.6)):
        f0 = r.uniform(2200.0, 4600.0)
        notes = int(r.integers(2, 6))
        at = r.uniform(0, seconds)
        for j in range(notes):
            m = sec(r.uniform(0.04, 0.09))
            t = taxis(m)
            fr = f0 * (1.0 + r.uniform(-0.25, 0.35) * t / t[-1]) * (1.0 + 0.03 * np.sin(TAU * 40.0 * t))
            tw = np.sin(TAU * np.cumsum(fr) / SR) * np.sin(np.pi * np.arange(m) / m) ** 2
            place(out, tw, sec(at + j * r.uniform(0.07, 0.13)), r.uniform(0.02, 0.07), wrap=True)
    return out


def a_stream(seconds=20.0, seed=4):
    n = sec(seconds)
    r = np.random.default_rng(seed)
    out = _bed(n, r, 500.0, 5000.0, 0.25, 0.4) * 0.06 + _bed(n, r, 150.0, 900.0, 0.4, 0.2) * 0.04
    for _ in range(int(seconds * 14)):
        m = sec(r.uniform(0.02, 0.06))
        t = taxis(m)
        f0 = r.uniform(500.0, 2200.0)
        b = np.sin(TAU * np.cumsum(f0 * (1.0 + 1.5 * t / t[-1])) / SR) * np.exp(-t / 0.012)
        place(out, b, sec(r.uniform(0, seconds)), r.uniform(0.01, 0.04), wrap=True)
    return out


def a_rain(seconds=20.0, seed=5):
    n = sec(seconds)
    r = np.random.default_rng(seed)
    out = _bed(n, r, 900.0, 9000.0, 0.15, 0.3) * 0.07 + _bed(n, r, 100.0, 500.0, 0.3, 0.1) * 0.03
    for _ in range(int(seconds * 30)):
        m = sec(0.012)
        place(out, filt(r.standard_normal(m), 2000.0, None) * np.exp(-taxis(m) / 0.003), sec(r.uniform(0, seconds)), r.uniform(0.02, 0.08), wrap=True)
    return out


def a_city(seconds=20.0, seed=6):        # traffic far away
    n = sec(seconds)
    r = np.random.default_rng(seed)
    out = _bed(n, r, 40.0, 320.0, 0.5, 0.1) * 0.14 + _bed(n, r, 300.0, 1800.0, 0.7, 0.25) * 0.03
    for _ in range(3):                    # a car passes
        m = sec(r.uniform(3.0, 5.0))
        t = taxis(m)
        car = filt(r.standard_normal(m), 120.0, 1400.0) * np.exp(-((t - t[-1] / 2) / (t[-1] / 5)) ** 2)
        place(out, car, sec(r.uniform(0, seconds)), 0.08, wrap=True)
    return out


def a_office(seconds=20.0, seed=7):      # air conditioning, keyboards
    n = sec(seconds)
    r = np.random.default_rng(seed)
    out = _bed(n, r, 60.0, 400.0, 0.1, 0.1) * 0.09 + np.sin(TAU * 100.0 * np.round(100.0 * seconds) / (100.0 * seconds) * taxis(n)) * 0.008
    at = 0.0
    while at < seconds:
        if r.random() < 0.6:
            for j in range(int(r.integers(3, 14))):
                m = sec(0.025)
                click = filt(r.standard_normal(m), 1500.0, 6000.0) * np.exp(-taxis(m) / 0.005)
                place(out, click, sec(at + j * r.uniform(0.07, 0.15)), r.uniform(0.015, 0.04), wrap=True)
        at += r.uniform(1.0, 2.5)
    return out


def a_fire(seconds=20.0, seed=8):
    n = sec(seconds)
    r = np.random.default_rng(seed)
    out = _bed(n, r, 80.0, 900.0, 0.4, 0.5) * 0.06
    for _ in range(int(seconds * 9)):
        m = sec(r.uniform(0.004, 0.02))
        place(out, filt(r.standard_normal(m), 1200.0, None) * np.exp(-taxis(m) / 0.004), sec(r.uniform(0, seconds)), r.uniform(0.03, 0.14), wrap=True)
    return out


AMB = {"Night": a_night, "Wind": a_wind, "Birds": a_birds, "Stream": a_stream, "Rain": a_rain, "City": a_city, "Office": a_office, "Fire": a_fire}
AMB_INFO = {"Night": "夜晚虫鸣", "Wind": "风声", "Birds": "清晨鸟鸣", "Stream": "流水", "Rain": "雨声", "City": "城市远处车流", "Office": "办公室", "Fire": "篝火/炉火"}


def amb(name, seconds=20.0):
    x = AMB[name](seconds)
    return norm(stereo(x) if x.ndim == 1 else x, 0.5)


def catalog():
    return {"sfx": SFX_INFO, "amb": AMB_INFO, "bgm": {k: v["title"] for k, v in PRESETS.items()}, "instruments": sorted(INSTRUMENTS) + ["drums"]}


def main():
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", choices=["sfx", "amb", "bgm", "score", "list"])
    ap.add_argument("name", nargs="?")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--bars", type=int, default=16)
    ap.add_argument("--seconds", type=float, default=20.0)
    a = ap.parse_args()
    if a.kind == "list":
        print(json.dumps(catalog(), ensure_ascii=False, indent=1))
        return
    if not a.name or not a.out:
        ap.error("name and out are required")
    if a.kind == "sfx":
        write_wav(a.out, sfx(a.name))
    elif a.kind == "amb":
        write_wav(a.out, amb(a.name, a.seconds))
    elif a.kind == "score":
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(compose(a.name, a.seed, a.bars), f, ensure_ascii=False, indent=1)
    else:
        write_wav(a.out, bgm(a.name, a.seed, a.bars))
    print(a.out)


if __name__ == "__main__":
    main()
