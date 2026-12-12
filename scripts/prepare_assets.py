"""Prepare official NoviVoca branding assets (PNG, multi-res ICO, logos) and subtle UI sounds.

Usage:
    python scripts/prepare_assets.py <icon_src> <dark_logo_src> <light_logo_src>
"""

from __future__ import annotations

import math
import struct
import sys
import wave
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
BRANDING_DIR = ROOT / "assets" / "branding"
SOUNDS_DIR = ROOT / "assets" / "sounds"


def _create_rounded_mask(size: int, radius: float, supersample: int = 4) -> Image.Image:
    """Create a crisp anti-aliased rounded-square alpha mask."""
    big = size * supersample
    big_r = radius * supersample
    mask = Image.new("L", (big, big), 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle([(0, 0), (big - 1, big - 1)], radius=big_r, fill=255)
    return mask.resize((size, size), Image.Resampling.LANCZOS)


def process_icon(src_path: Path) -> None:
    """Extract the official white rounded square NV icon onto a clean transparent background."""
    BRANDING_DIR.mkdir(parents=True, exist_ok=True)
    src = Image.open(src_path).convert("RGBA")

    # Measured exact white rounded square bounds inside 1024x1024 source:
    # x: 139..885 (747px), y: 138..885 (748px). Letters NV sit cleanly well inside the center.
    # Crop the rounded square and normalize the white surface near corners so zero shadow fringe remains.
    crop_box = (141, 140, 883, 882)
    cropped = src.crop(crop_box)
    sq_size = cropped.width  # 742x742

    # Clean outer shadow pixels inside the cropped square corners (far from the NV letters) to pure white
    px = cropped.load()
    for y in range(sq_size):
        for x in range(sq_size):
            r, g, b, _ = px[x, y]
            # The NV letters are dark navy/bright blue; any very light grey (>220 all channels) is background/shadow
            if r > 220 and g > 220 and b > 220:
                px[x, y] = (255, 255, 255, 255)

    # Resize RGB FIRST on solid white so LANCZOS never mixes black (0,0,0) into transparent edges,
    # then apply the crisp anti-aliased rounded square alpha mask at final resolution.
    canvas_size = 1024
    target_sq = 924
    resized_sq = cropped.resize((target_sq, target_sq), Image.Resampling.LANCZOS)
    mask = _create_rounded_mask(target_sq, radius=target_sq * (166.0 / 742.0), supersample=4)
    resized_sq.putalpha(mask)

    canvas = Image.new("RGBA", (canvas_size, canvas_size), (255, 255, 255, 0))
    offset = (canvas_size - target_sq) // 2
    canvas.paste(resized_sq, (offset, offset), resized_sq)

    # Save master high-res transparent PNG
    canvas.save(BRANDING_DIR / "icon_nv.png", "PNG", optimize=True)

    # Save multi-resolution PNGs
    for dim in (256, 128, 64, 48, 32, 16):
        img_dim = canvas.resize((dim, dim), Image.Resampling.LANCZOS)
        img_dim.save(BRANDING_DIR / f"icon_nv_{dim}.png", "PNG", optimize=True)

    # Save multi-resolution Windows ICO (embeds crisp PNG/BMP frames)
    ico_sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    canvas.save(BRANDING_DIR / "icon_nv.ico", format="ICO", sizes=ico_sizes)


def process_logos(dark_src: Path, light_src: Path) -> None:
    """Save crisp lossless PNGs of the official dark and light NoviVoca logotypes."""
    BRANDING_DIR.mkdir(parents=True, exist_ok=True)

    dark_img = Image.open(dark_src).convert("RGB")
    dark_img.save(BRANDING_DIR / "logo_dark.png", "PNG", optimize=True)

    light_img = Image.open(light_src).convert("RGB")
    light_img.save(BRANDING_DIR / "logo_light.png", "PNG", optimize=True)


def _write_wav(path: Path, samples: list[float], sample_rate: int = 44100) -> None:
    SOUNDS_DIR.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for s in samples:
            clamped = max(-1.0, min(1.0, s))
            frames.extend(struct.pack("<h", int(clamped * 32767)))
        wf.writeframes(bytes(frames))


def generate_sounds() -> None:
    """Generate two subtle, modern desktop feedback tones (WAV, 44.1 kHz, 16-bit mono)."""
    sr = 44100

    # Correct: soft rising two-note bell chime (C6 -> E6, ~190ms total, low amplitude)
    correct_samples: list[float] = []
    dur_c = 0.20
    n_c = int(sr * dur_c)
    for i in range(n_c):
        t = i / sr
        if t < 0.08:
            env = math.sin(math.pi * (t / 0.08)) * math.exp(-t * 10.0)
            val = 0.22 * env * math.sin(2.0 * math.pi * 659.25 * t)  # E5
        else:
            t2 = t - 0.08
            env = math.sin(math.pi * min(1.0, t2 / 0.12)) * math.exp(-t2 * 14.0)
            val = 0.24 * env * math.sin(2.0 * math.pi * 880.0 * t2)  # A5
        correct_samples.append(val)
    _write_wav(SOUNDS_DIR / "correct.wav", correct_samples, sr)

    # Wrong: gentle muted low descending tone (~180ms, non-jarring)
    wrong_samples: list[float] = []
    dur_w = 0.18
    n_w = int(sr * dur_w)
    for i in range(n_w):
        t = i / sr
        freq = 260.0 - 55.0 * (t / dur_w)
        env = math.sin(math.pi * (t / dur_w)) * math.exp(-t * 10.0)
        val = 0.22 * env * math.sin(2.0 * math.pi * freq * t)
        wrong_samples.append(val)
    _write_wav(SOUNDS_DIR / "wrong.wav", wrong_samples, sr)


def main() -> None:
    if len(sys.argv) == 4:
        icon_src = Path(sys.argv[1])
        dark_src = Path(sys.argv[2])
        light_src = Path(sys.argv[3])
        process_icon(icon_src)
        process_logos(dark_src, light_src)
    generate_sounds()
    print("Assets prepared successfully in:", BRANDING_DIR, "and", SOUNDS_DIR)


if __name__ == "__main__":
    main()
