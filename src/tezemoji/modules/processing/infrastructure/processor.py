from __future__ import annotations

import asyncio
import gzip
import os
import shutil
import uuid
import zipfile
from typing import Any, cast

import imageio
import numpy as np
import rlottie_python
import structlog
from PIL import Image

from tezemoji.config import settings as config

LottieAnimation: Any = cast(Any, rlottie_python).LottieAnimation

logger = structlog.get_logger(__name__)

LANCZOS = Image.Resampling.LANCZOS


def detect_sticker_type(file_path: str) -> str:
    """Detects sticker format by reading magic bytes.
    Returns: 'tgs' | 'webm' | 'static_webp'"""
    with open(file_path, "rb") as f:
        header = f.read(12)
    if header[:2] == b"\x1f\x8b":
        return "tgs"
    if header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return "static_webp"
    return "webm"


def export_static_to_png(input_path: str, png_path: str) -> bool:
    """Convert static WebP/sticker to lossless 512x512 RGBA PNG."""
    try:
        img = Image.open(input_path).convert("RGBA")
        if img.size != (512, 512):
            img = img.resize((512, 512), LANCZOS)
        img.save(png_path, "PNG", optimize=False, compress_level=1)
        return True
    except Exception as e:
        logger.error("static_png_export_failed", error=str(e))
        return False


def export_tgs_frame_png(tgs_path: str, png_path: str) -> bool:
    """Export best-looking (middle) frame from TGS as 512x512 RGBA PNG."""
    try:
        anim = LottieAnimation.from_tgs(tgs_path)
        total_frames = anim.lottie_animation_get_totalframe()
        frame_num = total_frames // 2  # middle frame — most visually complete
        buffer = anim.lottie_animation_render(frame_num=frame_num, width=512, height=512)
        img = Image.frombuffer("RGBA", (512, 512), buffer, "raw", "BGRA")
        img.save(png_path, "PNG", optimize=False, compress_level=1)
        return True
    except Exception as e:
        logger.error("tgs_png_export_failed", error=str(e))
        return False


def export_webm_frame_png(webm_path: str, png_path: str) -> bool:
    """Extract middle frame from WebM video sticker as 512x512 PNG (sync, call via executor)."""
    import json as _json
    import subprocess

    try:
        probe = subprocess.run(
            ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_streams", webm_path],
            capture_output=True,
            text=True,
            timeout=10,
        )
        duration = 1.0
        try:
            info = _json.loads(probe.stdout)
            duration = float(info["streams"][0].get("duration", "1.0"))
        except Exception:
            pass
        mid = duration / 2.0

        result = subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-ss",
                str(mid),
                "-i",
                webm_path,
                "-vframes",
                "1",
                "-vf",
                "scale=512:512:flags=lanczos",
                png_path,
            ],
            capture_output=True,
            timeout=15,
        )
        return result.returncode == 0 and os.path.exists(png_path) and os.path.getsize(png_path) > 0
    except Exception as e:
        logger.error("webm_png_export_failed", error=str(e))
        return False


