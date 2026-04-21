import asyncio
import gzip
import os
import shutil
import uuid
import zipfile

import imageio
import numpy as np
from loguru import logger
from PIL import Image
from rlottie_python import LottieAnimation

from tezemoji.config import settings as config


def detect_sticker_type(file_path: str) -> str:
    """Detects sticker format by reading magic bytes.
    Returns: 'tgs' | 'webm' | 'static_webp'"""
    with open(file_path, 'rb') as f:
        header = f.read(12)
    if header[:2] == b'\x1f\x8b':
        return 'tgs'
    if header[:4] == b'RIFF' and header[8:12] == b'WEBP':
        return 'static_webp'
    return 'webm'


def export_static_to_png(input_path: str, png_path: str) -> bool:
    """Convert static WebP/sticker to lossless 512x512 RGBA PNG."""
    try:
        img = Image.open(input_path).convert("RGBA")
        if img.size != (512, 512):
            img = img.resize((512, 512), Image.LANCZOS)
        img.save(png_path, "PNG", optimize=False, compress_level=1)
        return True
    except Exception as e:
        logger.error("Static PNG export error: {}", e)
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
        logger.error("TGS frame PNG export error: {}", e)
        return False


def export_webm_frame_png(webm_path: str, png_path: str) -> bool:
    """Extract middle frame from WebM video sticker as 512x512 PNG (sync, call via executor)."""
    import json as _json
    import subprocess
    try:
        probe = subprocess.run(
            ['ffprobe', '-v', 'quiet', '-print_format', 'json', '-show_streams', webm_path],
            capture_output=True, text=True, timeout=10,
        )
        duration = 1.0
        try:
            info = _json.loads(probe.stdout)
            duration = float(info['streams'][0].get('duration', '1.0'))
        except Exception:
            pass
        mid = duration / 2.0

        result = subprocess.run(
            ['ffmpeg', '-y', '-ss', str(mid), '-i', webm_path,
             '-vframes', '1', '-vf', 'scale=512:512:flags=lanczos', png_path],
            capture_output=True, timeout=15,
        )
        return result.returncode == 0 and os.path.exists(png_path) and os.path.getsize(png_path) > 0
    except Exception as e:
        logger.error("WebM frame PNG export error: {}", e)
        return False


