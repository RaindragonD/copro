"""One task's frames as transparent PNGs, run by Blender on the scenes of `scenes.py`:

    blender -b --python-exit-code 1 -P render.py -- <task> [every nth frame]

The look is that of the paper's renders (`paper/tools/render.py`): a matte light-grey hand,
darker pads, the object in its texture, soft light from a key, a fill and a rim, a floor that
only catches shadows.
"""

import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = Path(__file__).resolve().parents[3] / "runs/website_tasks"
COLOURS = dict(hand=(0.40, 0.42, 0.45, 1), pad=(0.06, 0.065, 0.075, 1))
SAMPLES = 32


def material(name, colour=None, roughness=0.6, texture=None):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    made = bpy.data.materials.new(name)
    made.use_nodes = True
    nodes, links = made.node_tree.nodes, made.node_tree.links
    shader = nodes["Principled BSDF"]
    shader.inputs["Roughness"].default_value = roughness
    if texture:
        image = nodes.new("ShaderNodeTexImage")
        image.image = bpy.data.images.load(texture)
        links.new(image.outputs["Color"], shader.inputs["Base Color"])
    else:
        shader.inputs["Base Color"].default_value = colour
    return made


def made(item):
    """The Blender object of a part, its frame the part's."""
    if item["kind"] == "fixture":
        if item["shape"] == "cylinder":
            bpy.ops.mesh.primitive_cylinder_add(radius=item["radius"], depth=item["height"], vertices=48)
        else:
            bpy.ops.mesh.primitive_cube_add(size=1, scale=item["size"])
            bpy.ops.object.transform_apply(scale=True)
        obj = bpy.context.active_object
        colour = (*(value**2.2 for value in item["rgb"]), 1)
        obj.data.materials.append(material(str(item["rgb"]), colour, 0.35))
    else:
        bpy.ops.wm.obj_import(filepath=item["mesh"], forward_axis="Y", up_axis="Z")
        obj = bpy.context.selected_objects[0]
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.shade_smooth_by_angle(angle=0.6)
        obj.data.materials.clear()
        if item["kind"] == "object":
            obj.data.materials.append(material("object", roughness=0.45, texture=item["texture"]))
        else:
            obj.data.materials.append(material(item["kind"], COLOURS[item["kind"]]))
    obj.rotation_mode = "QUATERNION"
    return obj


def lights(target, size):
    for name, offset, energy, scale in (
        ("key", (-0.25, -0.35, 1.5), 14.0, 1.2),
        ("fill", (1.2, -0.4, 0.5), 4.2, 1.5),
        ("rim", (0.3, 1.2, 0.9), 5.25, 0.8),
    ):
        data = bpy.data.lights.new(name, "AREA")
        data.energy, data.size, data.use_shadow = energy * (size / 0.264) ** 2, scale * size, name == "key"
        obj = bpy.data.objects.new(name, data)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = Vector(target) + 3 * size * Vector(offset)
        obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def setup(view, floor):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    preferences = bpy.context.preferences.addons["cycles"].preferences
    preferences.compute_device_type = "OPTIX"
    preferences.get_devices()
    for device in preferences.devices:
        device.use = device.type == "OPTIX"
    scene.cycles.device = "GPU"
    scene.cycles.samples = SAMPLES
    scene.cycles.use_denoising = True
    scene.cycles.denoising_use_gpu = True
    scene.render.use_persistent_data = True
    scene.render.film_transparent = True
    scene.render.resolution_x, scene.render.resolution_y = view["size"]
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "Standard"
    world = bpy.data.worlds.new("world")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (1, 1, 1, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.45
    scene.world = world
    data = bpy.data.cameras.new("camera")
    data.lens, data.sensor_fit, data.sensor_height = view["lens_mm"], "VERTICAL", 36
    obj = bpy.data.objects.new("camera", data)
    scene.collection.objects.link(obj)
    obj.matrix_world = Matrix.Translation(view["position"]) @ Matrix(view["matrix"]).to_4x4()
    scene.camera = obj
    if floor:
        bpy.ops.mesh.primitive_plane_add(size=8)
        bpy.context.active_object.is_shadow_catcher = True


name, *step = sys.argv[sys.argv.index("--") + 1 :]
facts = json.loads((HERE / f"scenes/{name}.json").read_text())
tracks = dict(np.load(HERE / f"scenes/{name}.npz"))
bpy.ops.wm.read_factory_settings(use_empty=True)
setup(facts["camera"], facts["floor"])
lights(facts["camera"]["target"], max(0.3, facts["camera"]["across"]))
parts = [made(item) for item in facts["items"]]
for frame in range(0, facts["frames"], int(step[0]) if step else 1):
    for index, obj in enumerate(parts):
        obj.location = tracks["position"][frame, index]
        x, y, z, w = tracks["turn"][frame, index]
        obj.rotation_quaternion = Quaternion((w, x, y, z))
    bpy.context.scene.render.filepath = str(HERE / f"frames/{name}/{frame:05d}.png")
    bpy.ops.render.render(write_still=True)
