# CoPro website

The project page, a plain static site served by GitHub Pages from the root of `main`.

```text
index.html                         the page: real tool use and in-hand manipulation, the contact process and
                                   the method in five steps on the hammer, real functional grasping, the simulated tasks
style.css                          layout, the paper's p292 palette, animation
icons.svg, mit.svg                 the real tasks' icons (Phosphor, and two of ours); MIT's logo, from web.mit.edu
main.js                            AV1 or H.264 sources, scroll reveal, in-view playback, tabs, the
                                   scroll off the landing, floating menu, the method's steps
process.js                         the stages behind a policy, opened by their links: step bar and contact labels
tasks.js                           the wall of simulated tasks and its player
scripts/encode.sh [part]           cuts and encodes videos/ (or those whose path has part)
scripts/upscale.py                 enlarges the screw's close-up 4x with SwinIR, a learned upscaler, for encode.sh
scripts/highlight.py               blurs and fades what is not the hand or the object in a grasping video, tracked
                                   with SAM 2 from points marked in the script, for encode.sh
scripts/tasks/make.sh              renders and encodes videos/tasks/ from the solved plans in ../runs/plans/
raw_videos/                        the recordings as taken (HDR, git-ignored)
videos/highlights/<task>{.av1,}.mp4  the hammering trials, 8x after 25 s, counted; a minute of marker spinning,
                                   its middle at 4x with the recording's clock; screwing,
                                   16x once on the screw, with an upscaled close-up
videos/grasping/<object>{.av1,}.mp4  functional grasps, 4:3, levelled, close on the hand, its
                                   background blurred
videos/process/<task>-{process,plan,policy}{.av1,}.mp4  renders of the hammer and the marker
videos/process/<task>.json         their steps' times and texts, and each contact's state and place by frame
videos/process/hammer-<step>.jpg   the hammer at rest in each step
videos/tasks/<task>{.av1,}.mp4, .jpg  each simulated task's solved plan, and its last picture
videos/tasks/tasks.json            their groups, names and strategies
```

`index.html` asks for the style and the scripts by version (`?v=26`): raise it when one changes, so
that no browser shows the new page with an old script it has kept.

Each video is AV1 (`.av1.mp4`), served where the browser decodes it, and H.264 (`.mp4`)
for the rest. The HDR recordings are converted to SDR BT.709.

Re-encode after changing a recording or a cut (needs ffmpeg with zimg, libx264 and libaom,
and for the screw and the grasps uv and a GPU; about 15 minutes):

```sh
scripts/encode.sh
```

`videos/process/` is not made by `encode.sh` but in the project's main folder, by
`runs/legacy/visualizations/web.py <task>` (see `runs/legacy/README.md`).

`videos/tasks/` is made by `scripts/tasks/make.sh`, with Blender and the project's
environment, for every simulated task whose plan meets its objective.

Preview locally:

```sh
python3 -m http.server 8002
```