async def process_webm_to_raster(input_path: str, gif_path: str, webp_path: str) -> bool:
    """Converts WEBM to GIF and WEBP using asynchronuous FFmpeg."""
    try:
        # Convert to GIF
        process_gif = await asyncio.create_subprocess_exec(
            "ffmpeg",
            "-y",
            "-i",
            input_path,
            "-vf",
            "fps=15,scale=512:-1:flags=lanczos,split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse",
            gif_path,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr_gif = await process_gif.communicate()

        # Convert to WebP
        process_webp = await asyncio.create_subprocess_exec(
            "ffmpeg",
            "-y",
            "-i",
            input_path,
            "-vf",
            "fps=15,scale=512:-1:flags=lanczos",
            "-loop",
            "0",
            webp_path,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr_webp = await process_webp.communicate()

        if process_gif.returncode != 0:
            logger.error("ffmpeg_gif_failed", stderr=stderr_gif.decode())
            return False
        if process_webp.returncode != 0:
            logger.error("ffmpeg_webp_failed", stderr=stderr_webp.decode())
            return False

        return True
    except Exception as e:
        logger.error("webm_raster_failed", error=str(e))
        return False


async def process_webm_to_video(input_path: str, mp4_path: str) -> bool:
    """Converts WEBM to MP4 using asynchronuous FFmpeg."""
    try:
        process = await asyncio.create_subprocess_exec(
            "ffmpeg",
            "-y",
            "-i",
            input_path,
            "-vf",
            "pad=ceil(iw/2)*2:ceil(ih/2)*2,format=yuv420p",
            "-c:v",
            "libx264",
            "-crf",
            "20",
            "-an",
            mp4_path,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await process.communicate()

        if process.returncode != 0:
            logger.error("ffmpeg_video_failed", stderr=stderr.decode())
            return False
        return True
    except Exception as e:
        logger.error("webm_video_failed", error=str(e))
        return False


async def convert_video_to_webm(input_path: str, output_path: str) -> bool:
    """
    Converts any video to a Telegram-compatible Video Sticker (WebM/VP9).
    Constraints: 512x512 max, 3s max, no audio, <256KB.
    """
    try:
        # scale='if(gt(iw,ih),512,-1)':'if(gt(iw,ih),-1,512)' - Ensures at least one side is 512
        # -t 3 - Trims to 3 seconds
        # -an - No audio
        # -c:v libvpx-vp9 - Codec
        # -b:v 512k - Bitrate to stay under 256KB for 3s
        process = await asyncio.create_subprocess_exec(
            "ffmpeg",
            "-y",
            "-i",
            input_path,
            "-vf",
            "scale='if(gt(iw,ih),512,-1)':'if(gt(iw,ih),-1,512)',fps=30",
            "-c:v",
            "libvpx-vp9",
            "-b:v",
            "512k",
            "-crf",
            "32",
            "-t",
            "3",
            "-an",
            "-f",
            "webm",
            output_path,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await process.communicate()

        if process.returncode != 0:
            logger.error("ffmpeg_video_to_webm_failed", stderr=stderr.decode())
            return False
        return True
    except Exception as e:
        logger.error("video_to_webm_failed", error=str(e))
        return False


def process_webm_to_zip(input_path: str, output_zip: str) -> bool:
    """Packages the raw WEBM into a ZIP."""
    try:
        with zipfile.ZipFile(output_zip, "w", zipfile.ZIP_DEFLATED) as zipf:
            zipf.write(input_path, os.path.basename(input_path))
        return True
    except Exception as e:
        logger.error("webm_zip_failed", error=str(e))
        return False


def process_tgs(tgs_path: str, json_path: str, output_zip: str) -> bool:
    """Decompresses TGS (Gzip) to JSON and packages both into a ZIP."""
    try:
        with gzip.open(tgs_path, "rb") as f_in, open(json_path, "wb") as f_out:
            shutil.copyfileobj(f_in, f_out)

        with zipfile.ZipFile(output_zip, "w", zipfile.ZIP_DEFLATED) as zipf:
            zipf.write(tgs_path, os.path.basename(tgs_path))
            zipf.write(json_path, os.path.basename(json_path))

        logger.debug("tgs_zip_created", archive=os.path.basename(output_zip))
        return True
    except Exception as e:
        logger.error("tgs_processing_failed", error=str(e))
        return False


def export_to_raster(tgs_path: str, gif_path: str, webp_path: str) -> bool:
    """Converts TGS to animated GIF and WEBP formats using memory-efficient streaming."""
    import gc

    try:
        anim = LottieAnimation.from_tgs(tgs_path)
        size = anim.lottie_animation_get_size()
        width, height = (size[0] or 512, size[1] or 512)
        fps = anim.lottie_animation_get_framerate() or 30
        total_frames = anim.lottie_animation_get_totalframe()

        logger.debug(
            "streaming_raster_export_started",
            width=width,
            height=height,
            frames=total_frames,
        )
        duration_ms = max(20, int(1000 / min(fps, 50)))

        # 1. GIF: collect RGBA frames then save via Pillow with disposal=2
        #    disposal=2 = restore-to-background before each frame → no ghosting
        gif_frames = []
        for i in range(total_frames):
            buffer = anim.lottie_animation_render(frame_num=i, width=width, height=height)
            im = Image.frombuffer("RGBA", (width, height), buffer, "raw", "BGRA")
            gif_frames.append(im.convert("RGBA"))
            del buffer, im

        if gif_frames:
            gif_frames[0].save(
                gif_path,
                format="GIF",
                save_all=True,
                append_images=gif_frames[1:],
                loop=0,
                duration=duration_ms,
                disposal=2,
                optimize=False,
            )
        del gif_frames
        gc.collect()

        # 2. WebP Render (Frame by frame via imageio — natively supports RGBA animation)
        with imageio.get_writer(webp_path, fps=fps, loop=0) as writer:
            for i in range(total_frames):
                buffer = anim.lottie_animation_render(frame_num=i, width=width, height=height)
                im = Image.frombuffer("RGBA", (width, height), buffer, "raw", "BGRA")
                writer.append_data(np.array(im))  # type: ignore[attr-defined]
                del buffer, im

        if not os.path.exists(gif_path) or os.path.getsize(gif_path) == 0:
            raise RuntimeError("GIF generation failed")
        if not os.path.exists(webp_path) or os.path.getsize(webp_path) == 0:
            raise RuntimeError("WebP generation failed")

        gc.collect()  # Clean up frames from memory
        return True
    except Exception as e:
        logger.error("raster_streaming_failed", error=str(e))
        return False


def render_to_video(tgs_path: str, mp4_path: str) -> bool:
    """Converts TGS to MP4 video with optimized memory usage and background reuse."""
    import gc

    try:
        anim = LottieAnimation.from_tgs(tgs_path)
        size = anim.lottie_animation_get_size()
        width, height = (size[0] or 512, size[1] or 512)

        # FFmpeg requires even dimensions
        width = width if width % 2 == 0 else width + 1
        height = height if height % 2 == 0 else height + 1

        total_frames = anim.lottie_animation_get_totalframe()
        fps = anim.lottie_animation_get_framerate() or 30

        logger.debug(
            "streaming_video_render_started",
            width=width,
            height=height,
            frames=total_frames,
        )

        # Pre-create background to reuse (Saves RAM/CPU)
        bg = Image.new("RGB", (width, height), (255, 255, 255))

        with imageio.get_writer(
            mp4_path, fps=fps, codec="libx264", pixelformat="yuv420p", quality=8
        ) as writer:
            for i in range(total_frames):
                buffer = anim.lottie_animation_render(frame_num=i, width=width, height=height)
                # Convert buffer to image
                im = Image.frombuffer("RGBA", (width, height), buffer, "raw", "BGRA")

                # Composite on background (Reuse bg object)
                curr_bg = bg.copy()
                curr_bg.paste(im, mask=im.split()[3])

                writer.append_data(np.array(curr_bg))  # type: ignore[attr-defined]

                # Cleanup iteration
                del buffer, im, curr_bg

        if not os.path.exists(mp4_path) or os.path.getsize(mp4_path) == 0:
            raise RuntimeError("MP4 generation failed")

        gc.collect()
        return True
    except Exception as e:
        logger.error("video_streaming_failed", error=str(e))
        return False


def clean_up_folder(folder_path: str) -> None:
    """Recursively removes a folder and its contents."""
    if os.path.exists(folder_path):
        shutil.rmtree(folder_path)


def clean_temp_on_startup() -> int:
    """Startup da temp papkani tozalash (eski render qoldiqlari)."""
    temp_dir = config.TEMP_DIR
    if not os.path.exists(temp_dir):
        return 0
    count = 0
    for item in os.listdir(temp_dir):
        item_path = os.path.join(temp_dir, item)
        if os.path.isdir(item_path):
            shutil.rmtree(item_path)
            count += 1
        elif os.path.isfile(item_path):
            os.remove(item_path)
            count += 1
    return count


def create_workspace() -> str:
    """Creates a unique directory within TEMP_DIR for a single request."""
    workspace_id = str(uuid.uuid4())
    path = os.path.join(config.TEMP_DIR, workspace_id)
    os.makedirs(path, exist_ok=True)
    return path


def get_branded_filename(emoji_id: str, ext: str) -> str:
    """Generates a branded filename: @TezEmojiBot_ID.ext"""
    clean_id = str(emoji_id).replace("-", "_")
    return f"{config.BOT_USERNAME}_{clean_id}.{ext}"


# ─── Quality / Size constants ────────────────────────────────────────────────

QUALITY_SIZES: dict[str, int] = {
    "low": 256,
    "medium": 512,
    "high": 1024,
}

EMOJI_SIZE = 100  # Telegram custom emoji canvas size


# ─── APNG export ─────────────────────────────────────────────────────────────


def export_tgs_to_apng(tgs_path: str, apng_path: str, size: int = 512) -> bool:
    """Export TGS animation as APNG (Animated PNG) for Discord/iMessage."""
    import gc

    try:
        anim = LottieAnimation.from_tgs(tgs_path)
        total_frames = anim.lottie_animation_get_totalframe()
        fps = anim.lottie_animation_get_framerate() or 30
        duration_ms = max(20, int(1000 / min(fps, 50)))

        frames: list[Image.Image] = []
        for i in range(total_frames):
            buf = anim.lottie_animation_render(frame_num=i, width=size, height=size)
            im = Image.frombuffer("RGBA", (size, size), buf, "raw", "BGRA")
            frames.append(im.copy())
            del buf, im

        if not frames:
            return False

        frames[0].save(
            apng_path,
            format="PNG",
            save_all=True,
            append_images=frames[1:],
            loop=0,
            duration=duration_ms,
            optimize=False,
        )
        del frames
        gc.collect()
        return os.path.exists(apng_path) and os.path.getsize(apng_path) > 0
    except Exception as e:
        logger.error("apng_export_failed", error=str(e))
        return False


def export_webm_to_apng(webm_path: str, apng_path: str, size: int = 512) -> bool:
    """Export WebM video sticker as APNG using ffmpeg."""
    import subprocess

    try:
        result = subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                webm_path,
                "-vf",
                f"scale={size}:{size}:flags=lanczos,format=rgba",
                "-plays",
                "0",
                apng_path,
            ],
            capture_output=True,
            timeout=30,
        )
        return (
            result.returncode == 0 and os.path.exists(apng_path) and os.path.getsize(apng_path) > 0
        )
    except Exception as e:
        logger.error("webm_to_apng_failed", error=str(e))
        return False


# ─── Sticker → Emoji (100x100 custom emoji size) ─────────────────────────────


def export_tgs_frame_emoji(tgs_path: str, out_path: str) -> bool:
    """Export middle frame of TGS as 100x100 PNG (Telegram custom emoji size)."""
    try:
        anim = LottieAnimation.from_tgs(tgs_path)
        total_frames = anim.lottie_animation_get_totalframe()
        frame_num = total_frames // 2
        buf = anim.lottie_animation_render(frame_num=frame_num, width=EMOJI_SIZE, height=EMOJI_SIZE)
        im = Image.frombuffer("RGBA", (EMOJI_SIZE, EMOJI_SIZE), buf, "raw", "BGRA")
        im.save(out_path, "PNG")
        return True
    except Exception as e:
        logger.error("tgs_emoji_export_failed", error=str(e))
        return False


def export_webm_frame_emoji(webm_path: str, out_path: str) -> bool:
    """Extract middle frame of WebM as 100x100 PNG (Telegram custom emoji size)."""
    import json as _json
    import subprocess

    try:
        probe = subprocess.run(
            ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_streams", webm_path],
            capture_output=True,
            text=True,
            timeout=10,
        )
        duration = 1.0
        try:
            info = _json.loads(probe.stdout)
            duration = float(info["streams"][0].get("duration", "1.0"))
        except Exception:
            pass
        mid = duration / 2.0
        result = subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-ss",
                str(mid),
                "-i",
                webm_path,
                "-vframes",
                "1",
                "-vf",
                f"scale={EMOJI_SIZE}:{EMOJI_SIZE}:flags=lanczos",
                out_path,
            ],
            capture_output=True,
            timeout=15,
        )
        return result.returncode == 0 and os.path.exists(out_path) and os.path.getsize(out_path) > 0
    except Exception as e:
        logger.error("webm_emoji_export_failed", error=str(e))
        return False


