"""The solved plans of the simulated tasks as moving parts Blender can draw (`render.py`):

    cd ~/contact_process && .venv/bin/python website/scripts/tasks/scenes.py [task ...]

Each plan of `runs/plans/` that meets its task's objective (margin at zero or above) becomes
`runs/website_tasks/scenes/<task>.{npz,json}`: the hand, the object and any fixture by frame,
from where the hand nears the object to a second after it comes to rest, and one camera that
holds all of it. The camera looks the way the paper's picture of the task does, if it has one.
"""

import json
import sys
from pathlib import Path

import mujoco
import numpy as np
import trimesh
from scipy.spatial.transform import Rotation

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import tasks  # noqa: E402
from sim.poses import pose  # noqa: E402

OUT = ROOT / "runs/website_tasks"
GROUPS = ("in_hand", "grasping", "tool_use")
SIZE = (704, 608)
LENS, SENSOR = 60, 36  # mm, the sensor's height
NEAR = 0.17  # m from the palm to the object where a clip starts
REST = 1.0  # s of rest a clip ends with
PAD = (0.06, 0.065, 0.075)
BOX = (-0.65, 0.70, -0.30)  # the box, which the paper does not show, from the hand's open side
VIEW = (-0.535, -0.654, -0.535)  # any other task the paper does not show


def direction(task):
    spec = ROOT / f"paper/tools/benchmark/{task.name}.json"
    if spec.exists():
        return json.loads(spec.read_text())["render"]["direction"]
    return BOX if task.name == "box_gaiting" else VIEW


def posed(task, plan):
    """The hand's visual meshes, and their world positions and turns by frame."""
    model = mujoco.MjModel.from_xml_path(str(task.hand.model))
    data = mujoco.MjData(model)
    geoms = [g for g in range(model.ngeom) if model.geom_contype[g] == 0]
    wrists = [w["pose"] for w in plan["wrist"]] if plan["wrist"] else [pose(task.initial["wrist"])]
    wrists = np.broadcast_to(np.array(wrists), (len(plan["joints"]), 7))
    local = np.zeros((len(wrists), len(geoms), 3))
    turns = np.zeros((len(wrists), len(geoms), 3, 3))
    for frame, joints in enumerate(plan["joints"]):
        data.qpos[:] = joints
        mujoco.mj_kinematics(model, data)
        local[frame] = data.geom_xpos[geoms]
        turns[frame] = data.geom_xmat[geoms].reshape(-1, 3, 3)
    carried = Rotation.from_quat(wrists[:, 3:]).as_matrix()
    places = wrists[:, None, :3] + np.einsum("fij,fgj->fgi", carried, local)
    turns = np.einsum("fij,fgjk->fgik", carried, turns)
    items = []
    for geom in geoms:
        mesh = model.geom_dataid[geom]
        file = OUT / f"meshes/hand_{mesh}.obj"
        if not file.exists():
            vertex, face = model.mesh_vertadr[mesh], model.mesh_faceadr[mesh]
            trimesh.Trimesh(
                model.mesh_vert[vertex : vertex + model.mesh_vertnum[mesh]],
                model.mesh_face[face : face + model.mesh_facenum[mesh]],
                process=False,
            ).export(file)
        soft = model.geom_rgba[geom][1] > 0.99  # the elastomer pads are the model's green parts
        items.append(dict(kind="pad" if soft else "hand", mesh=str(file)))
    return items, places, turns


def fixtures(task):
    """The supports that are drawn, those other than the floor."""
    return [s for s in task.supports if s["name"] != "floor"]


def camera(task, points):
    """A camera along the task's direction, as near as holds every point (n, 3)."""
    forward = np.array(direction(task)) / np.linalg.norm(direction(task))
    right = np.cross(forward, [0, 0, 1])
    right /= np.linalg.norm(right)
    turn = np.stack([right, np.cross(right, forward), -forward], axis=1)
    seen = points @ turn
    middle = (seen.max(0) + seen.min(0)) / 2
    x, y, toward = (seen - middle).T
    high = SENSOR / 2 / LENS
    wide = high * SIZE[0] / SIZE[1]
    distance = 1.06 * max((np.abs(x) / wide + toward).max(), (np.abs(y) / high + toward).max())
    target = turn @ middle
    return dict(
        size=SIZE,
        position=(target - distance * forward).tolist(),
        matrix=turn.tolist(),
        target=target.tolist(),
        lens_mm=LENS,
        across=float(np.ptp(seen[:, :2], axis=0).max()),
    )


def main(name):
    task = next(tasks.load(p) for p in tasks.paths() if p.parent.name == name)
    plan = json.loads((ROOT / f"runs/plans/{name}.json").read_text())
    items, places, turns = posed(task, plan)
    objects = np.array(plan["object"])
    data = task.objects[0]
    shape = trimesh.load(data["root"] / data["visual"], force="mesh")
    corners = trimesh.bounds.corners(shape.bounds)
    turned = Rotation.from_quat(objects[:, 3:]).as_matrix()
    boxes = objects[:, None, :3] + np.einsum("fij,cj->fci", turned, corners)

    apart = np.linalg.norm(places[:, 0] - objects[:, :3], axis=1)  # the palm is the first part
    first = int(np.argmax(apart < max(NEAR, apart.min() + 0.04)))
    away = np.linalg.norm(boxes - boxes[-1], axis=2).max(1) > 0.004
    last = min(len(objects), int(np.flatnonzero(away)[-1]) + 1 + round(REST / plan["dt"]))
    keep = slice(first, last)

    position = np.concatenate([objects[keep, None, :3], places[keep]], axis=1)
    turn = np.concatenate([turned[keep, None], turns[keep]], axis=1)
    looks = [dict(kind="object", mesh=str(data["root"] / data["visual"]), texture=str(data["root"] / data["texture"]))]
    items = looks + items
    for support in fixtures(task):
        items.append(dict(kind="fixture", **{k: support[k] for k in ("shape", "size", "radius", "height", "rgb") if k in support}))
        still = np.broadcast_to(support["position"], (len(position), 1, 3))
        position = np.concatenate([position, still], axis=1)
        turn = np.concatenate([turn, np.broadcast_to(np.eye(3), (len(turn), 1, 3, 3))], axis=1)
    hand = places[keep].reshape(-1, 3)
    spread = np.concatenate([hand + step for step in 0.034 * np.vstack([np.eye(3), -np.eye(3)])])
    points = np.concatenate([boxes[keep].reshape(-1, 3), spread])
    quaternion = Rotation.from_matrix(turn.reshape(-1, 3, 3)).as_quat().reshape(*turn.shape[:2], 4)
    np.savez_compressed(OUT / f"scenes/{name}.npz", position=position, turn=quaternion)
    facts = dict(items=items, frames=len(position), fps=round(1 / plan["dt"]), floor=task.scene == "arm")
    facts |= dict(camera=camera(task, points), title=task.title, group=task.group, strategy=task.strategy)
    (OUT / f"scenes/{name}.json").write_text(json.dumps(facts))
    print(name, len(position), "frames of", len(objects), flush=True)


solved = [
    path.parent.name
    for path in tasks.paths()
    if path.parent.parent.name in GROUPS
    and json.loads((ROOT / f"runs/plans/{path.parent.name}.json").read_text())["margin"] >= 0
]
for folder in ("scenes", "meshes", "frames", "logs"):
    (OUT / folder).mkdir(parents=True, exist_ok=True)
for name in sys.argv[1:] or solved:
    main(name)
