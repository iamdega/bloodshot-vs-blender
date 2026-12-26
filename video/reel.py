"""One 4:5 comparison video: title, six stacked scenes with a render-time race, results card. One sound per scene.

python video/reel.py            full video to out/bloodshot_vs_blender.mp4
python video/reel.py 20,300     only a contact sheet of those frames, to out/reel_check.png

Needs all twelve films in out/ and the Inter font: set INTER_DIR to the folder with its .otf files.
"""

import json, os, pathlib, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1350, 30
VH = 608
TOP = 134
INTRO, END = 66, 195
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "out"
F = os.environ.get("INTER_DIR", "/usr/share/fonts/opentype/inter")
f = lambda n, s: ImageFont.truetype(os.path.join(F, n + ".otf"), s)
BG, FG, DIM, RED, ORG = (11, 12, 16), (246, 245, 241), (152, 157, 170), (255, 92, 80), (255, 158, 60)
RESULTS = json.load(open(ROOT / "results" / "results.json"))


def total(tool, key, how=sum):
    return how(x[tool][key] for x in RESULTS.values())


TITLES = [
    ("s1_blackhole", "Black hole", "Light bent by gravity, GPU shader"),
    ("s2_life", "Game of Life", "5,184 glowing cells, path traced"),
    ("s3_wrecker", "Wrecking ball", "351 bricks, rigid-body physics"),
    ("s4_fireball", "Fireball", "Fire and smoke simulation"),
    ("s5_jewel", "Glass and gold", "Diamond dispersion, metal, depth of field"),
    ("s6_type", "Kinetic type", "2D motion graphics"),
]
R = [(n, t, s, RESULTS[n]["bloodshot"]["render_s"], RESULTS[n]["blender"]["render_s"]) for n, t, s in TITLES]


def mmss(t, tenth=False):
    return (
        f"{t:.1f}s"
        if tenth
        else (f"{t:.0f}s" if round(t) < 60 else f"{int(round(t))//60}m {int(round(t))%60:02d}s")
    )


def clip(n, k):
    r = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(OUT / f"{n}_{k}.mp4"),
            "-vf",
            f"scale={W}:{VH}:flags=lanczos:in_color_matrix=bt709",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-",
        ],
        capture_output=True,
        check=True,
    ).stdout
    return np.frombuffer(r, "u1").reshape(-1, VH, W, 3)


ramp = (np.linspace(0, 1, 210) ** 1.1 * 0.86)[:, None, None]


def scrim(a):
    a = a.astype("f4")
    a[-210:] *= 1 - ramp
    return a.astype("u1")


def text(d, xy, s, ft, c, a="ls"):
    d.text(xy, s, font=ft, fill=c, anchor=a)


def lane(d, y0, name, col, T, O, p, done, tenth):
    """Name left, running clock right, race bar on the bottom edge."""
    y = y0 + VH
    win = T < O and O / T > 1.05
    text(d, (40, y - 58), name, f("InterDisplay-Bold", 50), FG)
    text(
        d,
        (W - 40, y - 54),
        mmss(T * p, tenth),
        f("InterDisplay-Bold", 72),
        FG if not done or win else (200, 203, 212),
        "rs",
    )
    d.rectangle((0, y - 14, W, y), fill=(38, 40, 48))
    d.rectangle((0, y - 14, int(W * p), y), fill=col)
    if done and win:
        s = f"{O/T:.1f}× faster"
        ft = f("Inter-Bold", 30)
        w = ft.getlength(s)
        x = 40
        yy = y - 172
        d.rounded_rectangle((x, yy, x + w + 36, yy + 54), 27, fill=col)
        text(d, (x + 18, yy + 27), s, ft, (14, 15, 19), "lm")


def scene(i):
    n, t, sub, a, b = R[i]
    A, B = clip(n, "bloodshot"), clip(n, "blender")
    tenth = i == 5
    M = max(a, b)
    tie = M / min(a, b) < 1.05
    for k in range(90):
        im = np.empty((H, W, 3), "u1")
        im[:] = BG
        im[TOP : TOP + VH] = scrim(A[k])
        im[TOP + VH :] = scrim(B[k])
        im = Image.fromarray(im)
        d = ImageDraw.Draw(im)
        text(d, (40, 68), t, f("InterDisplay-Bold", 56), FG)
        text(d, (42, 110), sub, f("Inter-Medium", 29), DIM)
        text(d, (W - 40, 66), f"{i+1}/6", f("Inter-SemiBold", 34), DIM, "rs")
        text(d, (W - 40, 110), "Render time", f("Inter-Medium", 29), DIM, "rs")
        clock = min(1, k / 52) * M
        pa, pb = min(1, clock / a), min(1, clock / b)
        lane(d, TOP, "Bloodshot", RED, a, b, pa, pa >= 1, tenth)
        lane(d, TOP + VH, "Blender", ORG, b, a, pb, pb >= 1, tenth)
        d.rectangle((0, TOP + VH - 0, W, TOP + VH + 5), fill=BG)
        if tie and k >= 52:
            s = "Too close to call"
            ft = f("Inter-Bold", 30)
            w = ft.getlength(s)
            d.rounded_rectangle((40, TOP + VH - 172, 76 + w, TOP + VH - 118), 27, fill=FG)
            text(d, (58, TOP + VH - 145), s, ft, (14, 15, 19), "lm")
        yield im


