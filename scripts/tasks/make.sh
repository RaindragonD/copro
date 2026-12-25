#!/usr/bin/env bash
# The task wall, from the solved plans to `videos/tasks/`: about 10 minutes on two GPUs.
set -euo pipefail
cd "$(dirname "$0")/../../.."
.venv/bin/python website/scripts/tasks/scenes.py | tee /dev/stderr | cut -d' ' -f1 > runs/website_tasks/names.txt
nl -v0 runs/website_tasks/names.txt | xargs -P6 -L1 sh -c \
  'CUDA_VISIBLE_DEVICES=$(($0 % 2)) blender -b --python-exit-code 1 -P website/scripts/tasks/render.py -- $1 > runs/website_tasks/logs/$1.log 2>&1'
.venv/bin/python website/scripts/tasks/encode.py
