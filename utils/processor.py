import gzip
import zipfile
import os
import shutil
import uuid
import numpy as np
from PIL import Image
import imageio
from rlottie_python import LottieAnimation
import config

def process_tgs(tgs_path, json_path, output_zip):
    """
    Decompresses TGS (Gzip) to JSON and packages both into a ZIP.
    """
    try:
        # 1. Extract JSON from TGS
        with gzip.open(tgs_path, 'rb') as f_in:
            with open(json_path, 'wb') as f_out:
                shutil.copyfileobj(f_in, f_out)
        
        # 2. Create ZIP archive
        with zipfile.ZipFile(output_zip, 'w', zipfile.ZIP_DEFLATED) as zipf:
            zipf.write(tgs_path, os.path.basename(tgs_path))
            zipf.write(json_path, os.path.basename(json_path))
            
        return True
    except Exception as e:
        print(f"Error processing files: {e}")
        return False

def export_to_raster(tgs_path, gif_path, webp_path):
    """
    Converts TGS to animated GIF and WEBP formats using rlottie-python.
    """
    try:
        anim = LottieAnimation.from_tgs(tgs_path)
        anim.save_animation(gif_path)
        anim.save_animation(webp_path)
        return True
    except Exception as e:
        print(f"Error converting to raster: {e}")
        return False

def render_to_video(tgs_path, mp4_path):
    """
    Converts TGS to MP4 video using imageio and rlottie.
    """
    try:
        anim = LottieAnimation.from_tgs(tgs_path)
        
        # Get metadata
        # We assume standard 512x512 for stickers
        width, height = 512, 512 
        total_frames = anim.lottie_animation_get_totalframe()
        fps = anim.lottie_animation_get_framerate() or 60
        
        with imageio.get_writer(mp4_path, fps=fps, codec='libx264', pixelformat='yuv420p') as writer:
            for i in range(total_frames):
                # Render frame
                buffer = anim.lottie_animation_render(frame_num=i)
                # Convert buffer (BGRA) to RGBA then to RGB for MP4
                im = Image.frombuffer("RGBA", (width, height), buffer, "raw", "BGRA")
                # Add background for MP4 (white or black) since it doesn't support alpha
                bg = Image.new("RGB", im.size, (255, 255, 255))
                bg.paste(im, mask=im.split()[3]) # Use Alpha channel as mask
                writer.append_data(np.array(bg))
                
        return True
    except Exception as e:
        print(f"Error rendering to video: {e}")
        return False

def clean_up_folder(folder_path):
    """Recursively removes a folder and its contents."""
    if os.path.exists(folder_path):
        shutil.rmtree(folder_path)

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
