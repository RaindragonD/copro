# /// script
# requires-python = ">=3.11"
# dependencies = ["torch", "torchvision", "transformers", "accelerate", "numpy", "pillow"]
# ///
"""Brings out the hand and the object in a grasping video: the rest is blurred and faded.

uv run scripts/highlight.py name input output

SAM 2 tracks each of them through the video from the points in MARKS, given in the pixels of the
levelled 960x720 video.
"""

import subprocess
import sys

import numpy as np
import torch
import torch.nn.functional as F
from transformers import Sam2VideoModel, Sam2VideoProcessor

# By video and by what is tracked: {frame: (points on it, points off it)}. The person's hand is the
# one that tests the grasp.
MARKS = {
    "mug": {
        "hand": {
            0: ([(240, 322), (405, 382), (345, 218), (450, 262)], [(90, 105), (360, 150)]),
            180: ([(405, 401), (524, 423), (502, 498), (465, 304), (584, 356)], [(122, 192), (226, 244), (301, 296)]),
        },
        "object": {0: ([(712, 495), (705, 412), (582, 455)], [])},
        "person": {319: ([(753, 136), (842, 121), (679, 239), (951, 53)], [(679, 313)])},
    },
    "pan": {
        "hand": {
            0: ([(435, 67), (412, 108), (540, 75), (517, 30)], [(810, 45), (667, 45), (735, 37), (885, 45), (465, 225)]),
            45: ([(546, 80), (399, 154), (517, 139)], [(842, 65), (694, 80), (740, 60)]),
            130: ([(432, 320), (380, 380), (365, 410), (474, 395)], [(574, 209), (551, 261), (492, 149)]),
            316: ([(419, 142), (359, 186), (367, 246), (456, 209)], [(575, 37), (620, 127), (516, 119)]),
        },
        "object": {0: ([(480, 600), (397, 345), (660, 630)], [])},
        "person": {225: ([(650, 313), (546, 440), (871, 195), (567, 283)], [(340, 372)])},
    },
    "bowl": {
        "hand": {
            0: ([(405, 142), (292, 172), (255, 262), (465, 210), (315, 255)], [(780, 150), (247, 345), (240, 75)]),
            110: ([(264, 372), (241, 477), (264, 566), (308, 603), (338, 432), (323, 514)], [(360, 104), (256, 238), (316, 261), (189, 350)]),
            254: ([(186, 152), (223, 234), (246, 279), (290, 331), (276, 137), (290, 197)], [(208, 33), (335, 55), (246, 360)]),
        },
        "object": {0: ([(405, 600), (405, 547)], [])},
    },
    "plate": {
        "hand": {
            0: ([(247, 75), (255, 195), (300, 262), (360, 240)], [(435, 330), (435, 150)]),
            210: ([(285, 428), (322, 524), (359, 547), (359, 420), (419, 495)], [(307, 130), (232, 264), (337, 256), (322, 323)]),
            504: ([(197, 234), (264, 331), (323, 338), (279, 219), (375, 286)], [(167, 25), (92, 92), (226, 63), (212, 130)]),
        },
        "object": {0: ([(525, 600), (352, 600), (705, 585)], [])},
        "person": {432: ([(768, 393), (724, 452), (930, 363)], [(443, 319)])},
    },
    "marker": {
        "hand": {
            0: ([(285, 75), (180, 195), (262, 240), (435, 52), (472, 142), (427, 232)], [(630, 30), (660, 45), (540, 60), (127, 180)]),
            23: ([(428, 266), (236, 413), (428, 384)], [(812, 177), (650, 103), (783, 44)]),
            75: ([(477, 334), (358, 386), (298, 490), (350, 468), (521, 445), (395, 535)], [(857, 326), (723, 244), (685, 334), (641, 170), (894, 110)]),
            163: ([(471, 51), (367, 118), (285, 229), (329, 215), (538, 177), (411, 267)], [(888, 66), (746, 95), (650, 51)]),
        },
        "object": {0: ([(330, 622), (240, 675), (420, 577)], [])},
    },
    "scissors": {
        "hand": {0: ([(660, 60), (510, 105), (442, 210), (705, 165), (510, 232)], [(915, 60), (397, 180)])},
        "object": {0: ([(300, 645), (412, 585), (427, 502), (600, 480), (532, 547)], [])},
    },
}
BLUR = 6  # px
GREY = 0.4  # of the background's colour taken away
WHITE = 0.25  # of white mixed into it

