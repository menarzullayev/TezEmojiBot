import gzip
import zipfile
import os
import shutil
import uuid
import subprocess
import numpy as np
from PIL import Image
import imageio
from rlottie_python import LottieAnimation
import config
from loguru import logger


def detect_sticker_type(file_path: str) -> str:
    """Detects sticker format by reading magic bytes.
    Returns: 'tgs' for Lottie/gzip, 'webm' for video stickers."""
    with open(file_path, 'rb') as f:
        header = f.read(4)
    if header[:2] == b'\x1f\x8b':
        return 'tgs'
    return 'webm'


def process_webm_to_raster(input_path, gif_path, webp_path):
    """Converts WEBM to GIF and WEBP using FFmpeg."""
    try:
        # Convert to GIF
        subprocess.run([
            'ffmpeg', '-y', '-i', input_path,
            '-vf', 'fps=15,scale=512:-1:flags=lanczos,split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse',
            gif_path
        ], check=True, capture_output=True)

        # Convert to WebP
        subprocess.run([
            'ffmpeg', '-y', '-i', input_path,
            '-vf', 'fps=15,scale=512:-1:flags=lanczos',
            '-loop', '0', webp_path
        ], check=True, capture_output=True)

        return True
    except subprocess.CalledProcessError as e:
        logger.error("FFmpeg raster error: {}", e.stderr.decode())
        return False
    except Exception as e:
        logger.error("WebM raster error: {}", e)
        return False


def process_webm_to_video(input_path, mp4_path):
    """Converts WEBM to MP4 using FFmpeg (adding white background for compatibility)."""
    try:
        # We overlay the transparent WebM on a white background
        subprocess.run([
            'ffmpeg', '-y', '-i', input_path,
            '-vf', "pad=ceil(iw/2)*2:ceil(ih/2)*2,format=yuv420p",
            '-c:v', 'libx264', '-crf', '20', '-an',
            mp4_path
        ], check=True, capture_output=True)
        return True
    except subprocess.CalledProcessError as e:
        logger.error("FFmpeg video error: {}", e.stderr.decode())
        return False
    except Exception as e:
        logger.error("WebM video error: {}", e)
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
    """Converts TGS to animated GIF and WEBP formats."""
    try:
        anim = LottieAnimation.from_tgs(tgs_path)
        width = anim.lottie_animation_get_size()[0] or 512
        height = anim.lottie_animation_get_size()[1] or 512
        fps = anim.lottie_animation_get_framerate() or 30
        total_frames = anim.lottie_animation_get_totalframe()

        logger.debug("Raster eksport: {}x{}, {} kadr, {} fps", width, height, total_frames, fps)

        anim.save_animation(
            gif_path,
            fps=min(fps, 50),
            frame_num_start=0,
            frame_num_end=total_frames - 1,
            width=width,
            height=height,
        )

        anim.save_animation(
            webp_path,
            fps=fps,
            frame_num_start=0,
            frame_num_end=total_frames - 1,
            width=width,
            height=height,
        )

        if not os.path.exists(gif_path) or os.path.getsize(gif_path) == 0:
            raise RuntimeError(f"GIF fayl yaratilmadi: {gif_path}")
        if not os.path.exists(webp_path) or os.path.getsize(webp_path) == 0:
            raise RuntimeError(f"WebP fayl yaratilmadi: {webp_path}")

        logger.debug("GIF: {} bayt, WebP: {} bayt",
                      os.path.getsize(gif_path), os.path.getsize(webp_path))
        return True
    except Exception as e:
        logger.error("Raster konvertatsiyada xato: {}", e)
        return False


def render_to_video(tgs_path, mp4_path):
    """Converts TGS to MP4 video using imageio and rlottie."""
    try:
        anim = LottieAnimation.from_tgs(tgs_path)

        width = anim.lottie_animation_get_size()[0] or 512
        height = anim.lottie_animation_get_size()[1] or 512
        width = width if width % 2 == 0 else width + 1
        height = height if height % 2 == 0 else height + 1

        total_frames = anim.lottie_animation_get_totalframe()
        fps = anim.lottie_animation_get_framerate() or 30

        logger.debug("Video render: {}x{}, {} kadr", width, height, total_frames)

        with imageio.get_writer(mp4_path, fps=fps, codec='libx264', pixelformat='yuv420p') as writer:
            for i in range(total_frames):
                buffer = anim.lottie_animation_render(frame_num=i, width=width, height=height)
                im = Image.frombuffer("RGBA", (width, height), buffer, "raw", "BGRA")
                bg = Image.new("RGB", im.size, (255, 255, 255))
                bg.paste(im, mask=im.split()[3])
                writer.append_data(np.array(bg))

        if not os.path.exists(mp4_path) or os.path.getsize(mp4_path) == 0:
            raise RuntimeError(f"MP4 fayl yaratilmadi: {mp4_path}")

        logger.debug("MP4: {} bayt", os.path.getsize(mp4_path))
        return True
    except Exception as e:
        logger.error("Video renderlashda xato: {}", e)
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
