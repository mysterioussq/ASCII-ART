<div align="center">

# 👁️ Crimson Gaze

### A real-time, living ASCII art animation, where every character moves on its own.

![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)
![OpenCV](https://img.shields.io/badge/OpenCV-video%20processing-5C3EE8?logo=opencv&logoColor=white)
![pygame](https://img.shields.io/badge/pygame-rendering-2E8B57)
![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey)

**Created by [mysteriousq](#credits)**

</div>

---

## Overview

**Crimson Gaze** turns a short video into a colored, cinematic ASCII animation that runs live on your computer.

It is not a filter laid over a flat image. Every frame of the video is converted into thousands of text characters, and each character then gets its own motion: it drifts, floats, shimmers and reacts to waves and ripples that travel across the artwork. Floating particles at different depths and a soft glow complete the effect, so the artwork looks alive even when you zoom in on a single letter.

The default artwork is a close-up of a glowing crimson eye, rebuilt entirely out of text.

<!--
Add a screenshot or GIF of the app running, then uncomment the line below:
![Crimson Gaze preview](assets/preview.gif)
-->

## Features

- **Live video to ASCII conversion** with color, brightness-based character selection and edge-aware characters (`| / - \`) that follow outlines.
- **Per-character motion.** Every character drifts on its own path: some mostly horizontal, some mostly vertical, some circular.
- **Waves and ripples.** A smooth wave travels across the whole artwork while soft ripples expand from random points and fade away.
- **Shimmer and sparkle.** Character brightness breathes gently, and a small share of characters briefly flash in red, blue, purple or white.
- **Depth and parallax.** Three depth layers, with bright details in front and the dark background behind. Background layers move slower. The camera sways slightly and follows your mouse.
- **Floating particles** on several depth layers, with twinkling and soft edge fading.
- **Cinematic finish:** two-scale bloom, vignette, auto-levels, gamma, contrast and saturation tuning.
- **Seamless loop.** The end of the video cross-fades into the start, so there is no visible jump.
- **Adaptive performance.** If the computer cannot keep up, quality is lowered automatically.
- **Live controls** for brightness, contrast, glow, edges, character size, animation and more.
- **Drag and drop** any other video onto the window to play it.

## About the Video

The demo artwork is generated from a short looping clip:

| Property | Value |
| --- | --- |
| Subject | Close-up of a glowing red, anime-style eye with a segmented, almost mechanical iris |
| Mood | Dark, cinematic, with deep black shadows and crimson highlights |
| Details | Crimson petals drift through the frame, which become small bright characters in ASCII |
| Resolution | 1024 × 576 |
| Frame rate | 30 FPS |
| Length | about 11.3 seconds |
| Codec | H.264 (audio is ignored) |

**Why this video works well.** The scene is dark with a few bright, saturated areas. The eye is red against black, and the app maps brightness to character weight, so the eye becomes dense characters (`$ @ & M`) while shadows become sparse dots and spaces. That contrast is what gives the artwork its depth and its glow.

The app converts whatever video it is given. You can replace it with your own clip (see [Using Your Own Video](#using-your-own-video)). Dark scenes with strong colored highlights give the best results.

> **Note:** The demo video is a third-party clip. All rights belong to its original creator, and it is not licensed under this project's terms. Replace it with your own footage if you plan to publish or redistribute your build.

## How It Works

```
Video frame
   │
   ▼
Resize to a character grid  →  smooth between frames  →  auto-levels
   │
   ▼
Gamma · contrast · brightness · saturation  →  bright areas lifted toward white
   │
   ▼
Brightness  →  character from a 70-character ramp     (" .'`^..." → "...%B@$")
Edges (Sobel)  →  | / - \ characters that follow outlines
   │
   ▼
Per-character motion: drift · wave · ripples · depth layers · camera parallax
Per-character light: shimmer · sweep · colored sparkles
   │
   ▼
Floating particles  →  bloom  →  vignette  →  window
```

1. **OpenCV** decodes the video and handles all image processing.
2. **NumPy** does the heavy math for thousands of characters at once, with no per-character Python loops.
3. **pygame** opens the window and displays each finished frame.

Each character is drawn at its own pixel position every frame. That is what lets them move independently instead of sitting on a fixed grid.

## Requirements

- **Python 3.9 or newer** (tested on 3.13)
- A video file, 70 seconds or shorter
- Python packages: `opencv-python`, `numpy`, `pygame`

## Installation

### 1. Get the project

```bash
git clone https://github.com/<your-username>/crimson-gaze.git
cd crimson-gaze
```

Or download the repository as a ZIP and extract it.

### 2. (Optional) Create a virtual environment

```bash
python -m venv .venv
```

Activate it:

```bash
# Windows (PowerShell)
.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate
```

### 3. Install the dependencies

```bash
pip install -r requirements.txt
```

Or install them directly:

```bash
pip install opencv-python numpy pygame
```

If `pip` is not recognized, use `python -m pip install ...` (or `py -m pip install ...` on Windows).

## Usage

### Run with the default video

Put your video in the same folder as `app.py` and name it `video.mp4`, then run:

```bash
python app.py
```

If `video.mp4` is missing, the app uses the first video file it finds in the folder (`.mp4`, `.mov`, `.mkv`, `.avi`, `.webm`, `.m4v`).

### Using your own video

Pick any of these:

- Rename your clip to `video.mp4` and place it next to `app.py`.
- Pass the path directly:

  ```bash
  python app.py "C:\Users\You\Videos\my_clip.mp4"
  ```

- Drag and drop a video file onto the running window.

## Controls

| Key / Input | Action |
| --- | --- |
| `Space` | Pause / resume the video |
| `R` | Restart from the beginning |
| `F11` | Toggle fullscreen |
| `Esc` or `Q` | Quit |
| `A` | Animation on / off |
| `Tab` | Cycle animation quality (0 to 2) |
| `↑` / `↓` | Brightness up / down |
| `←` / `→` | Contrast down / up |
| `G` | Glow on / off |
| `E` | Edge characters on / off |
| `+` / `-` or mouse wheel | Larger / smaller characters (zoom) |
| `H` | Show / hide the on-screen help |
| `0` | Reset settings to defaults |
| Mouse movement | Camera parallax |
| Drag and drop | Load a different video |

## Configuration

Defaults live at the top of `app.py`. The most useful ones:

| Setting | What it does |
| --- | --- |
| `OUTPUT_FPS` | Display frame rate (default `30`; try `60` on a fast PC) |
| `MAX_DURATION` | Longest video allowed, in seconds (default `70`) |
| `DEFAULTS` | Starting brightness, contrast, gamma, saturation, glow, edges and font size |
| `DRIFT` | How far individual characters wander |
| `WAVE` | Strength of the traveling wave |
| `RIPPLES`, `RIPPLE_AMP` | Number and strength of ripples |
| `SHIMMER`, `SPARK_FRACTION` | Light flicker and how many characters sparkle |
| `PARTICLE_DENSITY` | Particle amount (a higher number means fewer particles) |
| `BLOOM_STRENGTH`, `VIGNETTE` | Glow intensity and edge darkening |
| `LOOP_CROSSFADE` | Length of the cross-fade at the loop point, in seconds |

## Performance Tips

- Press `Tab` to lower the quality, or `A` to turn the animation off completely.
- Make the characters bigger with `+` or the mouse wheel. Fewer characters means less work per frame.
- Keep the window at a moderate size, or use a shorter, lower-resolution video.
- Quality is also lowered automatically if frames take too long to draw.

## Project Structure

```
crimson-gaze/
├── app.py              # The whole application
├── video.mp4           # Source video (replace with your own)
├── requirements.txt    # Python dependencies
└── README.md
```

## Troubleshooting

**`No module named 'cv2'` (or `numpy`, `pygame`)**
The packages are not installed for the Python you are using. Run `python -m pip install opencv-python numpy pygame`, and make sure your editor uses the same interpreter.

**`Video not found`**
Place the video in the same folder as `app.py`, or run `python app.py "path/to/video.mp4"`. On Windows, enable *View → Show → File name extensions* to be sure the file is not named `video.mp4.mp4`.

**The video is rejected as too long**
The default limit is 70 seconds. Use a shorter clip or raise `MAX_DURATION` in `app.py`.

**Choppy playback**
See [Performance Tips](#performance-tips).

**Window shows "Not Responding"**
This usually means the app hit an error while loading. Read the message printed in the terminal; the window now closes automatically when startup fails.

## Credits

**Created and developed by [mysteriousq](#credits).**

This edition adds the per-character animation system, wave and ripple effects, shimmer and sparkle lighting, depth layers with parallax, floating particles, bloom and vignette, the seamless loop, adaptive performance, live controls and the overall visual design of Crimson Gaze.

### Acknowledgements

The original idea of a video-to-ASCII player in Python comes from **@ogurchick.dev**, whose base player this project grew out of.

Built with [OpenCV](https://opencv.org/), [NumPy](https://numpy.org/) and [pygame](https://www.pygame.org/).

---

<div align="center">

**Crimson Gaze** · made of code by **mysteriousq** 👁️

</div>
