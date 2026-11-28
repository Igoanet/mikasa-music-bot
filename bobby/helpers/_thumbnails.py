# Copyright (c) 2025 Bobby Maharaj
# Licensed under the MIT License.
# This file is part of BobbyXMusic

import asyncio
import logging
import math
import os
import re
import shutil
import uuid
import aiohttp
import numpy as np
from PIL import (Image, ImageDraw, ImageEnhance,
                 ImageFilter, ImageFont, ImageOps)

from bobby import config
from bobby.helpers import Track

_thumb_log = logging.getLogger("bobby")

_HELPERS_DIR = os.path.dirname(__file__)
_FONT_BOLD = os.path.join(_HELPERS_DIR, "CenturyGothic-Bold.ttf")
_FONT_LIGHT = os.path.join(_HELPERS_DIR, "Inter-Light.ttf")

KNOWN_LABELS_REGEX = r'(?i)\b(?:t-series|tseries|zee\s*music(?:\s*company)?|sony\s*music(?:\s*india)?|yrf|tips(?:\s*official)?|speed\s*records|aditya\s*music|saregama|lahari\s*music|white\s*hill\s*music|geet\s*mp3|desimelodies|desi\s*melodies|vevo)\b'


def clean_song_name(raw_title: str) -> str:
    """Extract strictly the clean song name, removing actors, movies, and noise."""
    if not raw_title:
        return "Unknown Track"
    t = raw_title.strip()

    # 1. Bracketed noise: (Official Video), [4K], (From "Movie"), (Audio), (Lyrics), etc.
    t = re.sub(r'[\(\[].*?[\)\]]', '', t).strip()

    # 2. Pipe separator (everything after first pipe in YouTube/Indian videos is movie/credits)
    if '|' in t:
        parts = [p.strip() for p in t.split('|') if p.strip()]
        if parts:
            t = parts[0]

    # 3. Strip known music label brandings
    t = re.sub(KNOWN_LABELS_REGEX, '', t).strip()

    # 4. Clean common noise words anywhere
    noise_patterns = [
        r'(?i)\b(?:with\s+)?lyric(?:s|al)?(?:\s+video)?\b',
        r'(?i)\b(?:official\s*(?:music\s*)?video|official\s*audio|official\s*video)\b',
        r'(?i)\b(?:full\s*(?:video\s*)?song|video\s*song|audio\s*song)\b',
        r'(?i)\b(?:music\s*video|visualizer|audio|video)\b',
        r'(?i)\b(?:hd|hq|4k|1080p|720p)\b',
        r'(?i)\b(?:remastered|remix|version)\b',
        r'(?i)\b(?:full\s*song)\b',
    ]
    for np in noise_patterns:
        t = re.sub(np, '', t).strip()

    t = re.sub(r'(?i)(?<=[a-zA-Z])Song\b', '', t).strip()
    t = re.sub(r'(?i)\bSong\b', '', t).strip()

    # 5. Handle dashes: 'Song - Movie' or 'Artist - Song' or 'Channel - Song'
    if any(d in t for d in [' - ', ' – ', ' — ']):
        dash_regex = r'\s*[\-–—]\s*'
        segments = [s.strip() for s in re.split(dash_regex, t) if s.strip()]
        if len(segments) >= 2:
            s0, s1 = segments[0], segments[1]
            s0_clean = s0.lower()
            channel_indicators = ['vevo', 'records', 'entertainment', 'channel', 'presents', 'production']
            if any(ci in s0_clean for ci in channel_indicators):
                t = s1
            else:
                t = s0
        elif len(segments) == 1:
            t = segments[0]
    elif '-' in t:
        parts = [p.strip() for p in t.split('-') if p.strip()]
        if len(parts) >= 2:
            t = parts[0]

    # 6. Clean dangling punctuation and spaces
    t = re.sub(r'^\s*[-|:,.]+\s*', '', t)
    t = re.sub(r'\s*[-|:,.]+\s*$', '', t)
    t = re.sub(r'\s+', ' ', t).strip()

    return t if t else raw_title.strip()


