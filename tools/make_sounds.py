#!/usr/bin/env python3
"""Generate the bundled placeholder sound effects (build-time; pure Python, no licences involved).

Writes 16-bit mono 22.05 kHz WAV files into src/witchmountain/data/sounds/.
"""
import math
import os
import random
import struct
import wave

RATE = 22050
OUT = os.path.join(os.path.dirname(__file__), "..", "src", "witchmountain", "data", "sounds")
random.seed(7)


def env(t, a, d, total):
    if t < a:
        return t / a
    return max(0.0, math.exp(-(t - a) / d)) * (1 - max(0, t - total + 0.05) / 0.05 if t > total - 0.05 else 1)


def bell(freq, t, partials=((1, 1), (2.76, 0.5), (5.4, 0.25), (8.93, 0.12))):
    return sum(a * math.sin(2 * math.pi * freq * k * t) * math.exp(-t * (1.5 + k)) for k, a in partials)


def write(name, samples):
    peak = max(1e-9, max(abs(s) for s in samples))
    os.makedirs(OUT, exist_ok=True)
    with wave.open(os.path.join(OUT, name), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", int(32000 * 0.85 * s / peak)) for s in samples))
    print(name, len(samples) / RATE, "s")


def chime():
    n = int(RATE * 1.4)
    out = []
    for i in range(n):
        t = i / RATE
        s = bell(1318.5, t) * 0.6
        if t > 0.12:
            s += bell(1975.5, t - 0.12) * 0.5
        out.append(s * min(1, t * 400))
    return out


def powerup():
    n = int(RATE * 0.9)
    out = []
    ph = 0.0
    for i in range(n):
        t = i / RATE
        f = 220 * (2 ** (t * 2.6)) * (1 + 0.02 * math.sin(2 * math.pi * 9 * t))
        ph += 2 * math.pi * f / RATE
        s = math.sin(ph) + 0.35 * math.sin(2 * ph) + 0.2 * math.sin(3 * ph)
        a = min(1, t * 30) * (1 - max(0, t - 0.7) / 0.2)
        out.append(s * a)
    return out


def hurt():
    n = int(RATE * 0.55)
    out = []
    lp = 0.0
    for i in range(n):
        t = i / RATE
        f = 95 * math.exp(-t * 3)
        body = math.sin(2 * math.pi * f * t) * math.exp(-t * 9)
        noise = random.uniform(-1, 1)
        lp += (noise - lp) * 0.08
        out.append(body * 1.0 + lp * 1.8 * math.exp(-t * 22))
    return out


def toll():
    n = int(RATE * 3.2)
    out = []
    for i in range(n):
        t = i / RATE
        s = 0.0
        for start in (0.0, 1.5):
            if t >= start:
                tt = t - start
                s += bell(110, tt, ((1, 1), (2.0, 0.6), (2.4, 0.4), (3.0, 0.3), (4.2, 0.2))) * 0.8
                s += 0.3 * math.sin(2 * math.pi * 55 * tt) * math.exp(-tt * 1.2)
        out.append(s * min(1, t * 200))
    return out


def coins():
    n = int(RATE * 0.7)
    out = [0.0] * n
    for k, start in enumerate((0.0, 0.09, 0.2)):
        f = (2637, 3136, 2793)[k]
        for i in range(int(start * RATE), n):
            t = i / RATE - start
            out[i] += math.sin(2 * math.pi * f * t) * math.exp(-t * 14) + 0.4 * math.sin(2 * math.pi * f * 1.5 * t) * math.exp(-t * 20)
    return out


def drain():
    n = int(RATE * 0.8)
    out = []
    ph = 0.0
    for i in range(n):
        t = i / RATE
        f = 660 * (2 ** (-t * 2.2))
        ph += 2 * math.pi * f / RATE
        out.append((math.sin(ph) + 0.3 * math.sin(3 * ph)) * min(1, t * 40) * (1 - t / 0.8))
    return out


def fanfare():
    notes = [(523.25, 0.0, 0.18), (659.25, 0.18, 0.18), (783.99, 0.36, 0.18), (1046.5, 0.56, 0.9)]
    n = int(RATE * 1.6)
    out = [0.0] * n
    for f, st, du in notes:
        for i in range(int(st * RATE), min(n, int((st + du + 0.25) * RATE))):
            t = i / RATE - st
            a = min(1, t * 60) * (1.0 if t < du else max(0.0, 1 - (t - du) / 0.25))
            ph = 2 * math.pi * f * t * (1 + 0.004 * math.sin(2 * math.pi * 5 * t))
            out[i] += a * (math.sin(ph) + 0.5 * math.sin(2 * ph) + 0.33 * math.sin(3 * ph) + 0.2 * math.sin(4 * ph))
    return out


def defeat():
    notes = [(392.0, 0.0, 0.35), (369.99, 0.35, 0.35), (349.23, 0.7, 0.35), (329.63, 1.05, 1.0)]
    n = int(RATE * 2.4)
    out = [0.0] * n
    for f, st, du in notes:
        for i in range(int(st * RATE), min(n, int((st + du + 0.3) * RATE))):
            t = i / RATE - st
            a = min(1, t * 30) * (1.0 if t < du else max(0.0, 1 - (t - du) / 0.3)) * math.exp(-t * 0.8)
            ph = 2 * math.pi * f * t
            out[i] += a * (math.sin(ph) + 0.6 * math.sin(3 * ph) + 0.3 * math.sin(5 * ph))
    return out


def mystic():
    n = int(RATE * 2.6)
    out = []
    freqs = (880.0, 1108.73, 1318.51, 1760.0, 2217.46)
    for i in range(n):
        t = i / RATE
        s = 0.0
        for k, f in enumerate(freqs):
            st = k * 0.16
            if t >= st:
                tt = t - st
                s += math.sin(2 * math.pi * f * tt * (1 + 0.003 * math.sin(2 * math.pi * 6 * tt))) * math.exp(-tt * 1.6) * 0.6
        out.append(s * min(1, t * 300))
    return out


write("chime.wav", chime())
write("fanfare.wav", fanfare())
write("defeat-sting.wav", defeat())
write("mystical-chime.wav", mystic())
write("power-up.wav", powerup())
write("hurt-thud.wav", hurt())
write("death-toll.wav", toll())
write("coins.wav", coins())
write("magic-drain.wav", drain())
