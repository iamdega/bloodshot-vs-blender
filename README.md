# Bloodshot vs Blender

Six 3-second scenes, each written twice: once for [Bloodshot](https://github.com/anomalyco/bloodshot)
(a code-first film studio written in Blood) and once for [Blender](https://www.blender.org) (Python).
Same design, same resolution and frame rate, same PC, timed from launch to finished MP4.

![The six scenes, Bloodshot above, Blender below](media/overview.jpg)

## Results

| Scene | Bloodshot | Blender |
|---|---|---|
| Black hole: light bent by gravity, GPU shader | **15 s** | 35 s |
| Game of Life: 5,184 glowing cells, path traced | **1 min 52 s** | 2 min 22 s |
| Wrecking ball: 351 bricks, rigid-body physics | 4 min 26 s | **1 min 43 s** |
| Fireball: fire and smoke simulation | **3 min 32 s** | 6 min 48 s |
| Glass and gold: dispersion, metal, depth of field | 8 min 07 s | **2 min 21 s** |
| Kinetic type: 2D motion graphics | 13.0 s | 12.7 s |
| **Total** | 18 min 25 s | **14 min 02 s** |
| Highest video memory use | **1.1 GB** | 3.2 GB |

Measured on Windows 11 with a GeForce RTX 5070 Ti, a Ryzen 7 7800X3D and 32 GB of memory. 1920x1080, 30 fps,
90 frames. Everything recorded, including power and memory, is in [`results/results.json`](results/results.json).

### Read this before quoting the numbers

- One timed run per film. Treat small gaps as ties.
- Bloodshot compiles each film first. That took 8 to 39 s per scene and is `compile_s`, not part of the table.
- Blender compiles the black hole's OSL shader on its first run, which took about 2 extra minutes. The table
  shows a later run, with the compiled shader cached.
- Samples per pixel match in the path-traced scenes. Denoising, colour and physics are each tool's own, so the
  pictures are close, not identical. The wall collapses in Bloodshot and holds an arch in Blender.
- Bloodshot's Windows version is experimental. There, its fire solver runs on the CPU and its Open Image
  Denoise option is not available. A Mac may give very different results.
- `create_s` is how long an AI agent took to write, test and fix each scene. It is not a human's time, and it
  leaves out shared set-up and reading documentation. The tool that went first also carried the design work,
  so the order alternated.
- Video memory is the whole card's use, so it includes the Windows desktop.

## What is here

| Folder | Contents |
|---|---|
| `bloodshot/` | The six films in Blood |
| `blender/` | The six films as Python scripts, with shared set-up in `common.py` |
| `blender/blend/` | The same scenes saved as `.blend` files |
| `sound/` | `mix.py`, the recordings it uses and the brick positions it reads |
| `video/` | `reel.py`, which makes the stacked comparison video |
| `scripts/` | PowerShell scripts to render and benchmark |
| `results/` | The measurements |

## Run it

### Blender

Made with Blender 5.3.1 and an NVIDIA card (OptiX). On any system:

```sh
blender -b --factory-startup -P blender/s5_jewel.py -- --out out                 # full film
blender -b --factory-startup -P blender/s5_jewel.py -- --out out --stills 0,30   # two frames
```

Or on Windows: `scripts\blender.ps1 s5_jewel`. Set `BLENDER` if it is installed somewhere else.

You can also open the `.blend` files. Two need a hand:

- `s2_life.blend` holds one frame. The animation is computed by `s2_life.py`, so run the script to get the film.
- `s4_fireball.blend` has no simulation data. Select the gas domain and press Bake.

### Bloodshot

Made with commit `a2abdbf479cffd4a6163338211357da1a411628d` (0.1.0). Bloodshot changes quickly, so newer
versions may need edits. On Windows:

1. Clone Bloodshot next to this folder and check out that commit.
2. Follow its [Windows set-up](https://github.com/anomalyco/bloodshot/blob/a2abdbf479cffd4a6163338211357da1a411628d/docs/setup.md) and run
   `scripts\windows-setup.ps1`.
3. Put `glslc` on your `PATH` (from the Vulkan SDK or shaderc). The black hole needs it.
4. Run `scripts\bloodshot.ps1 s5_jewel`. Set `BLOODSHOT_DIR` if the clone is somewhere else.

On macOS or Linux, copy a film into Bloodshot's `src/examples/flagship/` and use
`./scripts/bloodshot render s5_jewel`. This is untested, and `s6_type` loads a Windows font.

### Benchmark, sound and comparison video

```sh
powershell -ExecutionPolicy Bypass -File scripts\benchmark.ps1   # all 12 renders, about 35 minutes
pip install -r requirements.txt                                  # also needs ffmpeg on PATH
python sound/mix.py                                              # sound for every film in out/
python video/reel.py                                             # the comparison video
```

`benchmark.ps1` writes to `out\benchmark.jsonl`. `reel.py` reads `results/results.json`, so copy your own numbers
there to show them. `reel.py` also needs the [Inter](https://rsms.me/inter/) font: set `INTER_DIR` to the folder
with its `.otf` files.

The brick sounds follow the simulation. To export the positions again:

```sh
blender -b --factory-startup -P blender/s3_wrecker.py -- --motion sound/motion/s3_blender.txt
```

For Bloodshot, run the built film with `--set motion=true --still x.png` and keep the lines starting with `P`.

## Fonts

Fonts are not included. The kinetic type scene loads Segoe UI Black from `C:\Windows\Fonts\seguibl.ttf` in both
tools. On another system, point both files at a heavy font you have.

## Licence

Code and scenes: [MIT](LICENSE). Recordings: public domain, see [`sound/CREDITS.md`](sound/CREDITS.md).

This is an independent comparison, not made or endorsed by the Bloodshot or Blender projects.
