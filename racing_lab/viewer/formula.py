"""Build an original Z-up, rear-axle-origin formula car using Blender bpy 5.3.1."""

import json
import sys
from math import cos, pi, sin
from pathlib import Path

import bpy
from mathutils import Vector

detail = "--m11" in sys.argv
asset = "formula11" if detail else "formula"
out = Path(__file__).resolve().parent / "dist"
out.mkdir(exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
palette = {
    "paint": "bcff38",
    "carbon": "141921",
    "metal": "939fae",
    "visor": "174675",
    "tyre": "18191c",
    "white": "ffffff",
    "lamp": "ff2917",
}
if detail:
    palette.update(paint="fa4224", gold="ffc330", trim="101826")
materials = {}
for key, color in palette.items():
    m = bpy.data.materials.new(key)
    m.diffuse_color = tuple((c / 255) ** 2.2 for c in bytes.fromhex(color)) + (1.0,)
    m.metallic = 0.65 if key in ("paint", "metal", "visor") else 0.08
    m.roughness = 0.72 if key == "tyre" else 0.3
    materials[key] = m


def finish(name, mat, bevel=0):
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(materials[mat])
    if bevel:
        mod = obj.modifiers.new("Fillet", "BEVEL")
        mod.width = bevel
        mod.segments = 3
        bpy.ops.object.modifier_apply(modifier=mod.name)
    for face in obj.data.polygons:
        face.use_smooth = len(face.vertices) <= 4
    return obj


def loft(name, rings, mat="paint", side=0):
    # Rings specify longitudinal station, center height, half-width and half-height.
    n = 20
    verts = [
        (x, side + w * cos(i * pi * 2 / n), z + h * sin(i * pi * 2 / n))
        for x, z, w, h in rings
        for i in range(n)
    ]
    faces = []
    for j in range(len(rings) - 1):
        for i in range(n):
            a = j * n + i
            b = j * n + (i + 1) % n
            faces.append((a, b, b + n, a + n))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(
        verts, [], [*faces, tuple(reversed(range(n))), tuple(range(len(verts) - n, len(verts)))]
    )
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    finish(name, mat)


def rod(name, a, b, r, mat="carbon", edge=0):
    axis = Vector(b) - Vector(a)
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=48 if r > 0.1 else 10, radius=r, depth=axis.length, location=Vector(a) + axis / 2
    )
    obj = finish(name, mat, edge)
    obj.rotation_euler = axis.to_track_quat("Z", "Y").to_euler()
    return obj


loft(
    "Undertray",
    [
        (-0.61, 0.14, 0.5, 0.04),
        (0.4, 0.1, 0.63, 0.04),
        (0.65, 0.1, 0.89, 0.04),
        (2.55, 0.1, 0.88, 0.04),
        (3, 0.12, 0.25, 0.04),
    ],
    "carbon",
)
loft(
    "Monocoque",
    [
        (-0.4, 0.36, 0.12, 0.13),
        (0.3, 0.45, 0.25, 0.29),
        (1.3, 0.53, 0.37, 0.41),
        (2.25, 0.47, 0.37, 0.36),
        (2.85, 0.49, 0.27, 0.29),
        (3.6, 0.38, 0.18, 0.19),
        (4.35, 0.21, 0.13, 0.085),
        (4.45, 0.2, 0.075, 0.06),
    ],
)
loft(
    "Cockpit", [(1.43, 0.8, 0.18, 0.12), (1.9, 0.79, 0.33, 0.14), (2.4, 0.75, 0.26, 0.1)], "carbon"
)
loft(
    "Airbox",
    [
        (0, 0.66, 0.04, 0.09),
        (0.95, 0.88, 0.17, 0.24),
        (1.41, 1.02, 0.19, 0.26),
        (1.55, 1.09, 0.16, 0.16),
    ],
)
loft("Intake", [(1.55, 1.12, 0.126, 0.099), (1.57, 1.12, 0.12, 0.095)], "carbon")
rod("Halo pillar", (2.36, 0, 0.7), (2.18, 0, 1.04), 0.028)
rod("Rear pylon", (-0.43, 0, 0.21), (-0.59, 0, 0.97), 0.072)
rod("Rain light", (-0.56, 0, 0.35), (-0.53, 0, 0.35), 0.072, "lamp")
for mat, z, r in [
    ("white", 0.97 if detail else 0.91, 0.212),
    ("visor", 1.01 if detail else 0.95, 0.216),
]:
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=24, ring_count=12, radius=r, location=(1.85, 0, z)
    )
    finish("Helmet", mat).scale.z = 1 if mat == "white" else 0.31