class Thumbnail:
    def __init__(self):
        self.session: aiohttp.ClientSession | None = None
        self._inflight: dict[str, asyncio.Task] = {}
        try:
            self.font_bold = ImageFont.truetype(_FONT_BOLD, 46)
            self.font_title_med = ImageFont.truetype(_FONT_BOLD, 36)
            self.font_sub = ImageFont.truetype(_FONT_LIGHT, 22)
            self.font_time = ImageFont.truetype(_FONT_LIGHT, 20)
        except Exception:
            self.font_bold = ImageFont.load_default()
            self.font_title_med = ImageFont.load_default()
            self.font_sub = ImageFont.load_default()
            self.font_time = ImageFont.load_default()

    async def start(self) -> None:
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=8))

    async def close(self) -> None:
        if self.session and not self.session.closed:
            await self.session.close()
        self.session = None

    async def save_thumb(self, output_path: str, url: str) -> str:
        if not url or not str(url).startswith("http"):
            raise ValueError(f"invalid thumb url: {url!r}")
        os.makedirs(os.path.dirname(output_path) or "cache", exist_ok=True)
        sess = self.session
        owns_sess = sess is None or sess.closed
        if owns_sess:
            sess = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=8))
        try:
            async with sess.get(str(url)) as resp:
                if resp.status != 200:
                    raise RuntimeError(f"HTTP {resp.status} fetching thumb {url}")
                data = await resp.read()
                if not data:
                    raise RuntimeError(f"empty thumb body for {url}")
                with open(output_path, "wb") as f:
                    f.write(data)
        finally:
            if owns_sess:
                await sess.close()
        return output_path

    @staticmethod
    def _draw_controls(draw: ImageDraw.ImageDraw, color=(255, 255, 255, 255)) -> None:
        cy = 425

        # 1. Play Button (Center = 742, 425)
        cx = 742
        glow_r = 30
        for gr in range(glow_r, 22, -1):
            alpha = int(35 * (1 - (gr - 22) / (glow_r - 22)))
            draw.ellipse([cx - gr, cy - gr, cx + gr, cy + gr], fill=(255, 255, 255, alpha))

        r = 22
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255, 255))
        tri_pts = [(cx - 6, cy - 10), (cx - 6, cy + 10), (cx + 9, cy)]
        draw.polygon(tri_pts, fill=(160, 15, 30, 255))

        # 2. Previous Button (Center = 660, 425)
        px = 660
        draw.polygon([(px + 8, cy - 11), (px + 8, cy + 11), (px - 7, cy)], fill=color)
        draw.rectangle([px - 10, cy - 11, px - 8, cy + 11], fill=color)

        # 3. Next Button (Center = 824, 425)
        nx = 824
        draw.polygon([(nx - 8, cy - 11), (nx - 8, cy + 11), (nx + 7, cy)], fill=color)
        draw.rectangle([nx + 8, cy - 11, nx + 10, cy + 11], fill=color)

        # 4. Shuffle Button (Center = 542, 425)
        sx = 542
        draw.line([(sx - 13, cy + 8), (sx - 4, cy + 8), (sx + 4, cy - 8), (sx + 13, cy - 8)], fill=color, width=2)
        draw.polygon([(sx + 11, cy - 12), (sx + 16, cy - 8), (sx + 11, cy - 4)], fill=color)
        draw.line([(sx - 13, cy - 8), (sx - 4, cy - 8), (sx - 1, cy - 2)], fill=color, width=2)
        draw.line([(sx + 1, cy + 2), (sx + 4, cy + 8), (sx + 13, cy + 8)], fill=color, width=2)
        draw.polygon([(sx + 11, cy + 4), (sx + 16, cy + 8), (sx + 11, cy + 12)], fill=color)

        # 5. Repeat Button (Center = 940, 425)
        rx = 940
        draw.rounded_rectangle([rx - 13, cy - 10, rx + 13, cy + 10], radius=4, outline=color, width=2)
        draw.polygon([(rx + 9, cy + 6), (rx + 15, cy + 10), (rx + 9, cy + 14)], fill=color)

    @staticmethod
    def _create_metallic_candy_red_background(W: int, H: int, seed_id: str) -> Image.Image:
        y_coords, x_coords = np.mgrid[0:H, 0:W]

        diag = (x_coords * 0.75 + y_coords * 0.45) / (W * 0.75 + H * 0.45)

        h1 = np.exp(-((x_coords - W * 0.65) / (W * 0.45))**2 - ((y_coords - H * 0.25) / (H * 0.45))**2)
        h2 = np.exp(-((diag - 0.48) / 0.28)**2)
        h3 = np.exp(-((x_coords - W * 0.15) / (W * 0.35))**2 - ((y_coords - H * 0.85) / (H * 0.35))**2)

        corner_dist = np.sqrt(((x_coords - W * 0.5) / (W * 0.5))**2 + ((y_coords - H * 0.5) / (H * 0.5))**2)
        vignette = np.clip(1.0 - 0.25 * (corner_dist ** 2), 0.75, 1.0)

        light = (0.50 * h1 + 0.35 * h2 + 0.25 * h3) * vignette
        light = np.clip(light, 0.0, 1.0)

        r_dark, g_dark, b_dark = 104.0, 12.0, 18.0
        r_bright, g_bright, b_bright = 222.0, 52.0, 64.0

        arr = np.zeros((H, W, 3), dtype=np.float32)
        arr[:, :, 0] = r_dark + (r_bright - r_dark) * (light ** 0.95)
        arr[:, :, 1] = g_dark + (g_bright - g_dark) * (light ** 1.3)
        arr[:, :, 2] = b_dark + (b_bright - b_dark) * (light ** 1.3)

        seed = abs(hash(seed_id)) % 100000
        rng = np.random.RandomState(seed)

        brush_1d = rng.normal(0, 1, H).astype(np.float32)
        brush_2d = np.repeat(brush_1d[:, np.newaxis], W, axis=1)
        flake_noise = rng.normal(0, 1, (H, W)).astype(np.float32)

        arr[:, :, 0] += brush_2d * 5.0 + flake_noise * 7.0
        arr[:, :, 1] += brush_2d * 3.0 + flake_noise * 4.0
        arr[:, :, 2] += brush_2d * 3.0 + flake_noise * 4.0

        speck_mask = rng.random((H, W)) > 0.985
        speck_val = rng.uniform(10, 28, (H, W)).astype(np.float32) * speck_mask
        arr[:, :, 0] += speck_val
        arr[:, :, 1] += speck_val * 0.6
        arr[:, :, 2] += speck_val * 0.6

        arr = np.clip(arr, 0, 255).astype(np.uint8)
        base = Image.fromarray(arr, "RGB").filter(ImageFilter.GaussianBlur(0.3))
        return base.convert("RGBA")

    def _render_v7(self, temp: str, output: str, song: Track, size=(1024, 576)) -> str:
        W, H = size

        # 1. Brushed Metallic Background
        bg_path = os.path.join(os.path.dirname(__file__), "background.jpg")
        if os.path.exists(bg_path):
            with Image.open(bg_path) as bg_img:
                base = bg_img.convert("RGBA").resize((W, H), Image.Resampling.LANCZOS)
        else:
            base = self._create_metallic_candy_red_background(W, H, song.id)
        with Image.open(temp) as src_img:
            raw_thumb = src_img.convert("RGB")

        # 2. Rounded Left Frame / Album Card (Enlarged to 416x416 for edge fill)
        cover_x = 64
        cover_y = 80
        cover_size = 416
        radius = 32

        # Drop shadow
        shadow = Image.new("RGBA", (cover_size + 40, cover_size + 40), (0, 0, 0, 0))
        s_draw = ImageDraw.Draw(shadow)
        s_draw.rounded_rectangle([20, 20, cover_size + 20, cover_size + 20], radius=radius, fill=(0, 0, 0, 210))
        shadow = shadow.filter(ImageFilter.GaussianBlur(16))
        base.alpha_composite(shadow, (cover_x - 20, cover_y - 20))

        # Album Art Fitting
        card_art = ImageOps.fit(raw_thumb, (cover_size, cover_size), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
        card_base = card_art.convert("RGBA")

        # Bottom Black Gradient Overlay (Tray)
        tray = Image.new("RGBA", (cover_size, cover_size), (0, 0, 0, 0))
        t_draw = ImageDraw.Draw(tray)
        for ty in range(320, cover_size):
            factor = min(1.0, (ty - 320) / 50.0)
            alpha = int((factor ** 1.6) * 255)
            t_draw.line([(0, ty), (cover_size, ty)], fill=(0, 0, 0, alpha))
        card_base.alpha_composite(tray)

        # Green Audio Equalizer Bars (Spanning edge-to-edge horizontally across 416 frame)
        eq_draw = ImageDraw.Draw(card_base)
        baseline_y = 412
        bar_color = (138, 178, 132, 255)

        # 100 bars across 400px (4px step)
        base_pattern = [
            3, 4, 5, 5, 6, 6, 5, 4, 3, 2, 2, 3, 4, 5, 5, 5,
            5, 4, 4, 3, 2, 2, 2, 2, 2, 4, 6, 7, 7, 7, 7, 6,
            4, 3, 4, 8, 12, 16, 20, 22, 22, 21, 20, 17, 14, 11, 8, 7,
            6, 6, 7, 6, 6, 5, 2, 2, 3, 6, 7, 8, 8, 8, 8, 8,
            7, 8, 9, 11, 15, 21, 28, 35, 42, 48, 52, 53, 51, 48, 43, 37,
            31, 25, 19, 15, 10, 7, 4, 2, 2, 3, 5, 7, 10, 14, 18, 22, 20, 16, 11, 6, 3
        ]
        for idx in range(min(100, len(base_pattern))):
            h = base_pattern[idx]
            bx = 8 + idx * 4
            top_y = baseline_y - int(h)
            if h >= 5:
                eq_draw.rounded_rectangle([bx, top_y, bx + 2, baseline_y], radius=1, fill=bar_color)
            else:
                eq_draw.rectangle([bx, top_y, bx + 2, baseline_y], fill=bar_color)

        # Apply rounded corner mask
        mask = Image.new("L", (cover_size, cover_size), 0)
        m_draw = ImageDraw.Draw(mask)
        m_draw.rounded_rectangle([0, 0, cover_size, cover_size], radius=radius, fill=255)
        card_base.putalpha(mask)

        base.paste(card_base, (cover_x, cover_y), card_base)

        # 5. Right Side Typography, Subtitle, Progress Bar & Controls
        info_x = 520
        draw = ImageDraw.Draw(base)

        pure_name = clean_song_name(song.title)

        # Song Title (Century Gothic Bold) - vertically centered above progress bar (bar_y = 336)
        # strictly song name, no description per paneer's instructions
        if len(pure_name) <= 18:
            draw.text((info_x, 230), pure_name, font=self.font_bold, fill=(255, 255, 255, 255))
        elif len(pure_name) <= 26:
            draw.text((info_x, 234), pure_name, font=self.font_title_med, fill=(255, 255, 255, 255))
        else:
            words = pure_name.split()
            mid = len(words) // 2
            l1 = " ".join(words[:mid])
            l2 = " ".join(words[mid:])
            if len(l1) > 22:
                l1 = l1[:20] + "..."
            if len(l2) > 22:
                l2 = l2[:20] + "..."
            draw.text((info_x, 210), l1, font=self.font_title_med, fill=(255, 255, 255, 255))
            draw.text((info_x, 256), l2, font=self.font_title_med, fill=(255, 255, 255, 255))

        # Progress Bar (Wider: 445px spanning edge)
        bar_y = 336
        bar_len = 445
        draw.rounded_rectangle([info_x, bar_y, info_x + bar_len, bar_y + 4], radius=2, fill=(255, 255, 255, 255))
        knob_x = info_x + int(bar_len * 0.28)
        draw.ellipse([knob_x - 7, bar_y - 5, knob_x + 7, bar_y + 9], fill=(255, 255, 255, 255))

        draw.text((info_x, bar_y + 16), "0:46", font=self.font_time, fill=(255, 255, 255, 235))
        duration_text = str(song.duration or "00:00")
        draw.text((info_x + bar_len - 44, bar_y + 16), duration_text, font=self.font_time, fill=(255, 255, 255, 235))

        # Controls
        self._draw_controls(draw, color=(255, 255, 255, 255))

        tmp_out = f"{output}.{uuid.uuid4().hex[:6]}.tmp"
        base.save(tmp_out, "PNG")
        os.replace(tmp_out, output)
        return output

    async def _generate_once(self, song: Track, output: str, size=(1024, 576)) -> str:
        safe_id = re.sub(r"[^A-Za-z0-9_-]", "_", str(song.id or "track"))
        temp = f"cache/temp_{safe_id}_{uuid.uuid4().hex[:6]}.jpg"
        try:
            os.makedirs("cache", exist_ok=True)
            if os.path.exists(output) and os.path.getsize(output) > 0:
                try:
                    os.utime(output)
                except OSError:
                    pass
                return output

            candidates = []
            if song.thumbnail and str(song.thumbnail).startswith("http"):
                candidates.append(str(song.thumbnail))
            if re.fullmatch(r"[0-9A-Za-z_-]{11}", str(song.id or "")):
                for variant in (
                    f"https://i.ytimg.com/vi/{song.id}/hq720.jpg",
                    f"https://i.ytimg.com/vi/{song.id}/hqdefault.jpg",
                    f"https://i.ytimg.com/vi/{song.id}/mqdefault.jpg",
                ):
                    if variant not in candidates:
                        candidates.append(variant)
            if config.DEFAULT_THUMB and str(config.DEFAULT_THUMB).startswith("http"):
                candidates.append(str(config.DEFAULT_THUMB))

            fetched = False
            for url in candidates:
                try:
                    await self.save_thumb(temp, url)
                    # Verify Pillow can decode this artwork before accepting it
                    with Image.open(temp) as probe:
                        probe.verify()
                    fetched = True
                    break
                except Exception as ex_url:
                    _thumb_log.debug("thumb artwork candidate %s failed: %s", url, ex_url)

            if not fetched:
                local_fallback = os.path.join(os.path.dirname(__file__), "..", "..", "assets", "start-preview.jpg")
                local_fallback = os.path.abspath(local_fallback)
                if os.path.exists(local_fallback):
                    shutil.copyfile(local_fallback, temp)
                    fetched = True

            if not fetched:
                raise RuntimeError("no usable thumbnail artwork candidate")

            return await asyncio.to_thread(self._render_v7, temp, output, song, size)
        except Exception as exc:
            _thumb_log.warning("thumb generate failed for %s: %s", getattr(song, "id", "?"), exc)
            return config.DEFAULT_THUMB
        finally:
            try:
                if os.path.exists(temp):
                    os.remove(temp)
            except Exception:
                pass

    async def generate(self, song: Track, size=(1024, 576)) -> str:
        safe_id = re.sub(r"[^A-Za-z0-9_-]", "_", str(song.id or "track"))
        output = f"cache/{safe_id}_v7.png"
        if os.path.exists(output) and os.path.getsize(output) > 0:
            try:
                os.utime(output)
            except OSError:
                pass
            return output

        # Deduplicate concurrent play.py + calls.py calls so they don't race on temp files
        task = self._inflight.get(safe_id)
        if task is None or task.done():
            task = asyncio.create_task(self._generate_once(song, output, size))
            self._inflight[safe_id] = task
            task.add_done_callback(lambda _t: self._inflight.pop(safe_id, None) if self._inflight.get(safe_id) is _t else None)

        try:
            return await asyncio.shield(task)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            _thumb_log.warning("thumb generate wrapper failed for %s: %s", safe_id, exc)
            return config.DEFAULT_THUMB
