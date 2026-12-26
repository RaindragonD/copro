# /// script
# requires-python = ">=3.11"
# dependencies = ["torch", "torchvision", "spandrel", "numpy"]
# ///
"""Enlarges a video 4x with SwinIR (its real-world GAN model), frame by frame on the GPU.

uv run scripts/upscale.py input output
"""

import subprocess
import sys

import numpy as np
import torch
from spandrel import ModelLoader

WEIGHTS = (
    "https://github.com/JingyunLiang/SwinIR/releases/download/v0.0/"
    "003_realSR_BSRGAN_DFOWMFC_s64w8_SwinIR-L_x4_GAN.pth"
)

source, target = sys.argv[1:]
width, height, rate = subprocess.run(
    ["ffprobe", "-v", "error", "-select_streams", "v", "-of", "csv=p=0",
     "-show_entries", "stream=width,height,r_frame_rate", source],
    capture_output=True, check=True, text=True,
).stdout.strip().split(",")
pixels = subprocess.run(
    ["ffmpeg", "-v", "error", "-i", source, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
    capture_output=True, check=True,
).stdout
frames = torch.from_numpy(np.frombuffer(pixels, np.uint8).reshape(-1, int(height), int(width), 3).copy())
frames = frames.cuda().permute(0, 3, 1, 2).float() / 255

model = ModelLoader(device="cuda").load_from_state_dict(torch.hub.load_state_dict_from_url(WEIGHTS)).eval()
with torch.inference_mode():
    large = torch.cat([(model(batch).clamp(0, 1) * 255).round().byte().cpu() for batch in frames.split(4)])

subprocess.run(
    ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-r", rate,
     "-s", f"{large.shape[3]}x{large.shape[2]}", "-i", "-",
     "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "ffv1", target],
    input=large.permute(0, 2, 3, 1).contiguous().numpy().tobytes(), check=True,
)