for side in (-1, 1):
    loft(
        "Sidepod",
        [
            (0.25, 0.29, 0.045, 0.06),
            (0.93, 0.35, 0.19, 0.13),
            (1.65, 0.45, 0.36, 0.23),
            (2.1, 0.46, 0.365, 0.224),
            (2.25, 0.5, 0.31, 0.16),
        ],
        side=side * 0.49,
    )
    loft("Undercut", [(2.24, 0.52, 0.265, 0.105), (2.27, 0.53, 0.24, 0.082)], "carbon", side * 0.5)
    loft("Mirror", [(2.17, 0.79, 0.09, 0.04), (2.31, 0.79, 0.1, 0.05)], side=side * 0.67)
    rod("Mirror stalk", (2.24, 0.31 * side, 0.67), (2.24, 0.68 * side, 0.79), 0.021)
    rod("Halo", (1.47, 0.28 * side, 0.91), (2, 0.31 * side, 1.08), 0.035)
    rod("Halo", (2, 0.31 * side, 1.08), (2.18, 0, 1.04), 0.035)
    for x in (0, 3.6):
        for dz in (-0.13, 0.1):
            for dx in (-0.38, 0.34):
                rod(
                    "Wishbone", (x + dx, 0.13 * side, 0.38 + dz), (x, 0.79 * side, 0.36 + dz), 0.021
                )
    for x, z, width, h in [(-0.58, 0.87, 0.61, 0.235), (4.18, 0.19, 0.965, 0.14)]:
        loft(
            "Endplate",
            [(x - 0.32, z, 0.024, h), (x + 0.23, z, 0.02, h * 0.93), (x + 0.31, z, 0.02, h * 0.5)],
            "paint",
            side * width,
        )
for x, z, width in [(-0.58, 0.9, 0.61), (4.18, 0.112, 0.96)]:
    for i in range(3):
        a = x + 0.18 - 0.18 * i
        b = z + i * 0.066
        loft(
            "Aerofoil",
            [(a - 0.14, b + 0.04, width, 0.012), (a, b, width, 0.032), (a + 0.136, b, width, 0.01)],
            "paint" if i == 1 else "carbon",
        )

if detail:
    # Raised chine, diffuser strakes, wheel tethers and ducting.
    loft(
        "Engine fin",
        [(0.04, 0.75, 0.013, 0.045), (0.9, 1.0, 0.014, 0.163), (1.38, 1.1, 0.014, 0.17)],
        "trim",
    )
    loft(
        "Nose stripe",
        [
            (2.73, 0.806, 0.095, 0.01),
            (2.86, 0.79, 0.09, 0.01),
            (3.6, 0.58, 0.062, 0.009),
            (4.34, 0.302, 0.041, 0.01),
        ],
        "trim",
    )
    for i in range(-3, 4):
        loft(
            "Diffuser",
            [(-0.77, 0.162, 0.012, 0.108), (-0.08, 0.116, 0.012, 0.07), (0.31, 0.09, 0.012, 0.039)],
            "carbon",
            i * 0.145,
        )
    rod("Exhaust", (-0.54, 0, 0.59), (0.38, 0, 0.64), 0.084, "metal")
    rod("Outlet", (-0.548, 0, 0.59), (-0.54, 0, 0.59), 0.069)
    for s in (-1, 1):
        loft(
            "Floor edge",
            [(0.57, 0.12, 0.032, 0.048), (1.55, 0.127, 0.046, 0.059), (2.51, 0.156, 0.049, 0.105)],
            "trim",
            s * 0.843,
        )
        loft(
            "Barge vane",
            [(2.42, 0.19, 0.018, 0.15), (2.72, 0.156, 0.017, 0.105)],
            "carbon",
            s * 0.685,
        )
        loft(
            "Side blade",
            [
                (1.19, 0.478, 0.039, 0.02),
                (1.67, 0.494, 0.044, 0.048),
                (2.09, 0.508, 0.048, 0.052),
                (2.23, 0.534, 0.03, 0.031),
            ],
            "trim",
            s * 0.833,
        )
        loft(
            "Pinstripe",
            [(1.15, 0.49, 0.019, 0.008), (1.7, 0.548, 0.019, 0.009), (2.1, 0.565, 0.02, 0.009)],
            "white",
            s * 0.846,
        )
        for i in range(7):
            x = 1.35 + i * 0.105
            z = min(0.686, 0.61 + i * 0.025)
            rod(
                "Cooling louvre", (x, 0.465 * s, z), (x - 0.065, 0.71 * s, z - 0.059), 0.025, "trim"
            )
        rod("Pushrod", (3.31, 0.17 * s, 0.66), (3.64, 0.74 * s, 0.24), 0.018, "metal")
        rod("Pullrod", (0.31, 0.22 * s, 0.62), (0.01, 0.76 * s, 0.23), 0.021)
        for x in (0.0, 3.6):
            rod("Brake shroud", (x, 0.588 * s, 0.36), (x, 0.625 * s, 0.36), 0.19)
        for i in range(3):
            loft(
                "Wing cascade",
                [(3.97, 0.18, 0.011, 0.073), (4.39, 0.14, 0.01, 0.055)],
                "carbon",
                s * (0.43 + i * 0.19),
            )
        loft(
            "DRS pivot",
            [(-0.825, 1.0, 0.021, 0.083), (-0.42, 0.95, 0.017, 0.041)],
            "trim",
            s * 0.642,
        )
        rod("Halo accent", (1.48, 0.285 * s, 0.938), (2, 0.315 * s, 1.111), 0.009, "gold")
    for i in range(3):
        rod("Rain LED", (-0.581, 0, 0.31 + 0.04 * i), (-0.564, 0, 0.31 + 0.04 * i), 0.016, "lamp")