def mosaic():
    out = []
    for i, r in enumerate([R[j] for j in (0, 1, 5, 4, 2, 3)]):
        k = "bloodshot" if i % 2 == 0 else "blender"
        c = subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-ss",
                "0.9",
                "-i",
                str(OUT / f"{r[0]}_{k}.mp4"),
                "-vf",
                "scale=800:450:flags=lanczos:in_color_matrix=bt709,crop=540:450",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "rgb24",
                "-",
            ],
            capture_output=True,
            check=True,
        ).stdout
        out.append(np.frombuffer(c, "u1").reshape(-1, 450, 540, 3))
    return out


def ease(x):
    x = min(max(x, 0), 1)
    return 1 - (1 - x) ** 4


def intro():
    m = mosaic()
    yy = np.abs(np.arange(H) - H / 2) / (H / 2)
    g = np.clip(0.10 + 1.15 * (yy - 0.22), 0.10, 0.92)[:, None, None]
    for k in range(INTRO):
        im = np.empty((H, W, 3), "f4")
        for i, c in enumerate(m):
            r, q = divmod(i, 2)
            im[r * 450 : r * 450 + 450, q * 540 : q * 540 + 540] = c[min(k, len(c) - 1)]
        im = Image.fromarray((im * g).astype("u1"))
        d = ImageDraw.Draw(im)
        o = 0
        text(d, (W / 2, 602), "Bloodshot", f("InterDisplay-Black", 150), RED, "ms")
        text(d, (W / 2, 672), "vs", f("InterDisplay-Bold", 54), FG, "ms")
        text(d, (W / 2, 800), "Blender", f("InterDisplay-Black", 150), ORG, "ms")
        text(
            d,
            (W / 2, 878),
            "Same 6 scenes, same PC. Which renders faster?",
            f("Inter-SemiBold", 39),
            FG,
            "ms",
        )
        yield im


def endcard():
    sa, sb = total("bloodshot", "render_s"), total("blender", "render_s")
    ca, cb = total("bloodshot", "create_s"), total("blender", "create_s")
    va, vb = (total(t, "peak_vram_mb", max) / 1024 for t in ("bloodshot", "blender"))
    for k in range(END):
        im = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(im)
        X1, X2 = 790, W - 48
        text(d, (48, 104), "Render time", f("InterDisplay-Bold", 64), FG)
        text(d, (X1, 176), "Bloodshot", f("Inter-Bold", 38), RED, "rs")
        text(d, (X2, 176), "Blender", f("Inter-Bold", 38), ORG, "rs")
        y = 262
        for i, (n, t, s, a, b) in enumerate(R):
            if k < 3 + 4 * i:
                break
            tie = max(a, b) / min(a, b) < 1.05
            ft = lambda w: f("Inter-Bold" if w else "Inter-Regular", 42)
            q = i == 5
            text(d, (48, y), t + ("*" if i == 0 else ""), f("Inter-Medium", 40), FG)
            text(d, (X1, y), mmss(a, q), ft(a < b and not tie), RED if a < b and not tie else DIM, "rs")
            text(d, (X2, y), mmss(b, q), ft(b < a and not tie), ORG if b < a and not tie else DIM, "rs")
            d.line((48, y + 26, W - 48, y + 26), fill=(34, 36, 44), width=2)
            y += 82
        if k >= 30:
            d.rounded_rectangle((28, 732, W - 28, 852), 24, fill=(30, 32, 40))
            text(d, (48, 810), "Total", f("InterDisplay-Bold", 50), FG)
            text(d, (X1, 810), mmss(sa), f("InterDisplay-Bold", 50), (200, 203, 212), "rs")
            text(d, (X2, 810), mmss(sb), f("InterDisplay-Bold", 50), ORG, "rs")
        if k >= 42:
            text(d, (48, 934), "Time to create", f("Inter-Medium", 40), FG)
            text(d, (X1, 934), mmss(ca), f("Inter-Regular", 42), DIM, "rs")
            text(d, (X2, 934), mmss(cb), f("Inter-Bold", 42), ORG, "rs")
            d.line((48, 960, W - 48, 960), fill=(34, 36, 44), width=2)
            text(d, (48, 1016), "Peak video memory", f("Inter-Medium", 40), FG)
            text(d, (X1, 1016), f"{va:.1f} GB", f("Inter-Bold", 42), RED, "rs")
            text(d, (X2, 1016), f"{vb:.1f} GB", f("Inter-Regular", 42), DIM, "rs")
        for j, l in enumerate(
            (
                "RTX 5070 Ti, 1080p at 30 fps, 3 s each, one timed run, launch to finished MP4.",
                "Not counted: 8 to 39 s per scene to compile each Bloodshot film.",
                "* Blender needs about 2 more minutes the first time, to compile the shader.",
                "Create time is an AI agent writing and testing each scene.",
                "Bloodshot’s Windows version is experimental. Sound added afterwards.",
            )
        ):
            text(d, (48, 1120 + j * 40), l, f("Inter-Regular", 25), DIM)
        yield im