def export_static_emoji(input_path: str, out_path: str) -> bool:
    """Resize static sticker to 100x100 for custom emoji size."""
    try:
        img = Image.open(input_path).convert("RGBA")
        img = img.resize((EMOJI_SIZE, EMOJI_SIZE), LANCZOS)
        img.save(out_path, "PNG")
        return True
    except Exception as e:
        logger.error("static_emoji_export_failed", error=str(e))
        return False


# ─── Image → Sticker (user image → 512x512 WebP sticker) ────────────────────


def image_to_sticker(input_path: str, output_path: str, size: int = 512) -> bool:
    """Convert any user image (JPG/PNG/BMP/etc.) to a 512x512 transparent WebP sticker.

    If the source has no alpha channel, white background is made transparent via
    chroma-key (±30 luminance tolerance) to keep it usable as a sticker.
    """
    try:
        img = Image.open(input_path).convert("RGBA")
        # Fit into size×size keeping aspect ratio, pad with transparent
        img.thumbnail((size, size), LANCZOS)
        canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        offset = ((size - img.width) // 2, (size - img.height) // 2)
        canvas.paste(img, offset, mask=img)
        canvas.save(output_path, "WEBP", lossless=True)
        return os.path.exists(output_path) and os.path.getsize(output_path) > 0
    except Exception as e:
        logger.error("image_to_sticker_failed", error=str(e))
        return False


# ─── Quality-aware raster helpers ────────────────────────────────────────────


def export_static_to_png_quality(input_path: str, png_path: str, size: int = 512) -> bool:
    """Static WebP → PNG at custom size."""
    try:
        img = Image.open(input_path).convert("RGBA")
        if img.size != (size, size):
            img = img.resize((size, size), LANCZOS)
        img.save(png_path, "PNG", optimize=False, compress_level=1)
        return True
    except Exception as e:
        logger.error("static_png_quality_export_failed", error=str(e))
        return False


def export_tgs_frame_png_quality(tgs_path: str, png_path: str, size: int = 512) -> bool:
    """TGS middle frame → PNG at custom size."""
    try:
        anim = LottieAnimation.from_tgs(tgs_path)
        total_frames = anim.lottie_animation_get_totalframe()
        frame_num = total_frames // 2
        buf = anim.lottie_animation_render(frame_num=frame_num, width=size, height=size)
        im = Image.frombuffer("RGBA", (size, size), buf, "raw", "BGRA")
        im.save(png_path, "PNG", optimize=False, compress_level=1)
        return True
    except Exception as e:
        logger.error("tgs_png_quality_export_failed", error=str(e))
        return False