# Export one reusable wheel in local coordinates, with symmetric outside faces.
body = set(bpy.context.scene.objects)
rod("Slick", (0, -0.18, 0), (0, 0.18, 0), 0.36, "tyre", 0.034)
for s in (-1, 1):
    rod("Rim", (0, 0.179 * s, 0), (0, 0.185 * s, 0), 0.245, "metal", 0.003)
    rod("Cover", (0, 0.185 * s, 0), (0, 0.19 * s, 0), 0.222, "carbon")
    rod("Hub", (0, 0.189 * s, 0), (0, 0.201 * s, 0), 0.06, "paint")
    for i in range(7):
        angle = i * 2 * pi / 7
        rod(
            "Spoke",
            (0, 0.191 * s, 0),
            (0.21 * cos(angle), 0.191 * s, 0.21 * sin(angle)),
            0.012,
            "metal",
        )
    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.29,
        minor_radius=0.007,
        major_segments=48,
        minor_segments=6,
        location=(0, 0.18 * s, 0),
        rotation=(pi / 2, 0, 0),
    )
    finish("Sidewall", "gold" if detail else "paint")
    if detail:
        for i in range(12):
            a = (i // 6) * pi + (i % 6) * 0.078
            rod(
                "Tyre marking",
                (0.292 * cos(a), 0.182 * s, 0.292 * sin(a)),
                (0.321 * cos(a), 0.182 * s, 0.321 * sin(a)),
                0.009,
                "gold",
            )
bpy.context.view_layer.update()
data = {}
for obj in bpy.context.scene.objects:
    mesh = obj.data
    mesh.calc_loop_triangles()
    key = ("body" if obj in body else "wheel") + "_" + obj.active_material.name
    buf = data.setdefault(key, [])
    normal = obj.matrix_world.to_3x3().inverted().transposed()
    for tri in mesh.loop_triangles:
        for idx in tri.loops:
            p = obj.matrix_world @ mesh.vertices[mesh.loops[idx].vertex_index].co
            n = (normal @ mesh.corner_normals[idx].vector).normalized()
            buf.extend(round(v, 5) for v in (*p, *n))
(out / (asset + ".json")).write_text(json.dumps(data, separators=(",", ":")))
wheel = [obj for obj in bpy.context.scene.objects if obj not in body]
for obj in wheel:
    for i, (x, y) in enumerate([(0, 0.79), (0, -0.79), (3.6, 0.79), (3.6, -0.79)]):
        part = obj.copy() if i < 3 else obj
        if i < 3:
            bpy.context.collection.objects.link(part)
        part.location += Vector((x, y, 0.36))
bpy.ops.wm.save_as_mainfile(filepath=str(out / (asset + ".blend")))
