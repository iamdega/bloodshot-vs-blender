"""Sound for the six films: public-domain recordings, cut, pitched, panned and mixed in time with the picture.

python sound/mix.py [bloodshot|blender]   whose picture drives the wrecking ball, fireball and jewel (default bloodshot)

Reads out/<scene>_<tool>.mp4 and writes out/sound/<scene>.wav, then out/with_sound/<scene>_<tool>.mp4 for every film found.
"""

import pathlib, subprocess, sys
import numpy as np
from scipy import signal as sg
from scipy.ndimage import minimum_filter1d, uniform_filter1d

ROOT = pathlib.Path(__file__).resolve().parent.parent
REC = ROOT / "sound" / "recordings"
OUT = ROOT / "out"
SR = 48000
N = 3 * SR
rng = np.random.default_rng(4)
CACHE = {}


def recording(i):
    """A recording by its BigSoundBank number, as 48 kHz stereo floats."""
    i = str(i)
    if i not in CACHE:
        r = subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-i",
                str(REC / f"{i}.mp3"),
                "-f",
                "f32le",
                "-ac",
                "2",
                "-ar",
                str(SR),
                "-",
            ],
            capture_output=True,
            check=True,
        ).stdout
        CACHE[i] = np.frombuffer(r, "<f4").reshape(-1, 2).astype(float)
    return CACHE[i].copy()


def onsets(x, gap=0.12, rise=9.0, floor=-42):
    """Where sounds start: (seconds, dB below the loudest)."""
    m = np.abs(x).max(1)
    h = 240
    n = len(m) // h
    e = 20 * np.log10(np.sqrt((m[: n * h].reshape(n, h) ** 2).mean(1)) + 1e-6)
    pk = e.max()
    out = []
    for k in range(4, n - 2):
        if (
            e[k] > pk + floor
            and e[k] - e[max(0, k - 6) : k - 1].mean() > rise
            and (not out or k * h / SR - out[-1][0] > gap)
        ):
            out.append((round(k * h / SR, 3), round(float(e[k : k + 8].max() - pk), 1)))
    return out


def tape_speed(x, r):
    """Play r times as fast (pitch and length move together, like tape)."""
    n = int(len(x) / r)
    p = np.arange(n) * r
    return np.stack([np.interp(p, np.arange(len(x)), x[:, c]) for c in (0, 1)], 1)


def take(i, a, d, r=1.0, fi=0.003, fo=0.06):
    """From a recording: start a, length d after the speed change r, fades in and out."""
    x = recording(i)[int(a * SR) : int((a + d * max(r, 0.01)) * SR) + 1]
    x = tape_speed(x, r) if r != 1 else x
    n = len(x)
    e = np.ones(n)
    a_ = min(int(fi * SR), n // 2)
    b_ = min(int(fo * SR), n // 2)
    if a_:
        e[:a_] = np.linspace(0, 1, a_) ** 0.7
    if b_:
        e[-b_:] *= np.linspace(1, 0, b_) ** 1.5
    return x * e[:, None]


def peak_level(x, db=0):
    """Scale to a peak level in dB."""
    return x / (np.abs(x).max() + 1e-9) * 10 ** (db / 20)


def rms_level(x, db):
    """Scale to an RMS level in dB."""
    return x / (np.sqrt((x**2).mean()) + 1e-9) * 10 ** (db / 20)


def band_filter(x, kind, f, o=2):
    return sg.sosfilt(sg.butter(o, f, kind, fs=SR, output="sos"), x, axis=0)


def pan(x, p):
    """-1 is left, 1 is right."""
    m = x.mean(1)
    a = (np.clip(p, -1, 1) + 1) * np.pi / 4
    w = 0.35
    g = np.stack([m * np.cos(a), m * np.sin(a)], 1) * 1.414
    return g * (1 - w) + x * w


class Mix:
    """A stereo bus with one reverb send."""

    def __init__(s):
        s.b = np.zeros((N + 4 * SR, 2))
        s.w = np.zeros((N + 4 * SR, 2))

    def put(s, x, t, db=0, p=None, wet=0.15):
        if p is not None:
            x = pan(x, p)
        i = int(round(t * SR))
        x = x * 10 ** (db / 20)
        if i < 0:
            x = x[-i:]
            i = 0
        n = min(len(x), len(s.b) - i)
        if n > 0:
            s.b[i : i + n] += x[:n]
            s.w[i : i + n] += x[:n] * wet

    def done(s, room=0.9, bright=5000, lufs=-16, fade=0.12):
        n = int(room * 1.6 * SR)
        ir = rng.standard_normal((n, 2)) * np.exp(-6.9 * np.arange(n) / SR / room)[:, None]
        ir[: int(0.011 * SR)] = 0
        ir = band_filter(ir, "lowpass", bright)
        ir /= np.sqrt((ir**2).sum(0))
        y = s.b + np.stack([sg.fftconvolve(s.w[:, c], ir[:, c])[: len(s.b)] for c in (0, 1)], 1) * 1.0
        y = band_filter(y, "highpass", 26)[:N]
        k = int(fade * SR)
        y[-k:] *= np.cos(np.linspace(0, np.pi / 2, k))[:, None]
        y[:96] *= np.linspace(0, 1, 96)[:, None]
        for _ in range(3):
            y *= 10 ** ((lufs - loudness(y)) / 20)
            y = limit(y)
        return y


def limit(y, c=0.84):
    """Look-ahead peak limiter."""
    a = np.abs(y).max(1)
    from_ = np.minimum(1, c / np.maximum(a, 1e-9))
    w = int(0.004 * SR)
    g = uniform_filter1d(minimum_filter1d(from_, 2 * w + 1), 2 * w + 1)
    return np.clip(y * g[:, None], -c, c)


def loudness(y):
    """Integrated loudness in LUFS, measured by ffmpeg."""
    p = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-f",
            "f32le",
            "-ar",
            str(SR),
            "-ac",
            "2",
            "-i",
            "-",
            "-af",
            "ebur128",
            "-f",
            "null",
            "-",
        ],
        input=y.astype("<f4").tobytes(),
        capture_output=True,
    ).stderr.decode()
    return float(p.split("I:")[-1].split("LUFS")[0])