async def process_webm_to_raster(input_path, gif_path, webp_path):
    """Converts WEBM to GIF and WEBP using asynchronuous FFmpeg."""
    try:
        # Convert to GIF
        process_gif = await asyncio.create_subprocess_exec(
            'ffmpeg', '-y', '-i', input_path,
            '-vf', 'fps=15,scale=512:-1:flags=lanczos,split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse',
            gif_path,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        _, stderr_gif = await process_gif.communicate()

        # Convert to WebP
        process_webp = await asyncio.create_subprocess_exec(
            'ffmpeg', '-y', '-i', input_path,
            '-vf', 'fps=15,scale=512:-1:flags=lanczos',
            '-loop', '0', webp_path,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        _, stderr_webp = await process_webp.communicate()

        if process_gif.returncode != 0:
            logger.error("FFmpeg GIF error: {}", stderr_gif.decode())
            return False
        if process_webp.returncode != 0:
            logger.error("FFmpeg WebP error: {}", stderr_webp.decode())
            return False

        return True
    except Exception as e:
        logger.error("WebM raster async error: {}", e)
        return False


async def process_webm_to_video(input_path, mp4_path):
    """Converts WEBM to MP4 using asynchronuous FFmpeg."""
    try:
        process = await asyncio.create_subprocess_exec(
            'ffmpeg', '-y', '-i', input_path,
            '-vf', "pad=ceil(iw/2)*2:ceil(ih/2)*2,format=yuv420p",
            '-c:v', 'libx264', '-crf', '20', '-an',
            mp4_path,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        _, stderr = await process.communicate()

        if process.returncode != 0:
            logger.error("FFmpeg video error: {}", stderr.decode())
            return False
        return True
    except Exception as e:
        logger.error("WebM video async error: {}", e)
        return False


async def convert_video_to_webm(input_path, output_path):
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
            'ffmpeg', '-y', '-i', input_path,
            '-vf', "scale='if(gt(iw,ih),512,-1)':'if(gt(iw,ih),-1,512)',fps=30",
            '-c:v', 'libvpx-vp9', '-b:v', '512k', '-crf', '32',
            '-t', '3', '-an', '-f', 'webm',
            output_path,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        _, stderr = await process.communicate()

        if process.returncode != 0:
            logger.error("FFmpeg video-to-webm error: {}", stderr.decode())
            return False
        return True
    except Exception as e:
        logger.error("Video to WebM conversion error: {}", e)
        return False


def process_webm_to_zip(input_path, output_zip):
    """Packages the raw WEBM into a ZIP."""
    try:
        with zipfile.ZipFile(output_zip, 'w', zipfile.ZIP_DEFLATED) as zipf:
            zipf.write(input_path, os.path.basename(input_path))
        return True
    except Exception as e:
        logger.error("WebM ZIP error: {}", e)
        return False


def process_tgs(tgs_path, json_path, output_zip):
    """Decompresses TGS (Gzip) to JSON and packages both into a ZIP."""
    try:
        with gzip.open(tgs_path, 'rb') as f_in:
            with open(json_path, 'wb') as f_out:
                shutil.copyfileobj(f_in, f_out)

        with zipfile.ZipFile(output_zip, 'w', zipfile.ZIP_DEFLATED) as zipf:
            zipf.write(tgs_path, os.path.basename(tgs_path))
            zipf.write(json_path, os.path.basename(json_path))

        logger.debug("TGS → ZIP muvaffaqiyatli: {}", os.path.basename(output_zip))
        return True
    except Exception as e:
        logger.error("TGS qayta ishlashda xato: {}", e)
        return False


def export_to_raster(tgs_path, gif_path, webp_path):
    """Converts TGS to animated GIF and WEBP formats using memory-efficient streaming."""
    import gc
    try:
        anim = LottieAnimation.from_tgs(tgs_path)
        size = anim.lottie_animation_get_size()
        width, height = (size[0] or 512, size[1] or 512)
        fps = anim.lottie_animation_get_framerate() or 30
        total_frames = anim.lottie_animation_get_totalframe()

        logger.debug("Streaming raster export: {}x{}, {} frames", width, height, total_frames)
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

        gc.collect() # Clean up frames from memory
        return True
    except Exception as e:
        logger.error("Raster streaming error: {}", e)
        return False


def render_to_video(tgs_path, mp4_path):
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

        logger.debug("Streaming video render: {}x{}, {} frames", width, height, total_frames)

        # Pre-create background to reuse (Saves RAM/CPU)
        bg = Image.new("RGB", (width, height), (255, 255, 255))

        with imageio.get_writer(mp4_path, fps=fps, codec='libx264', pixelformat='yuv420p', quality=8) as writer:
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
        logger.error("Video streaming error: {}", e)
        return False


def clean_up_folder(folder_path):
    """Recursively removes a folder and its contents."""
    if os.path.exists(folder_path):
        shutil.rmtree(folder_path)


def clean_temp_on_startup():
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


def create_workspace():
    """Creates a unique directory within TEMP_DIR for a single request."""
    workspace_id = str(uuid.uuid4())
    path = os.path.join(config.TEMP_DIR, workspace_id)
    os.makedirs(path, exist_ok=True)
    return path


def get_branded_filename(emoji_id, ext):
    """Generates a branded filename: @TezEmojiBot_ID.ext"""
    clean_id = str(emoji_id).replace("-", "_")
    return f"{config.BOT_USERNAME}_{clean_id}.{ext}"