def frames():
    yield from intro()
    for i in range(6):
        yield from scene(i)
    yield from endcard()


def sound():
    sys.path.insert(0, str(ROOT / "sound"))
    import mix
    from mix import Mix, peak_level, take, tape_speed, band_filter, grains, SR

    A = 0.45
    tot = (INTRO + 540 + END) / FPS
    out = np.zeros((int(tot * SR) + SR, 2))
    done0 = Mix.done
    got = []

    def ring(s, room=0.9, bright=5000, lufs=-16, fade=0.12):
        # Same mix, but the tail rings on into the next scene instead of stopping at the cut.
        N0 = mix.N
        mix.N = int(N0 + A * SR)
        y = done0(s, room, bright, lufs, A + 0.05)
        mix.N = N0
        return y

    Mix.done = ring
    mix.save = lambda n, y: got.append((n, y))
    mix.all_scenes("bloodshot")
    gain = {"s1_blackhole": 2.0, "s5_jewel": 2.0, "s2_life": 0.5}
    for i, (n, y) in enumerate(got):
        a = int((INTRO / FPS + 3 * i) * SR)
        out[a : a + len(y)] += y * 10 ** (gain.get(n, 0) / 20)
    m = Mix()
    w = peak_level(take("1795", 0, 0.9, 0.75, 0.01, 0.1))
    m.put(band_filter(w, "lowpass", 5000), 0, -12, 0, 0.3)
    m.put(peak_level(take("2342", 0.095, 1.4, 0.7, 0.001, 0.9)), 0.02, -3, 0, 0.35)
    m.put(band_filter(peak_level(take("1807", 0, 0.2, 0.4, 0.001, 0.25)), "lowpass", 900), 0.0, -6, 0, 0.3)
    r = peak_level(take("1798", 0, 0.5, 0.45, 0.3, 0.05))
    m.put(band_filter(r, "lowpass", 2500), INTRO / FPS - 0.95, -8, 0, 0.2)
    y = ring(m, 1.2, 4000, -18)[: int((INTRO / FPS + 0.3) * SR)]
    y[-SR // 4 :] *= np.linspace(1, 0, SR // 4)[:, None]
    out[: len(y)] += y
    m = Mix()
    tk = grains("0810", -7, 0.05)
    kn = grains("1969", -3, 0.1)
    m.put(peak_level(take("1110", 0.09, 3, 0.8, 0.002, 1.0)), 1.0, -12, 0, 0.5)
    for i in range(6):
        m.put(tape_speed(kn[i % len(kn)], 0.7 + 0.05 * i), (3 + 4 * i) / 30, -12, (i - 3) / 6, 0.2)
        m.put(tape_speed(tk[i % len(tk)], 1), (3 + 4 * i) / 30, -16, (i - 3) / 6, 0.1)
    m.put(peak_level(take("2338", 0.07, 1.2, 0.75, 0.001, 0.7)), 1.0, -1, 0, 0.25)
    m.put(tape_speed(kn[0], 0.6), 1.4, -12, 0, 0.2)
    y = ring(m, 1.4, 5000, -20)
    a = int((INTRO + 540) / FPS * SR)
    y = y[: len(out) - a]
    out[a : a + len(y)] += y
    out = mix.limit(out[: int(tot * SR)])
    out[-SR // 2 :] *= np.linspace(1, 0, SR // 2)[:, None]
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-f",
            "f32le",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-i",
            "-",
            "-c:a",
            "pcm_s24le",
            str(OUT / "reel.wav"),
        ],
        input=out.astype("<f4").tobytes(),
        check=True,
    )
    print("LUFS", mix.loudness(out), "len", len(out) / SR)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        want = [int(x) for x in sys.argv[1].split(",")]
        ims = [im.resize((540, 675), Image.LANCZOS) for k, im in enumerate(frames()) if k in want]
        s = Image.new("RGB", (540 * 4, 675 * ((len(ims) + 3) // 4)))
        for j, im in enumerate(ims):
            s.paste(im, (540 * (j % 4), 675 * (j // 4)))
        s.save(OUT / "reel_check.png")
        sys.exit()
    sound()
    p = subprocess.Popen(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{W}x{H}",
            "-r",
            "30",
            "-i",
            "-",
            "-i",
            str(OUT / "reel.wav"),
            "-vf",
            "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
            "-c:v",
            "libx264",
            "-profile:v",
            "high",
            "-crf",
            "15",
            "-maxrate",
            "24M",
            "-bufsize",
            "48M",
            "-preset",
            "slow",
            "-colorspace",
            "bt709",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            "-movflags",
            "+faststart",
            str(OUT / "bloodshot_vs_blender.mp4"),
        ],
        stdin=subprocess.PIPE,
    )
    for im in frames():
        p.stdin.write(im.tobytes())
    p.stdin.close()
    print("rc", p.wait())
