"""Trusted standalone script run by Blender in a temporary working directory."""

from pathlib import Path
import bpy
from mathutils import Vector

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(Path("model.glb").resolve()))
scene = bpy.context.scene
bpy.ops.object.camera_add(location=(2.4, -4, 0.99))
cam = bpy.context.object
cam.rotation_euler = (
    (Vector((0, 0, 0.99)) - cam.location).to_track_quat("-Z", "Y").to_euler()
)
cam.data.type = "ORTHO"
cam.data.ortho_scale = 2.3
scene.camera = cam
for position, power, size in [((-2, -3, 4), 420, 3), ((2, 1, 3), 550, 2)]:
    bpy.ops.object.light_add(type="AREA", location=position)
    lamp = bpy.context.object
    lamp.data.energy = power
    lamp.data.shape = "DISK"
    lamp.data.size = size
    lamp.rotation_euler = (
        (Vector((0, 0, 1)) - lamp.location).to_track_quat("-Z", "Y").to_euler()
    )
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 8
scene.cycles.use_denoising = False
scene.render.resolution_percentage = 100
scene.render.resolution_x = 256
scene.render.resolution_y = 256
scene.render.film_transparent = True
scene.render.filepath = str(Path("preview.png").resolve())
bpy.ops.render.render(write_still=True)
