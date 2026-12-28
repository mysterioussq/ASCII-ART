import argparse
import math
from pathlib import Path
import sys
import time
import traceback
from types import SimpleNamespace

import cv2
import numpy as np
import pygame


RAMP = " .'`^\",:;Il!i><~+_-?][}{1)(|\\/tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@$"
APP_DIR = Path(__file__).resolve().parent
VIDEO_PATH = APP_DIR / "video.mp4"
VIDEO_EXTENSIONS = (".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v")
MAX_DURATION = 70.0
OUTPUT_FPS = 30
MIN_FPS = 1.0


DEFAULTS = {
    "brightness": 0.04,
    "contrast": 1.35,
    "gamma": 0.72,
    "saturation": 1.35,
    "glow": 0.30,
    "edges": True,
    "font_size": 10,
}
MIN_FONT_SIZE = 6
MAX_FONT_SIZE = 22
COLOR_LEVELS = 32
WHITE_LIFT = 0.7
COLOR_POP = 0.30
GLYPH_GAMMA = 0.85
SHARPEN = 0.8
TEMPORAL = 0.30
AUTO_LOW, AUTO_HIGH = 1.0, 99.0
LEVEL_SPEED = 0.15
AUTO_MIN_RANGE = 0.75
EDGE_THRESHOLD = 1.10
EDGE_BOOST = 1.35
GLOW_SIGMA = 2.5
HUD_SECONDS = 4.0
LOOP_CROSSFADE = 0.6


ANIMATE = True
SHIMMER = 0.10
SPARK_FRACTION = 0.07
DRIFT = 2.6
WAVE = 2.4
RIPPLES = 3
RIPPLE_PERIOD = 9.0
RIPPLE_SPEED = 70.0
RIPPLE_AMP = 3.6
PARTICLE_DENSITY = 2300
BLOOM_SCALE = 6
BLOOM_SIGMA = (1.1, 3.7)
BLOOM_WEIGHTS = (0.65, 0.75)
BLOOM_STRENGTH = 1.0
VIGNETTE = 0.28

QUALITY_LEVELS = ((0.25, False), (0.6, True), (1.0, True))
PALETTE = np.array(
    [[255, 70, 85], [90, 150, 255], [185, 100, 255], [255, 236, 242]],
    dtype=np.float32,
)
PALETTE_WEIGHTS = np.array([0.34, 0.22, 0.22, 0.22])

LUMA = np.array([0.299, 0.587, 0.114], dtype=np.float32)
EDGE_INDEX = np.array([RAMP.index(c) for c in "|/-\\"], dtype=np.uint8)
GLINT_INDEX = RAMP.index("+")
PARTICLE_GLYPHS = (
    np.array([RAMP.index(c) for c in ".`'"], dtype=np.uint8),
    np.array([RAMP.index(c) for c in ":;+"], dtype=np.uint8),
    np.array([RAMP.index(c) for c in "*+o"], dtype=np.uint8),
)
FONT_NAMES = "consolas,dejavusansmono,couriernew,liberationmono,monospace"


def video_info(capture):
    fps = float(capture.get(cv2.CAP_PROP_FPS))
    frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    if not np.isfinite(fps) or fps < MIN_FPS or frame_count <= 0:
        raise ValueError("Could not read the FPS or length of this video.")
    duration = frame_count / fps
    if duration > MAX_DURATION:
        raise ValueError(
            f"This video is {duration:.1f}s long. "
            f"The maximum allowed length is {MAX_DURATION:.0f} seconds."
        )
    return fps, frame_count, duration


