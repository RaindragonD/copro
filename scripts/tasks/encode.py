"""The task wall's clips from the frames of `render.py`:

    ~/contact_process/.venv/bin/python encode.py

Writes `videos/tasks/<task>{.av1,}.mp4` and its last picture `<task>.jpg`, on the page's
white, and `videos/tasks/tasks.json`: each task's group, name and strategy.
"""

import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

SITE = Path(__file__).resolve().parents[2]
RUNS = SITE.parent / "runs/website_tasks"
OUT = SITE / "videos/tasks"
TITLES = {  # where the task's own title is not how the page would name it
    "screwdriver_power_grip": "Screwdriver, pinch to power grip",
    "bottle_bbq": "Barbecue sauce",
    "can_tomato_sauce": "Tomato sauce can",
    "carton_milk": "Milk carton",
    "food_waffles": "Waffle box",
    "bowl": "Bowl",
    "dino_toy": "Toy dinosaur",
    "whiteboard_marker": "Whiteboard marker",
    "dumbbell_5lb": "Dumbbell",
    "spoon_wooden": "Wooden spoon",
    "plate_bamboo": "Bamboo plate",
    "coffee_pot": "Coffee pot",
}
FADE = 36  # pixels over which a shadow that leaves the picture fades out
COMMON = (
    "-pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv -movflags +faststart"
).split()


def picture(file):
    """A frame on white. The denoiser leaves traces of shadow far from the subject: the
    faintest is dropped."""
    pixels = np.asarray(Image.open(file)).astype(float)
    cover = np.clip((pixels[..., 3:] - 6) / 249, 0, 1)
    height, width = cover.shape[:2]
    edge = np.minimum(np.arange(width), np.arange(width)[::-1])[None, :]
    edge = np.minimum(edge, np.arange(height)[::-1][:, None])
    shadow = pixels[..., :3].max(-1, keepdims=True) < 2  # the floor's shadow is pure black
    cover = np.where(shadow, cover * np.clip(edge / FADE, 0, 1)[..., None], cover)
    return (255 - cover * (255 - pixels[..., :3])).round().astype(np.uint8)


def clip(name):
    facts = json.loads((RUNS / f"scenes/{name}.json").read_text())
    files = sorted((RUNS / f"frames/{name}").glob("*.png"))
    assert len(files) == facts["frames"], (name, len(files), facts["frames"])
    width, height = facts["camera"]["size"]
    writer = subprocess.Popen(
        [*"ffmpeg -v error -y -f rawvideo -pix_fmt rgb24".split(), "-s", f"{width}x{height}", "-r", str(facts["fps"]), "-i", "-",
         "-filter_complex", "scale=in_range=pc:out_range=tv:out_color_matrix=bt709,split[a][b]",
         "-map", "[a]", *"-c:v libx264 -preset slow -crf 20".split(), *COMMON, OUT / f"{name}.mp4",
         "-map", "[b]", *"-c:v libaom-av1 -crf 30 -b:v 0 -cpu-used 6 -row-mt 1".split(), *COMMON, OUT / f"{name}.av1.mp4"],
        stdin=subprocess.PIPE,
    )  # fmt: skip
    for index, file in enumerate(files):
        pixels = picture(file)
        writer.stdin.write(pixels.tobytes())
        if index == len(files) - 1:  # the wall shows each task done
            Image.fromarray(pixels).resize((352, 304), Image.LANCZOS).save(OUT / f"{name}.jpg", quality=86)
    writer.stdin.close()
    assert writer.wait() == 0, name
    return dict(name=name, group=facts["group"], title=TITLES.get(name, facts["title"]), strategy=" ".join(facts["strategy"].split()))


OUT.mkdir(parents=True, exist_ok=True)
names = (RUNS / "names.txt").read_text().split()
with ThreadPoolExecutor(6) as pool:
    entries = list(pool.map(clip, names))
(OUT / "tasks.json").write_text(json.dumps(entries, indent=1, ensure_ascii=False))