MODEL = "facebook/sam2.1-hiera-large"


def track(session, marks):
    """How surely each pixel is on the marked thing, by frame."""
    session.reset_inference_session()
    for frame, (on, off) in marks.items():
        processor.add_inputs_to_inference_session(
            session, frame_idx=frame, obj_ids=1,
            input_points=[[[list(point) for point in on + off]]], input_labels=[[[1] * len(on) + [0] * len(off)]],
        )
        model(inference_session=session, frame_idx=frame)
    sure = torch.zeros(len(frames), 1, *frames.shape[1:3], device="cuda")
    for backwards in (True, False):
        for output in model.propagate_in_video_iterator(session, start_frame_idx=min(marks), reverse=backwards):
            mask = processor.post_process_masks([output.pred_masks], [frames.shape[1:3]], binarize=False)[0]
            sure[output.frame_idx] = mask[0].float().sigmoid()
    return sure


def blur(images, sigma):
    reach = round(3 * sigma)
    kernel = torch.exp(-((torch.arange(-reach, reach + 1, device="cuda") / sigma) ** 2) / 2)
    kernel = (kernel / kernel.sum()).expand(images.shape[1], 1, 1, -1)
    images = F.conv2d(F.pad(images, (reach, reach, 0, 0), mode="replicate"), kernel, groups=images.shape[1])
    return F.conv2d(F.pad(images, (0, 0, reach, reach), mode="replicate"), kernel.mT, groups=images.shape[1])


def highlight(images, sure):
    front = blur(((sure - 0.35) / 0.3).clamp(0, 1), 1)
    # The background is blurred without the foreground, which would bleed into it.
    back = 1 - F.max_pool2d(((sure - 0.1) / 0.3).clamp(0, 1), 7, 1, 3)
    behind = blur(images * back, BLUR) / blur(back, BLUR).clamp(1e-3)
    behind = behind.lerp(behind.mean(1, keepdim=True), GREY)
    return behind.lerp(torch.ones_like(behind), WHITE).lerp(images, front)


name, source, target = sys.argv[1:]
pixels = subprocess.run(
    ["ffmpeg", "-v", "error", "-i", source, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True
).stdout
frames = np.frombuffer(pixels, np.uint8).reshape(-1, 720, 960, 3)
processor = Sam2VideoProcessor.from_pretrained(MODEL)
model = Sam2VideoModel.from_pretrained(MODEL, dtype=torch.bfloat16).cuda().eval()

with torch.inference_mode():
    session = processor.init_video_session(
        video=list(frames), inference_device="cuda", processing_device="cpu", video_storage_device="cpu", dtype=torch.bfloat16
    )
    sure = torch.stack([track(session, marks) for marks in MARKS[name].values()]).amax(0)
    # Steadied over three frames.
    sure = F.avg_pool1d(F.pad(sure.flatten(1).T[:, None], (1, 1), mode="replicate"), 3, 1)[:, 0].T.view_as(sure)
    result = []
    for part, part_sure in zip(np.array_split(frames, len(frames) // 16), sure.tensor_split(len(frames) // 16)):
        images = torch.from_numpy(part.copy()).cuda().permute(0, 3, 1, 2).float() / 255
        result.append((highlight(images, part_sure) * 255).round().byte().permute(0, 2, 3, 1).cpu().numpy())

subprocess.run(
    ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-r", "30", "-s", "960x720", "-i", "-",
     "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "ffv1", target],
    input=np.concatenate(result).tobytes(), check=True,
)