class AsciiVideo:
    def __init__(self, path):
        pygame.init()
        pygame.display.set_caption("ASCII VIDEO")
        self.screen = pygame.display.set_mode((1200, 800), pygame.RESIZABLE)
        self.screen.fill((0, 0, 0))
        pygame.display.flip()
        pygame.event.pump()
        self.fullscreen = False
        self.windowed_size = self.screen.get_size()
        self.clock = pygame.time.Clock()
        self.reset_settings()
        self.reset_tone_state()
        self.init_anim_state()
        self.hud_font = pygame.font.SysFont(FONT_NAMES, 15, bold=True)
        pygame.event.pump()
        self.grid_surface = None
        self.last_frame = None
        self.capture = None
        self.path = None
        self.fps = 0.0
        self.frame_count = 0
        self.frame_index = 0
        self.next_frame_index = 0
        self.start_time = 0.0
        self.paused_at = 0.0
        self.running = True
        self.playing = True
        self.hud_enabled = True
        self.hud_until = time.perf_counter() + HUD_SECONDS
        self.hud_drawn = False
        self.message = ""
        self.first_frame = None
        self.frame_bytes = None
        self.set_font_size(self.font_size)
        pygame.event.pump()
        self.load_video(path)


    def reset_settings(self):
        for key, value in DEFAULTS.items():
            setattr(self, key, value)

    def reset_tone_state(self):
        self.prev_small = None
        self.level = None
        self.cells = None
        self.cells_key = None

    def init_anim_state(self):
        self.animate = ANIMATE
        self.quality = len(QUALITY_LEVELS) - 1
        self.anim_surface = None
        self.canvas = None
        self.field = None
        self.particles = None
        self.vignette = None
        self.mouse_norm = np.zeros(2, dtype=np.float32)
        self.cam_mouse = np.zeros(2, dtype=np.float32)
        self.anim_t0 = time.perf_counter()
        self.last_anim = None
        self.frame_serial = 0
        self.rendered_serial = -1
        self.last_frame = None
        self.render_ms = 0.0
        self.slow_renders = 0

    def set_font_size(self, size):
        self.font_size = int(min(MAX_FONT_SIZE, max(MIN_FONT_SIZE, size)))
        self.font = pygame.font.SysFont(FONT_NAMES, self.font_size, bold=True)
        self.cell_w = max(1, self.font.size("M")[0])
        self.cell_h = max(1, self.font.get_linesize())
        self.set_glyph_masks(self.build_glyph_masks())
        self.grid_surface = None
        self.anim_surface = None
        self.canvas = None
        self.field = None
        self.particles = None
        self.reset_tone_state()

    def tweak(self, name, delta, low, high):
        value = getattr(self, name) + delta
        setattr(self, name, round(min(high, max(low, value)), 3))
        self.show_hud()
        self.render()

    def show_hud(self):
        self.hud_until = time.perf_counter() + HUD_SECONDS


    def load_video(self, path):
        path = Path(path)
        if not path.is_file():
            raise FileNotFoundError(
                f"Video not found: {path}\n"
                f"Put your video in this folder: {APP_DIR}\n"
                "Name it video.mp4, or run:  python app.py path/to/video.mp4"
            )
        candidate = cv2.VideoCapture(str(path))
        if not candidate.isOpened():
            candidate.release()
            raise ValueError(f"Could not open the video: {path}")

        try:
            fps, frame_count, duration = video_info(candidate)
        except ValueError:
            candidate.release()
            raise

        first_ok, first_frame = candidate.read()
        candidate.set(cv2.CAP_PROP_POS_FRAMES, 0)

        if self.capture is not None:
            self.capture.release()
        self.capture = candidate
        self.first_frame = first_frame if first_ok else None
        self.path = Path(path)
        self.fps = fps
        self.frame_count = frame_count
        self.frame_index = 0
        self.next_frame_index = 0
        self.start_time = time.perf_counter()
        self.paused_at = 0.0
        self.playing = True
        self.message = f"{self.path.name}  |  {duration:.1f}s"
        self.reset_tone_state()
        self.show_hud()
        pygame.display.set_caption(f"ASCII VIDEO — {self.path.name}")
        self.draw_frame(0)

    def grid_size(self, aspect):
        width, height = self.screen.get_size()
        max_cols = max(1, width // self.cell_w)
        max_rows = max(1, height // self.cell_h)
        cols = min(
            max_cols,
            max(1, int(max_rows * self.cell_h * aspect / self.cell_w)),
        )
        rows = max(1, min(max_rows, int(cols * self.cell_w / self.cell_h / aspect)))
        return cols, rows

    def build_glyph_masks(self):
        masks = np.zeros((len(RAMP), self.cell_h, self.cell_w), dtype=np.uint8)
        for index, character in enumerate(RAMP):
            surface = self.font.render(character, True, (255, 255, 255))
            alpha = pygame.surfarray.array_alpha(surface).T
            height = min(self.cell_h, alpha.shape[0])
            width = min(self.cell_w, alpha.shape[1])
            masks[index, :height, :width] = alpha[:height, :width]
        return masks


    def frame_to_cells(self, frame, cols, rows, advance=True):
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        small = cv2.resize(rgb, (cols, rows), interpolation=cv2.INTER_AREA)
        small = small.astype(np.float32) / 255.0


        prev = self.prev_small
        if prev is not None and prev.shape == small.shape:
            small = prev * TEMPORAL + small * (1.0 - TEMPORAL) if advance else prev
        self.prev_small = small


        lum = small @ LUMA
        low, high = np.percentile(lum, (AUTO_LOW, AUTO_HIGH))
        low, high = float(low), float(high)
        high = max(high, low + AUTO_MIN_RANGE)
        if self.level is None:
            self.level = (low, high)
        elif advance:
            old_low, old_high = self.level
            self.level = (
                old_low + (low - old_low) * LEVEL_SPEED,
                old_high + (high - old_high) * LEVEL_SPEED,
            )
        low, high = self.level
        small = np.clip((small - low) / (high - low), 0.0, 1.0)


        small = np.power(small, self.gamma)
        small = np.clip(
            (small - 0.45) * self.contrast + 0.45 + self.brightness, 0.0, 1.0
        )

        hsv = cv2.cvtColor(small, cv2.COLOR_RGB2HSV)
        hsv[:, :, 1] = np.clip(hsv[:, :, 1] * self.saturation, 0.0, 1.0)
        small = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)


        channel_min = small.min(axis=2)
        channel_max = small.max(axis=2)
        neutral = 1.0 - (channel_max - channel_min)
        white_mask = np.clip((channel_min - 0.5) / 0.5, 0.0, 1.0) ** 2 * neutral
        small = np.clip(
            small + (1.0 - small) * white_mask[:, :, None] * WHITE_LIFT, 0.0, 1.0
        )


        gray = small @ LUMA
        if SHARPEN:
            blur = cv2.GaussianBlur(gray, (0, 0), 1.0)
            gray = np.clip(gray + SHARPEN * (gray - blur), 0.0, 1.0)
        indices = np.clip(
            np.rint(np.power(gray, GLYPH_GAMMA) * (len(RAMP) - 1)),
            0,
            len(RAMP) - 1,
        ).astype(np.uint8)


        boost = np.ones_like(gray)
        if self.edges:
            grad_x = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
            grad_y = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
            magnitude = np.hypot(grad_x, grad_y)
            mask = magnitude > EDGE_THRESHOLD
            angle = np.degrees(np.arctan2(grad_y, grad_x)) % 180.0
            choice = ((angle + 22.5) // 45).astype(np.int32) % 4
            indices[mask] = EDGE_INDEX[choice][mask]
            boost[mask] = EDGE_BOOST


        peak = np.maximum(small.max(axis=2, keepdims=True), 1e-3)
        pop = np.clip(gray * 4.0, 0.0, 1.0)[:, :, None] * COLOR_POP
        small = small * (1.0 - pop) + (small / peak) * pop
        small = np.clip(small * boost[:, :, None], 0.0, 1.0)

        levels = COLOR_LEVELS - 1
        colors = np.rint(small * levels) * (255.0 / levels)
        return indices, colors.astype(np.uint8)

    def build_pixels(self, indices, colors):
        rows, cols = indices.shape
        grid_width = cols * self.cell_w
        grid_height = rows * self.cell_h
        alpha = self.glyph_masks[indices].transpose(0, 2, 1, 3).reshape(
            grid_height, grid_width
        )
        rgb = cv2.resize(colors, (grid_width, grid_height), interpolation=cv2.INTER_NEAREST)
        pixels = np.empty_like(rgb)
        for channel in range(3):
            pixels[:, :, channel] = cv2.multiply(
                rgb[:, :, channel],
                alpha,
                scale=1 / 255,
                dtype=cv2.CV_8U,
            )
        if self.glow > 0:
            halo = cv2.GaussianBlur(colors, (0, 0), GLOW_SIGMA)
            halo = cv2.resize(halo, (grid_width, grid_height), interpolation=cv2.INTER_LINEAR)
            pixels = cv2.add(pixels, cv2.convertScaleAbs(halo, alpha=self.glow))
        return pixels


    def draw_frame(self, frame_index):
        if self.decode_frame(frame_index):
            self.render()

    def decode_frame(self, frame_index):
        if frame_index < self.next_frame_index or frame_index - self.next_frame_index > 30:
            self.capture.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
            self.next_frame_index = frame_index
        while self.next_frame_index < frame_index:
            success, _ = self.capture.read()
            if not success:
                return self.frame_unreadable(frame_index)
            self.next_frame_index += 1
        success, frame = self.capture.read()
        if not success:
            return self.frame_unreadable(frame_index)
        self.next_frame_index = frame_index + 1
        frame = self.loop_blend(frame, frame_index)
        self.last_frame = frame
        self.frame_serial += 1
        return True

    def frame_unreadable(self, frame_index):
        if frame_index > 0:
            self.frame_count = frame_index
        else:
            self.message = "Could not read a frame from the video"
            self.playing = False
        return False

    def loop_blend(self, frame, frame_index):
        fade = int(LOOP_CROSSFADE * self.fps)
        if fade < 2 or self.first_frame is None or self.first_frame.shape != frame.shape:
            return frame
        start = self.frame_count - fade
        if frame_index < start:
            return frame
        amount = min(1.0, (frame_index - start + 1) / fade)
        amount = amount * amount * (3.0 - 2.0 * amount)
        return cv2.addWeighted(frame, 1.0 - amount, self.first_frame, amount, 0)


    def set_glyph_masks(self, masks):
        self.glyph_masks = masks
        count, cell_h, cell_w = masks.shape
        solid = masks >= 10
        sizes = solid.reshape(count, -1).sum(axis=1).astype(np.int64)
        starts = np.cumsum(sizes) - sizes
        total = int(sizes.sum())
        flat_y = np.zeros(max(1, total), dtype=np.int32)
        flat_x = np.zeros(max(1, total), dtype=np.int32)
        flat_a = np.zeros(max(1, total), dtype=np.uint8)
        ys, xs = np.mgrid[0:cell_h, 0:cell_w]
        for index in range(count):
            keep = solid[index]
            begin, end = int(starts[index]), int(starts[index] + sizes[index])
            flat_y[begin:end] = ys[keep]
            flat_x[begin:end] = xs[keep]
            flat_a[begin:end] = masks[index][keep]
        self.gl_size, self.gl_start = sizes, starts
        self.gl_y, self.gl_x, self.gl_a = flat_y, flat_x, flat_a

    def splat(self, canvas, glyphs, x, y, color, gain):
        if glyphs.size == 0:
            return
        height, width = canvas.shape[:2]
        left = np.rint(x).astype(np.int32)
        top = np.rint(y).astype(np.int32)
        counts = self.gl_size[glyphs]
        total = int(counts.sum())
        if total == 0:
            return
        first = np.cumsum(counts) - counts
        source = np.arange(total) + np.repeat(self.gl_start[glyphs] - first, counts)
        px = np.repeat(left, counts) + self.gl_x[source]
        py = np.repeat(top, counts) + self.gl_y[source]
        weight = self.gl_a[source].astype(np.float32) * np.repeat(gain / 255.0, counts)
        values = np.clip(np.repeat(color, counts, axis=0) * weight[:, None], 0, 255).astype(np.uint8)
        if (
            left.min() < 0
            or top.min() < 0
            or left.max() + self.cell_w > width
            or top.max() + self.cell_h > height
        ):
            ok = (px >= 0) & (px < width) & (py >= 0) & (py < height)
            px, py, values = px[ok], py[ok], values[ok]
            if px.size == 0:
                return
        flat = canvas.reshape(-1, 3)
        target = py * width + px
        flat[target] = np.maximum(flat[target], values)

    def ensure_field(self, rows, cols):
        key = (rows, cols, self.cell_w, self.cell_h)
        if self.field is not None and self.field.key == key:
            return self.field
        rng = np.random.default_rng(20260607)
        shape = (rows, cols)
        r = rng.random((14,) + shape).astype(np.float32)
        tau = np.float32(2.0 * np.pi)
        col_x = (np.arange(cols, dtype=np.float32) * self.cell_w)[None, :]
        row_y = (np.arange(rows, dtype=np.float32) * self.cell_h)[:, None]
        field = SimpleNamespace(key=key)
        field.x0 = np.broadcast_to(col_x, shape).copy()
        field.y0 = np.broadcast_to(row_y, shape).copy()
        field.px = field.x0 + self.cell_w * 0.5
        field.py = field.y0 + self.cell_h * 0.5
        horizontal = r[0] < 0.5
        vertical = (r[0] >= 0.5) & (r[0] < 0.85)
        field.ax = np.where(horizontal, 1.0, np.where(vertical, 0.3, 0.75)).astype(np.float32)
        field.ay = np.where(horizontal, 0.3, np.where(vertical, 1.0, 0.75)).astype(np.float32)
        field.w1, field.p1 = 0.6 + r[1], tau * r[2]
        field.w2, field.p2 = 0.6 + r[3], tau * r[4]
        field.rdepth = r[5]
        field.wt1, field.q1 = 0.8 + 1.4 * r[6], tau * r[7]
        field.wt2, field.q2 = 0.5 + r[8], tau * r[9]
        field.spark_mask = (r[10] < SPARK_FRACTION).astype(np.float32)
        field.sw, field.sq = 0.45 + 0.9 * r[11], tau * r[12]
        edges = np.cumsum(PALETTE_WEIGHTS)
        choice = np.minimum(np.searchsorted(edges, r[13]), len(PALETTE) - 1)
        field.accent = PALETTE[choice]
        field.depth = None
        self.field = field
        return field

    @staticmethod
    def hash01(n, salt):
        x = math.sin(n * 127.1 + salt * 311.7) * 43758.5453
        return x - math.floor(x)

    def cell_motion(self, F, t, depth):
        scale = self.cell_h / 12.0
        px, py = F.px, F.py
        far = np.clip(1.0 - 2.0 * depth, 0.0, 1.0)
        near = np.clip(2.0 * depth - 1.0, 0.0, 1.0)
        mid = 1.0 - far - near

        dx = np.zeros_like(px)
        dy = np.zeros_like(px)

        for layer_t, weight in ((t * 0.45, far), (t * 0.70, mid), (t * 1.00, near)):
            flow_x = np.sin(py * 0.011 + layer_t * 0.55 + 1.3 * np.sin(px * 0.006 + layer_t * 0.21))
            flow_y = np.sin(px * 0.009 - layer_t * 0.43 + 1.7 * np.sin(py * 0.007 - layer_t * 0.17))
            own_x = np.sin(layer_t * F.w1 + F.p1)
            own_y = np.sin(layer_t * F.w2 + F.p2)
            dx += weight * (flow_x * F.ax * 0.75 + own_x * 0.35)
            dy += weight * (flow_y * F.ay * 0.75 + own_y * 0.35)
        amplitude = DRIFT * scale * (0.35 + 0.65 * depth)
        dx *= amplitude
        dy *= amplitude


        reach = 0.55 + 0.45 * depth
        dy += WAVE * scale * reach * (
            np.sin(px * 0.020 + t * 1.15) + 0.6 * np.sin(px * 0.007 - py * 0.006 - t * 0.55)
        )
        dx += 0.45 * WAVE * scale * reach * np.sin(py * 0.028 - t * 0.85)


        ring = np.zeros_like(px)
        grid_w = self.cols_now * self.cell_w
        grid_h = self.rows_now * self.cell_h
        for k in range(RIPPLES):
            clock = t + k * RIPPLE_PERIOD / RIPPLES
            cycle = math.floor(clock / RIPPLE_PERIOD)
            age = clock - cycle * RIPPLE_PERIOD
            cx = (0.1 + 0.8 * self.hash01(cycle * RIPPLES + k, 11.0)) * grid_w
            cy = (0.15 + 0.7 * self.hash01(cycle * RIPPLES + k, 23.0)) * grid_h
            life = math.sin(math.pi * age / RIPPLE_PERIOD) ** 1.5
            radius = age * RIPPLE_SPEED
            rel_x, rel_y = px - cx, py - cy
            dist = np.sqrt(rel_x * rel_x + rel_y * rel_y) + 1e-3
            envelope = np.exp(-((dist - radius) / (26.0 * scale + 8.0)) ** 2) * life
            push = RIPPLE_AMP * scale * envelope
            dx += push * rel_x / dist
            dy += push * rel_y / dist
            ring += envelope


        cam_x = 4.5 * math.sin(t * 0.23) + 2.5 * math.sin(t * 0.11 + 1.0) + 9.0 * float(self.cam_mouse[0])
        cam_y = 2.5 * math.sin(t * 0.19 + 2.0) + 1.5 * math.sin(t * 0.07) + 6.0 * float(self.cam_mouse[1])
        parallax = 0.2 + 0.8 * depth
        dx += cam_x * scale * parallax
        dy += cam_y * scale * parallax
        return dx, dy, ring


    def ensure_particles(self, width, height):
        total = max(40, int(width * height / PARTICLE_DENSITY))
        key = (width, height)
        if self.particles is not None and self.particles.key == key:
            return self.particles
        rng = np.random.default_rng(777)
        tau = 2.0 * np.pi
        p = SimpleNamespace(key=key, total=total)
        p.z = np.sort(rng.random(total).astype(np.float32) ** 1.3)
        rng.shuffle(p.z)
        p.x = rng.random(total).astype(np.float32) * width
        p.y = rng.random(total).astype(np.float32) * height
        p.horizontal = rng.random(total) < 0.55
        p.sign = np.where(rng.random(total) < 0.5, -1.0, 1.0).astype(np.float32)
        p.speed = (0.6 + 0.8 * rng.random(total)).astype(np.float32)
        p.phase = (tau * rng.random(total)).astype(np.float32)
        p.twinkle = (0.5 + 1.5 * rng.random(total)).astype(np.float32)
        choice = np.minimum(np.searchsorted(np.cumsum(PALETTE_WEIGHTS), rng.random(total)), len(PALETTE) - 1)
        p.color = PALETTE[choice]
        band = np.digitize(p.z, (0.38, 0.72))
        glyphs = np.zeros(total, dtype=np.uint8)
        for level, options in enumerate(PARTICLE_GLYPHS):
            pick = rng.integers(0, len(options), total)
            glyphs = np.where(band == level, options[pick], glyphs).astype(np.uint8)
        p.glyph = glyphs
        self.particles = p
        return p

    def particle_layer(self, width, height, t, dt, scale_count):
        p = self.ensure_particles(width, height)
        count = max(1, int(p.total * scale_count))
        sl = slice(0, count)
        z = p.z[sl]
        speed = (5.0 + 17.0 * z) * p.speed[sl]
        sway_x = np.sin(t * 0.6 + p.phase[sl])
        sway_y = np.cos(t * 0.5 + p.phase[sl])
        horizontal = p.horizontal[sl]
        vx = np.where(horizontal, p.sign[sl] * speed, 0.25 * speed * sway_x)
        vy = np.where(horizontal, 0.2 * speed * sway_y, p.sign[sl] * 0.7 * speed)
        margin = 40.0
        p.x[sl] = (p.x[sl] + vx * dt + margin) % (width + 2 * margin) - margin
        p.y[sl] = (p.y[sl] + vy * dt + margin) % (height + 2 * margin) - margin

        cam_x = 4.5 * math.sin(t * 0.23) + 9.0 * float(self.cam_mouse[0])
        cam_y = 2.5 * math.sin(t * 0.19 + 2.0) + 6.0 * float(self.cam_mouse[1])
        shift = 0.2 + 0.8 * z
        x = p.x[sl] + cam_x * shift + 3.0 * np.sin(p.y[sl] * 0.015 + t * 0.9) * (0.4 + 0.6 * z)
        y = p.y[sl] + cam_y * shift + 3.0 * np.sin(p.x[sl] * 0.012 + t * 1.1) * (0.4 + 0.6 * z)

        edge = np.minimum(np.minimum(x, width - x), np.minimum(y, height - y))
        edge_fade = np.clip(edge / 80.0, 0.0, 1.0)
        twinkle = 0.55 + 0.45 * np.sin(t * p.twinkle[sl] + p.phase[sl])
        gain = (0.30 + 0.70 * z) * twinkle * edge_fade
        return p.glyph[sl], x, y, p.color[sl], gain.astype(np.float32)


    def compose_animated(self, indices, colors, t, dt):
        rows, cols = indices.shape
        self.rows_now, self.cols_now = rows, cols
        cw, ch = self.cell_w, self.cell_h
        width, height = self.screen.get_size()
        offset_x = (width - cols * cw) // 2
        offset_y = (height - rows * ch) // 2
        F = self.ensure_field(rows, cols)


        color_f = colors.astype(np.float32)
        lum = (color_f @ LUMA) / 255.0
        target = np.clip(lum * 1.4 + 0.35 * (F.rdepth - 0.5) + 0.1, 0.0, 1.0)
        if F.depth is None:
            F.depth = target.copy()
        else:
            F.depth += (target - F.depth) * (1.0 - math.exp(-dt * 1.5))
        depth = F.depth

        if dt > 0:
            self.cam_mouse += (self.mouse_norm - self.cam_mouse) * (1.0 - math.exp(-dt * 3.0))
        dx, dy, ring = self.cell_motion(F, t, depth)


        twinkle = 1.0 + SHIMMER * (
            0.6 * np.sin(t * F.wt1 + F.q1) + 0.4 * np.sin(t * F.wt2 + F.q2)
        )
        sweep = 0.16 * np.maximum(0.0, np.sin(F.px * 0.010 - F.py * 0.005 - t * 1.1)) ** 6
        spark = F.spark_mask * np.maximum(0.0, np.sin(t * F.sw + F.sq)) ** 12
        gain = twinkle + sweep + 0.5 * ring + 1.1 * spark
        mix = np.clip(spark * 0.6, 0.0, 0.6)[:, :, None]
        tinted = color_f * (1.0 - mix) + F.accent * mix * 0.9

        glyphs = indices.copy()
        glint = spark > 0.25
        if glint.any():
            glyphs[glint] = np.maximum(glyphs[glint], GLINT_INDEX)
        active = (glyphs > 0) & (tinted.max(axis=2) > 8.0)

        canvas = self.canvas
        if canvas is None or canvas.shape[:2] != (height, width):
            canvas = self.canvas = np.zeros((height, width, 3), dtype=np.uint8)
        else:
            canvas.fill(0)

        self.splat(
            canvas,
            glyphs[active],
            (F.x0 + offset_x + dx)[active],
            (F.y0 + offset_y + dy)[active],
            tinted[active],
            gain[active],
        )

        particle_share, bloom_on = QUALITY_LEVELS[self.quality]
        if particle_share > 0:
            g, x, y, c, w = self.particle_layer(width, height, t, dt, particle_share)
            self.splat(canvas, g, x, y, c, w)

        if bloom_on and self.glow > 0:
            small = cv2.resize(
                canvas,
                (max(1, width // BLOOM_SCALE), max(1, height // BLOOM_SCALE)),
                interpolation=cv2.INTER_AREA,
            )
            halo = cv2.addWeighted(
                cv2.GaussianBlur(small, (0, 0), BLOOM_SIGMA[0]), BLOOM_WEIGHTS[0],
                cv2.GaussianBlur(small, (0, 0), BLOOM_SIGMA[1]), BLOOM_WEIGHTS[1], 0,
            )
            bloom = cv2.resize(halo, (width, height), interpolation=cv2.INTER_LINEAR)
            canvas = cv2.addWeighted(canvas, 1.0, bloom, BLOOM_STRENGTH * self.glow / 0.3, 0)

        if VIGNETTE > 0:
            if self.vignette is None or self.vignette.shape[:2] != (height, width):
                yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
                rx = (xx - width / 2) / (width / 2)
                ry = (yy - height / 2) / (height / 2)
                fall = np.clip(np.sqrt(rx * rx + ry * ry) / 1.35, 0.0, 1.0) ** 2
                shade = (1.0 - VIGNETTE * fall) * 255.0
                self.vignette = np.repeat(shade[:, :, None], 3, axis=2).astype(np.uint8)
            canvas = cv2.multiply(canvas, self.vignette, scale=1 / 255)
        return canvas


    def cells_for(self, cols, rows):
        key = (cols, rows, self.brightness, self.contrast, self.gamma,
               self.saturation, self.edges)
        new_frame = self.rendered_serial != self.frame_serial
        if self.cells is None or new_frame or self.cells_key != key:
            self.cells = self.frame_to_cells(self.last_frame, cols, rows, advance=new_frame)
            self.cells_key = key
            self.rendered_serial = self.frame_serial
        return self.cells

    def anim_time(self):
        now = time.perf_counter()
        dt = 0.0 if self.last_anim is None else min(0.1, now - self.last_anim)
        self.last_anim = now
        return now - self.anim_t0, dt

    def render(self):
        if self.last_frame is None:
            return
        started = time.perf_counter()
        height, width = self.last_frame.shape[:2]
        cols, rows = self.grid_size(width / height)
        indices, colors = self.cells_for(cols, rows)

        if self.animate:
            t, dt = self.anim_time()
            canvas = self.compose_animated(indices, colors, t, dt)
            screen_w, screen_h = self.screen.get_size()
            self.frame_bytes = np.ascontiguousarray(canvas).tobytes()
            surface = pygame.image.frombuffer(self.frame_bytes, (screen_w, screen_h), "RGB")
            self.screen.blit(surface, (0, 0))
        else:
            pixels = self.build_pixels(indices, colors)
            grid_height, grid_width = pixels.shape[:2]
            screen_width, screen_height = self.screen.get_size()
            offset_x = (screen_width - grid_width) // 2
            offset_y = (screen_height - grid_height) // 2
            if self.grid_surface is None or self.grid_surface.get_size() != (grid_width, grid_height):
                self.grid_surface = pygame.Surface((grid_width, grid_height))
            pygame.surfarray.blit_array(self.grid_surface, pixels.transpose(1, 0, 2))
            self.screen.fill((0, 0, 0))
            self.screen.blit(self.grid_surface, (offset_x, offset_y))
        self.draw_hud()
        pygame.display.flip()
        self.watch_speed((time.perf_counter() - started) * 1000.0)

    def watch_speed(self, ms):
        self.render_ms += (ms - self.render_ms) * 0.1
        if self.animate and self.render_ms > 38.0 and self.quality > 0:
            self.slow_renders += 1
            if self.slow_renders > 90:
                self.quality -= 1
                self.slow_renders = 0
                self.render_ms = 0.0
                self.message = f"{self.path.name if self.path else ''}  |  quality lowered to {self.quality}"
                self.show_hud()
        else:
            self.slow_renders = 0

    def draw_hud(self):
        self.hud_drawn = self.hud_enabled and time.perf_counter() < self.hud_until
        if not self.hud_drawn:
            return
        lines = [
            self.message,
            f"brightness {self.brightness:+.2f} [Up/Down]   contrast {self.contrast:.2f} [Left/Right]   "
            f"gamma {self.gamma:.2f}   glow {'on' if self.glow > 0 else 'off'} [G]   "
            f"edges {'on' if self.edges else 'off'} [E]   size {self.font_size} [+/-]",
            f"animation {'on' if self.animate else 'off'} [A]   quality {self.quality} [Tab]   "
            "mouse wheel: zoom   mouse: parallax",
            "Space: pause   R: restart   F11: fullscreen   0: reset   H: hide help   Esc: quit",
        ]
        y = 8
        for line in lines:
            shadow = self.hud_font.render(line, True, (0, 0, 0))
            text = self.hud_font.render(line, True, (235, 235, 235))
            self.screen.blit(shadow, (11, y + 2))
            self.screen.blit(text, (10, y))
            y += text.get_height() + 2


    def toggle_pause(self):
        if self.playing:
            self.playing = False
            self.paused_at = time.perf_counter()
        else:
            self.start_time += time.perf_counter() - self.paused_at
            self.playing = True

    def restart(self):
        self.start_time = time.perf_counter()
        self.frame_index = 0
        self.playing = True
        self.draw_frame(0)

    def toggle_fullscreen(self):
        if self.fullscreen:
            self.screen = pygame.display.set_mode(self.windowed_size, pygame.RESIZABLE)
            self.fullscreen = False
        else:
            self.windowed_size = self.screen.get_size()
            self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
            self.fullscreen = True
        self.grid_surface = None
        self.render()

    def handle_key(self, event):
        key = event.key
        char = event.unicode
        if key in (pygame.K_ESCAPE, pygame.K_q):
            self.running = False
        elif key == pygame.K_F11:
            self.toggle_fullscreen()
        elif key == pygame.K_SPACE:
            self.toggle_pause()
        elif key == pygame.K_r:
            self.restart()
        elif key == pygame.K_UP:
            self.tweak("brightness", 0.02, -0.5, 0.5)
        elif key == pygame.K_DOWN:
            self.tweak("brightness", -0.02, -0.5, 0.5)
        elif key == pygame.K_RIGHT:
            self.tweak("contrast", 0.05, 0.5, 2.5)
        elif key == pygame.K_LEFT:
            self.tweak("contrast", -0.05, 0.5, 2.5)
        elif key == pygame.K_g:
            self.glow = 0.0 if self.glow > 0 else DEFAULTS["glow"]
            self.show_hud()
            self.render()
        elif key == pygame.K_e:
            self.edges = not self.edges
            self.show_hud()
            self.render()
        elif key == pygame.K_a:
            self.animate = not self.animate
            self.show_hud()
            self.render()
        elif key == pygame.K_TAB:
            self.quality = (self.quality + 1) % len(QUALITY_LEVELS)
            self.slow_renders = 0
            self.show_hud()
            self.render()
        elif key == pygame.K_h:
            self.hud_enabled = not self.hud_enabled
            self.show_hud()
            self.render()
        elif key == pygame.K_0:
            self.reset_settings()
            self.set_font_size(self.font_size)
            self.show_hud()
            self.render()
        elif char in ("+", "=") or key == pygame.K_KP_PLUS:
            self.set_font_size(self.font_size + 1)
            self.show_hud()
            self.render()
        elif char == "-" or key == pygame.K_KP_MINUS:
            self.set_font_size(self.font_size - 1)
            self.show_hud()
            self.render()

    def run(self):
        try:
            while self.running:
                need_render = False
                for event in pygame.event.get():
                    if event.type == pygame.QUIT:
                        self.running = False
                    elif event.type == pygame.KEYDOWN:
                        self.handle_key(event)
                    elif event.type == pygame.MOUSEWHEEL:
                        self.set_font_size(self.font_size + (1 if event.y > 0 else -1))
                        self.show_hud()
                        need_render = True
                    elif event.type == pygame.VIDEORESIZE:
                        if not self.fullscreen:
                            self.screen = pygame.display.get_surface()
                            self.grid_surface = None
                            need_render = True
                    elif event.type == pygame.DROPFILE:
                        try:
                            self.load_video(event.file)
                        except (OSError, ValueError) as error:
                            print(f"Error: {error}", file=sys.stderr)

                if not self.running:
                    break

                if self.playing:
                    target_frame = int((time.perf_counter() - self.start_time) * self.fps)
                    if target_frame >= self.frame_count:
                        self.restart()
                    elif target_frame != self.frame_index:
                        self.frame_index = target_frame
                        if self.decode_frame(target_frame):
                            need_render = True

                hud_visible = self.hud_enabled and time.perf_counter() < self.hud_until
                if hud_visible != self.hud_drawn:
                    need_render = True

                if self.animate:

                    width, height = self.screen.get_size()
                    mouse_x, mouse_y = pygame.mouse.get_pos()
                    self.mouse_norm[0] = (mouse_x / max(1, width) - 0.5) * 2.0
                    self.mouse_norm[1] = (mouse_y / max(1, height) - 0.5) * 2.0
                    need_render = True

                if need_render:
                    self.render()

                self.clock.tick(OUTPUT_FPS)
        finally:
            if self.capture is not None:
                self.capture.release()
            pygame.quit()


def find_video():
    if VIDEO_PATH.is_file():
        return VIDEO_PATH
    for candidate in sorted(APP_DIR.iterdir()):
        if candidate.is_file() and candidate.suffix.lower() in VIDEO_EXTENSIONS:
            return candidate
    return VIDEO_PATH


def get_video_path(argument):
    if argument:
        return Path(argument)
    return find_video()


def close_window():
    try:
        pygame.quit()
    except Exception:
        pass


def wait_before_closing():
    if sys.stdin is not None and sys.stdin.isatty():
        try:
            input("Press Enter to close...")
        except EOFError:
            pass


def main():
    parser = argparse.ArgumentParser(
        description="Plays a short video as a colored, living ASCII animation."
    )
    parser.add_argument(
        "video",
        nargs="?",
        help="Path to the video. If omitted, video.mp4 (or the first video) in the app folder is used.",
    )
    args = parser.parse_args()

    try:
        player = AsciiVideo(get_video_path(args.video))
        player.run()
    except (OSError, ValueError, cv2.error) as error:
        close_window()
        print(f"Error: {error}", file=sys.stderr)
        wait_before_closing()
        return 1
    except Exception:
        close_window()
        traceback.print_exc()
        wait_before_closing()
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