def save(n, y):
    (OUT / "sound").mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-f",
            "f32le",
            "-ar",
            str(SR),
            "-ac",
            "2",
            "-i",
            "-",
            "-c:a",
            "pcm_s24le",
            str(OUT / "sound" / f"{n}.wav"),
        ],
        input=y.astype("<f4").tobytes(),
        check=True,
    )
    print(n, "LUFS", loudness(y), "peak dB", round(20 * np.log10(np.abs(y).max()), 1), flush=True)


def video_frames(f, w=96, h=54):
    """A small RGB copy of a film, 0 to 1."""
    r = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(OUT / f"{f}.mp4"),
            "-vf",
            f"scale={w}:{h}:flags=area",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-",
        ],
        capture_output=True,
    ).stdout
    return np.frombuffer(r, "u1").reshape(-1, h, w, 3) / 255.0


def curve(ts, vs):
    """A gain curve through points in time."""
    return np.interp(np.arange(N) / SR, ts, vs)[:, None]


def bed(i, a, r=1.0):
    """Three seconds of a steady sound."""
    return take(i, a, 3.05, r, 0.02, 0.02)[:N]


def black_hole():
    """No sound travels in space: this one is pure cinema."""
    m = Mix()
    near = curve([0, 3], [0.35, 1.0])
    a = band_filter(
        tape_speed(recording(1714)[20 * SR : 20 * SR + int(3.2 * SR * 0.42)], 0.42)[:N], "lowpass", 260
    )
    b = band_filter(
        tape_speed(recording(3183)[int(7.4 * SR) : int(7.4 * SR + 3.2 * SR * 0.45)], 0.45)[:N], "lowpass", 110
    )
    c = band_filter(
        tape_speed(recording(1109)[12 * SR : 12 * SR + int(3.2 * SR * 0.16)], 0.16)[:N], "lowpass", 400
    )
    d = band_filter(
        tape_speed(recording(1715)[17 * SR : 17 * SR + int(3.2 * SR * 0.8)], 0.8)[:N], "bandpass", (500, 2600)
    )
    t = np.arange(N) / SR
    orbit = np.stack(
        [0.72 + 0.28 * np.sin(2 * np.pi * 0.55 * t), 0.72 - 0.28 * np.sin(2 * np.pi * 0.55 * t)], 1
    )
    m.put(rms_level(a, -20) * near * orbit, 0, 2, wet=0.3)
    m.put(rms_level(b, -20) * near**1.4, 0, -1, wet=0.1)
    m.put(rms_level(c, -26) * near, 0, 7, wet=0.5)
    m.put(rms_level(d, -34) * near**2 * orbit[:, ::-1], 0, 9, wet=0.5)
    m.put(rms_level(band_filter(b, "bandpass", (90, 400)), -26) * near, 0, 2, wet=0.3)
    save("s1_blackhole", m.done(2.6, 2200, -19, 0.35))


FONT = {
    "L": "10000 10000 10000 10000 10000 10000 11111",
    "I": "11111 00100 00100 00100 00100 00100 11111",
    "F": "11111 10000 10000 11110 10000 10000 10000",
    "E": "11111 10000 10000 11110 10000 10000 11111",
}


def grains(i, lo=-14, d=0.16):
    """Every separate hit in a recording, louder than lo dB below its peak."""
    x = recording(i)
    return [peak_level(take(i, max(0, t - 0.006), d, 1, 0.002, d * 0.6)) for t, p in onsets(x) if p > lo]


def game_of_life():
    """The same game again, so each birth can click where it happens."""
    m = Mix()
    a = np.zeros((54, 96), bool)
    for k, ch in enumerate("LIFE"):
        for r, row in enumerate(FONT[ch].split()):
            for c, bit in enumerate(row):
                if bit == "1":
                    a[16 + r * 3 : 19 + r * 3, 12 + k * 19 + c * 3 : 15 + k * 19 + c * 3] = 1
    tick = grains(1969, -3, 0.09) + grains(1488, -3, 0.09)
    lego = grains(1274, -16, 0.12)
    low = [band_filter(peak_level(take(i, 0.04, 0.10, 1, 0.002, 0.08)), "highpass", 90) for i in (3061, 3062)]
    for col in range(12, 84, 2):
        if a[:, col].any():
            t = 0.05 + (col + 0.5) / 96 * 0.22
            m.put(
                tape_speed(tick[rng.integers(len(tick))], 0.62 + 0.25 * rng.random()),
                t + rng.random() * 0.008,
                -9,
                (col - 48) / 55,
                0.25,
            )
    m.put(tape_speed(low[0], 0.55), 0.30, -7, 0, 0.3)
    for g in range(24):
        n = sum(np.roll(np.roll(a, i, 0), j, 1).astype(int) for i in (-1, 0, 1) for j in (-1, 0, 1)) - a
        b = (n == 3) | (a & (n == 2))
        born = np.argwhere(b & ~a)
        dead = (a & ~b).sum()
        a = b
        t = 0.5 + 0.1 * g
        for y, x in born[rng.permutation(len(born))[: min(13, 3 + len(born) // 14)]]:
            s = lego if rng.random() < 0.55 else tick
            m.put(
                tape_speed(s[rng.integers(len(s))], 0.7 + 0.7 * rng.random()),
                t + 0.045 * rng.random(),
                -11 + 6 * rng.random() * (0.5 + g / 40),
                (x - 48) / 50,
                0.22,
            )
        m.put(tape_speed(low[g % 2], 0.62 + 0.05 * (g % 3)), t, -17 if g else -6, 0.25 * (-1) ** g, 0.25)
        m.put(
            band_filter(tape_speed(low[0], 0.7), "lowpass", 900), t + 0.04, -24 + min(4, dead / 90), None, 0.2
        )
    w = peak_level(take(1798, 0, 0.5, 0.32, 0.2, 0.5))
    m.put(band_filter(w, "lowpass", 900), 1.0, -13, 0, 0.4)
    hum = band_filter(
        tape_speed(recording(1109)[10 * SR : 10 * SR + int(3.2 * SR * 0.25)], 0.25)[:N], "lowpass", 700
    )
    m.put(
        rms_level(band_filter(hum, "highpass", 110), -44) * curve([0, 0.5, 3], [0.3, 0.7, 1]), 0, 0, wet=0.3
    )
    save("s2_life", m.done(0.7, 5500, -17))


def wrecking_ball(tool):
    """Every hard change of velocity in the simulation becomes a stone hit."""
    P = np.array(
        [[float(v) for v in l.split()[1:]] for l in open(ROOT / "sound" / "motion" / f"s3_{tool}.txt")]
    ).reshape(91, -1, 3)
    V = np.diff(P, axis=0) * 30
    A = np.diff(V, axis=0)
    A[..., 1] += 9.81 / 30
    J = np.linalg.norm(A, axis=2)
    m = Mix()
    k = int(np.argmax(J[:45, 1:].max(1) > 2.5))
    hit = (k + 1) / 30
    st = [g for i, lo in ((1022, -16), (1635, -14), (1634, -14), (1108, -7)) for g in grains(i, lo, 0.24)]
    big = grains("0580", -12, 0.4)
    m.put(
        band_filter(peak_level(tape_speed(take("0572", 7.35, 0.6, 1, 0.12, 0.25), 0.6)), "lowpass", 1400),
        hit - 0.5,
        -1,
        -0.25,
        0.2,
    )
    m.put(peak_level(take("1807", 0, 0.2, 0.42, 0.001, 0.25)), hit - 0.004, 4, 0, 0.25)
    m.put(peak_level(take("2342", 0.095, 1.2, 0.7, 0.001, 0.8)), hit, 0, 0, 0.2)
    m.put(tape_speed(big[0], 0.6), hit, 4, 0.05, 0.35)
    m.put(tape_speed(big[1], 0.8), hit + 0.03, 1, -0.1, 0.3)
    m.put(peak_level(take("1108", 0.16, 0.3, 0.6, 0.001, 0.2)), hit, 1, 0, 0.3)
    for n in range(26):
        m.put(
            tape_speed(st[rng.integers(len(st))], 0.55 + 0.5 * rng.random()),
            hit + 0.005 + 0.16 * rng.random() ** 1.4,
            -9 + 6 * rng.random(),
            rng.random() * 1.2 - 0.6,
            0.25,
        )
    ev = [(J[f, b], f, b) for f in range(89) for b in range(1, P.shape[1]) if J[f, b] > 1.6]
    ev.sort(reverse=True)
    used = {}
    for j, f, b in ev:
        if used.get(f, 0) >= 9:
            continue
        used[f] = used.get(f, 0) + 1
        x, y, z = P[min(f + 1, 90), b]
        u = f / 90
        d = np.linalg.norm(np.array([16.5 - 2.5 * u, 3 + 0.8 * u, 12.5 - 4 * u]) - [x, y, z])
        g = st[rng.integers(len(st))] if rng.random() < 0.86 else big[rng.integers(len(big))]
        m.put(
            tape_speed(g, 0.62 + 0.5 * rng.random()),
            (f + 1 + rng.random()) / 30,
            -20 + 5.2 * np.log2(max(j, 1.6) / 1.6) - 20 * np.log10(d / 15) + 3 * rng.random(),
            (x * 0.4 - z * 0.9) / 9,
            0.2,
        )
    mov = (np.linalg.norm(V[:, 1:], axis=2) > 0.7).sum(1)
    e = curve(np.arange(90) / 30, np.clip(mov / 90, 0, 1) ** 0.7)
    rub = bed("1635", 38.0) + bed("1634", 4.6)
    m.put(rms_level(rub, -22) * e, 0, -8, wet=0.2)
    m.put(peak_level(take("0359", 0.95, 1.3, 0.8, 0.05, 0.6)), hit + 0.05, -22, -0.1, 0.2)
    m.put(peak_level(take("0359", 1.1, 1.2, 0.7, 0.2, 0.3)), 0, -15, -0.2, 0.2)
    m.put(
        band_filter(peak_level(tape_speed(take("0572", 4.5, 0.7, 1, 0.2, 0.3), 0.55)), "lowpass", 1000),
        hit + 0.45,
        -17,
        0.5,
        0.2,
    )
    save("s3_wrecker", m.done(1.1, 4200, -15, 0.25))


def fireball(tool):
    """The roar follows how much orange light is in the picture."""
    F = video_frames(f"s4_fireball_{tool}")
    q = np.clip(F[..., 0] - F[..., 2] - 0.05, 0, 1).mean((1, 2))
    e = q / np.sort(q)[-5:].mean()
    on = int(np.argmax(q > 0.004)) / 30
    m = Mix()
    ts = np.arange(len(e)) / 30
    E = curve(ts, np.clip(e, 0, 1.2) ** 0.6)
    m.put(peak_level(take("1807", 0, 0.2, 0.3, 0.001, 0.3)), on, -4, 0, 0.35)
    m.put(peak_level(take("1806", 0, 0.7, 0.5, 0.001, 0.8)), on, -5, 0, 0.3)
    m.put(band_filter(peak_level(take("3183", 7.6, 1.6, 0.8, 0.004, 1.0)), "lowpass", 420), on, -7, 0, 0.2)
    m.put(peak_level(take("1340", 0.17, 1.4, 0.8, 0.004, 0.8)), on + 0.01, -3, 0, 0.15)
    m.put(peak_level(take("1799", 0, 0.5, 0.4, 0.1, 0.5)), on - 0.02, -9, 0, 0.2)
    roar = (
        rms_level(bed("1341", 10.0, 0.9), -20)
        + rms_level(bed("1342", 40.0, 0.75), -21)
        + rms_level(band_filter(bed("0930", 12.0, 0.6), "lowpass", 1500), -27)
    )
    m.put(roar * E, 0, 3, wet=0.12)
    m.put(
        rms_level(band_filter(bed("0987", 5.0), "highpass", 500), -27)
        * curve([0, on, on + 0.5, 2, 3], [0, 0, 0.6, 1, 0.55]),
        0,
        0,
        wet=0.2,
    )
    m.put(rms_level(bed("1344", 20.0), -27) * E, 0, 0, wet=0.1)
    save("s4_fireball", m.done(1.3, 3500, -15, 0.3))


def jewel(tool):
    """A glass rings when the picture glints."""
    F = video_frames(f"s5_jewel_{tool}", 192, 108)
    y = F.max(3)
    hot = np.clip(y[:, :70, 40:150] - 0.72, 0, 1).sum((1, 2))
    d = np.diff(hot, prepend=hot[0])
    m = Mix()
    t = np.arange(N) / SR
    dings = [
        (i, a)
        for i, a in (
            ("1328", 0.028),
            ("1329", 0.038),
            ("1331", 0.022),
            ("1333", 0.028),
            ("1335", 0.033),
            ("1336", 0.028),
        )
    ]
    pk = [f for f in range(3, 86) if d[f] == d[max(0, f - 4) : f + 5].max() and d[f] > 0]
    pk = sorted(pk, key=lambda f: -d[f])[:9]
    for n, f in enumerate(sorted(pk)):
        i, a = dings[n % 6]
        col = np.clip(y[f, :70] - 0.7, 0, 1).sum(0)
        x = (col * np.arange(192)).sum() / (col.sum() + 1e-9) / 96 - 1
        m.put(
            band_filter(peak_level(take(i, a, 0.6, 1.25 + 0.5 * rng.random(), 0.001, 0.35)), "highpass", 900),
            f / 30,
            -12 + 4 * d[f] / d.max(),
            x * 1.6,
            0.7,
        )
    m.put(peak_level(take("1689", 0.015, 3, 0.9, 0.002, 1.5)), 0.03, -25, -0.2, 0.6)
    m.put(peak_level(take("1110", 0.09, 3, 1.0, 0.002, 1.0)), 0, -16, 0.1, 0.5)
    m.put(peak_level(take("2082", 0.0, 1.8, 0.8, 0.1, 0.6)), 0.25, -27, 0, 0.7)
    for w, ph, hz, amp in ((1.9, 0.7, 520, -12), (1.6, 1.2, 760, -15), (1.3, 1.9, 330, -13)):
        air = band_filter(bed("1714", 30 + hz / 40, 1.0), "bandpass", (hz * 0.7, hz * 1.7))
        s = np.abs(np.sin(ph + w * t))
        g = (0.12 + 0.88 * s**4)[:, None]
        m.put(
            rms_level(air, -22)
            * g
            * np.stack([0.75 + 0.4 * np.cos(ph + w * t), 0.75 - 0.4 * np.cos(ph + w * t)], 1),
            0,
            amp + 3,
            wet=0.25,
        )
    m.put(rms_level(band_filter(bed("1109", 14.0, 0.5), "lowpass", 900), -34), 0, 0, wet=0.5)
    save("s5_jewel", m.done(2.2, 8000, -19, 0.4))


def kinetic_type():
    """One sound per move, on the same clock as the animation."""
    m = Mix()
    pop = grains("0462", -3, 0.09)
    tick = grains("0810", -7, 0.05)
    knock = grains("1969", -3, 0.1)
    tom = lambda r, d=0.45: peak_level(take("2338", 0.07, d, r, 0.001, d * 0.7))
    clack = [peak_level(take(i, 0.04, 0.18, 1, 0.001, 0.12)) for i in ("3061", "3062")]

    def whoosh(i, t, r, db, p=0, lp=6000):
        x = peak_level(take(i, 0, 3, r, 0.01, 0.05))
        k = np.argmax(sg.fftconvolve(np.abs(x).mean(1), np.ones(960) / 960, "same"))
        m.put(band_filter(x, "lowpass", lp), t - k / SR, db, p, 0.15)

    for i in range(5):
        t = 0.02 + 0.045 * i + 0.10
        whoosh("1799", t - 0.03, 1.3 + 0.1 * i, -17, (i - 2) / 3)
        m.put(tom(1.25 + 0.07 * i, 0.3), t, -10, (i - 2) / 3, 0.12)
        m.put(tape_speed(knock[i % len(knock)], 0.6), t, -19, (i - 2) / 3, 0.15)
    for i in range(3):
        m.put(tape_speed(pop[i % len(pop)], 0.75 + 0.17 * i), 0.31 + 0.1 * i, 0, (i - 1) / 3, 0.2)
    whoosh("1795", 0.85, 0.85, -4)
    m.put(tom(0.62, 0.9), 0.93, -5, 0, 0.15)
    for i in range(7):
        t = 0.86 + 0.025 * i + 0.05
        m.put(tape_speed(tick[i % len(tick)], 0.9 + 0.05 * i), t, -12, (i - 3) / 4, 0.15)
        m.put(tape_speed(knock[i % len(knock)], 0.75 + 0.05 * i), t + 0.02, -15, (i - 3) / 4, 0.15)
    for i in range(13):
        m.put(
            tape_speed(tick[(i * 3) % len(tick)], 1 + 0.05 * i),
            1.0 + 0.6 * i / 12.0,
            -19,
            -0.6 + 1.2 * i / 12,
            0.1,
        )
    whoosh("1796", 1.64, 0.8, -4, -0.2)
    m.put(tom(0.7, 0.8), 1.72, -8, 0, 0.15)
    for i in range(3):
        t = 1.70 + 0.05 * i + 0.09
        m.put(tom(0.85 + 0.12 * i, 0.5), t, -3, (i - 1) / 2.2, 0.2)
        m.put(tape_speed(knock[i % len(knock)], 0.5), t, -12, (i - 1) / 2.2, 0.2)
        m.put(tape_speed(pop[i % len(pop)], 0.6), 2.09 + 0.03 * i, -13, (i - 1) / 2.2, 0.2)
    for i in range(8):
        m.put(tape_speed(clack[i % 2], 1.0 + 0.06 * i), 2.26 + 0.022 * i, -15, (i - 3.5) / 4, 0.15)
        whoosh("1801", 2.27 + 0.022 * i, 1.5, -31, (i - 3.5) / 4)
    for i in range(7):
        t = 2.34 + 0.028 * i + 0.13
        m.put(tom(1.0 + 0.06 * i, 0.35), t, -8, (i - 3) / 4, 0.12)
        m.put(tape_speed(knock[i % len(knock)], 0.65 + 0.04 * i), t, -15, (i - 3) / 4, 0.12)
    whoosh("1802", 2.62, 1.0, -14, 0.3)
    cork = peak_level(take("0211", 0.015, 0.35, 1.2, 0.001, 0.25))
    for t, db in ((2.68, 2), (2.88, -6), (2.965, -14)):
        m.put(cork, t, db, 0.65, 0.25)
        m.put(tape_speed(pop[-1], 0.7), t, db - 3, 0.65, 0.25)
    save("s6_type", m.done(0.45, 6000, -15, 0.05))


def mux(scene):
    """Put the scene's sound on every film of it that exists."""
    (OUT / "with_sound").mkdir(exist_ok=True)
    for tool in ("bloodshot", "blender"):
        film = OUT / f"{scene}_{tool}.mp4"
        if film.exists():
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-v",
                    "error",
                    "-i",
                    str(film),
                    "-i",
                    str(OUT / "sound" / f"{scene}.wav"),
                    "-map",
                    "0:v",
                    "-map",
                    "1:a",
                    "-c:v",
                    "copy",
                    "-c:a",
                    "aac",
                    "-b:a",
                    "256k",
                    "-movflags",
                    "+faststart",
                    str(OUT / "with_sound" / film.name),
                ],
                check=True,
            )


def all_scenes(tool):
    black_hole()
    game_of_life()
    wrecking_ball(tool)
    fireball(tool)
    jewel(tool)
    kinetic_type()


if __name__ == "__main__":
    all_scenes(sys.argv[1] if len(sys.argv) > 1 else "bloodshot")
    for scene in ("s1_blackhole", "s2_life", "s3_wrecker", "s4_fireball", "s5_jewel", "s6_type"):
        mux(scene)
