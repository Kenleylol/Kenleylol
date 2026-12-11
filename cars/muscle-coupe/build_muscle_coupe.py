"""Low-poly striped muscle coupe race car for Roblox ("Need to Type"). Original design.
Built in studs to match the in-game CarTemplate, scaled to meters at 0.28 m/stud.
Nose = Blender +Y, up = +Z. FBX default axes -> nose on Roblox -Z.
Meshes (one color each): Body (dark gray, paintable), Stripes (yellow, hood/roof/trunk),
Trim (black: wide grille, bumpers, skirts, mirrors, exhaust tips' inner), Exhaust (chrome twin pipes),
Glass, Glow (headlights), Taillights, WheelFL/FR/RL/RR (black, origin at hub, spin axis X;
rear tires wider and taller).
"""

import bpy, bmesh, math, sys, os
from mathutils import Vector, Matrix

OUT = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else "/tmp/muscle_out"
RENDER = "--norender" not in sys.argv
os.makedirs(OUT, exist_ok=True)
STUD = 0.28

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

def mat(name, rgb, emit=0.0, rough=0.5, metal=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = emit
    m.diffuse_color = (*rgb, 1)
    return m

M_BODY = mat("DarkGray", (0.075, 0.078, 0.085), rough=0.35, metal=0.2)
M_STRIPE = mat("Yellow", (1.0, 0.72, 0.02), rough=0.35)
M_TRIM = mat("Black", (0.015, 0.015, 0.017), rough=0.5)
M_CHROME = mat("Chrome", (0.8, 0.8, 0.82), rough=0.15, metal=1.0)
M_GLASS = mat("Glass", (0.08, 0.11, 0.15), rough=0.08)
M_GLOW = mat("Headlight", (1.0, 0.95, 0.8), emit=8.0)
M_TAIL = mat("TailRed", (0.9, 0.04, 0.03), emit=3.0)
M_TIRE = mat("Tire", (0.02, 0.02, 0.022), rough=0.7)
def new_obj(name, bm, material, angle=30):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    me.materials.append(material)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(angle))
    ob.select_set(False)
    return ob

def box(bm, x0, x1, y0, y1, z0, z1, bevel=0.0, segs=1):
    """Axis-aligned box with optional beveled edges (bevel only this box)."""
    m = Matrix.Translation(((x0+x1)/2, (y0+y1)/2, (z0+z1)/2)) @ Matrix.Diagonal((x1-x0, y1-y0, z1-z0, 1))
    r = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    if bevel > 0:
        vs = set(r["verts"])
        es = [e for e in bm.edges if e.verts[0] in vs and e.verts[1] in vs]
        bmesh.ops.bevel(bm, geom=es, offset=bevel, segments=segs, affect="EDGES", profile=0.5)

def hull(bm, bottom, top, bevel=0.0, segs=1):
    """Closed 8-vert block from a bottom quad and top quad (both CCW from above)."""
    vb = [bm.verts.new(p) for p in bottom]
    vt = [bm.verts.new(p) for p in top]
    fs = [bm.faces.new(list(reversed(vb))), bm.faces.new(vt)]
    for i in range(4):
        j = (i + 1) % 4
        fs.append(bm.faces.new((vb[i], vb[j], vt[j], vt[i])))
    if bevel > 0:
        vs = set(vb + vt)
        es = [e for e in bm.edges if e.verts[0] in vs and e.verts[1] in vs]
        bmesh.ops.bevel(bm, geom=es, offset=bevel, segments=segs, affect="EDGES", profile=0.5)

def cyl(bm, center, radius, depth, axis="Y", segs=16, r2=None):
    rot = {"X": Matrix.Rotation(math.radians(90), 4, "Y"),
           "Y": Matrix.Rotation(math.radians(90), 4, "X"),
           "Z": Matrix.Identity(4)}[axis]
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=radius,
                          radius2=radius if r2 is None else r2, depth=depth,
                          matrix=Matrix.Translation(center) @ rot)

def pane(bm, quad, inset=0.18, push=0.05, thick=0.06):
    """Glass pane on a face given by 4 corner points (outward CCW)."""
    q = [Vector(p) for p in quad]
    c = sum(q, Vector()) / 4
    n = (q[1] - q[0]).cross(q[3] - q[0]).normalized()
    pts = []
    for p in q:
        d = c - p
        pts.append(p + d.normalized() * inset * 1.41)
    outer = [bm.verts.new(p + n * push) for p in pts]
    inner = [bm.verts.new(p + n * (push - thick)) for p in pts]
    bm.faces.new(outer)
    bm.faces.new(list(reversed(inner)))
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((inner[i], inner[j], outer[j], outer[i]))

# ---------------- layout (studs) ----------------
FX, FY, FR, FW = 2.6, 3.7, 1.12, 1.0     # front wheels
RX, RY, RR, RW = 2.75, -3.95, 1.38, 1.55  # chunky rear wheels
NOSE, TAIL = 6.3, -6.3
HR = 0.6                 # rear hub height
HF = HR - (RR - FR)      # front hub height (same ground)
DECK = 2.55                                # flat hood / trunk height
DK = DECK - 0.03         # side pieces sit a hair under the deck to avoid z-fighting
# greenhouse (low fastback cabin)
GH_B = [(-2.25, -3.0, DECK), (2.25, -3.0, DECK), (2.25, 1.15, DECK), (-2.25, 1.15, DECK)]
GH_T = [(-1.85, -1.55, 4.0), (1.85, -1.55, 4.0), (1.85, 0.05, 4.0), (-1.85, 0.05, 4.0)]

# ---------------- Body (dark gray) ----------------
bm = bmesh.new()
box(bm, -2.1, 2.1, TAIL + 0.1, NOSE - 0.1, 0.2, DECK, bevel=0.2, segs=2)           # core tub
box(bm, -2.75, 2.75, NOSE - 1.15, NOSE, 0.3, DK, bevel=0.2, segs=2)               # wide nose
for sx in (-1, 1):
    x0, x1 = sorted((sx*1.9, sx*3.12))
    box(bm, x0, x1, FY - 1.55, NOSE - 0.9, HF + FR + 0.1, DK, bevel=0.22, segs=2)     # front fender
    x0, x1 = sorted((sx*2.0, sx*2.7))
    box(bm, x0, x1, FY - 1.6, RY + 1.65, 0.2, DECK - 0.05, bevel=0.2, segs=2)      # doors
    x0, x1 = sorted((sx*1.9, sx*3.5))
    box(bm, x0, x1, RY - 1.8, RY + 1.8, HR + RR + 0.1, DK, bevel=0.3, segs=2)         # wide rear haunch
box(bm, -2.95, 2.95, TAIL, TAIL + 0.95, 0.3, DK, bevel=0.2, segs=2)               # tail panel
box(bm, -2.6, 2.6, TAIL + 0.05, TAIL + 0.6, DECK - 0.1, DECK + 0.32, bevel=0.1)     # ducktail lip
hull(bm, GH_B, GH_T, bevel=0.14, segs=2)                                             # cabin
body = new_obj("Body", bm, M_BODY)

# ---------------- Stripes (yellow): twin bands over hood, roof, trunk ----------------
bm = bmesh.new()
for sx in (-1, 1):
    x0, x1 = sorted((sx*0.3, sx*1.05))
    box(bm, x0, x1, 1.35, NOSE - 0.12, DECK - 0.02, DECK + 0.03)                       # hood
    box(bm, x0, x1, -1.5, 0.0, 3.98, 4.04)                                             # roof
    box(bm, x0, x1, TAIL + 0.65, -3.2, DECK - 0.02, DECK + 0.03)                       # trunk
    box(bm, x0, x1, TAIL + 0.08, TAIL + 0.58, DECK + 0.3, DECK + 0.35)                 # ducktail
stripes = new_obj("Stripes", bm, M_STRIPE, angle=10)

# ---------------- Trim (black) ----------------
bm = bmesh.new()
# wide grille: surround + horizontal bars across almost the whole nose
box(bm, -2.35, 2.35, NOSE - 0.1, NOSE + 0.06, 0.85, 2.1, bevel=0.05)
for i in range(3):
    z = 1.05 + i * 0.3
    box(bm, -2.25, 2.25, NOSE, NOSE + 0.12, z, z + 0.1)
box(bm, -2.9, 2.9, NOSE - 0.2, NOSE + 0.35, -0.05, 0.6, bevel=0.12, segs=2)        # chin bumper
box(bm, -3.05, 3.05, TAIL - 0.3, TAIL + 0.2, 0.0, 0.6, bevel=0.12, segs=2)         # rear bumper
box(bm, -1.9, 1.9, TAIL + 0.3, NOSE - 0.4, -0.1, 0.25)                              # underside
for sx in (-1, 1):
    x0, x1 = sorted((sx*2.3, sx*2.85))
    box(bm, x0, x1, RY + 1.7, FY - 1.5, 0.05, 0.4, bevel=0.06)                      # side skirts
    x0, x1 = sorted((sx*2.2, sx*2.7))
    box(bm, x0, x1, 0.75, 0.95, 2.8, 3.1, bevel=0.05)                             # mirrors
    cyl(bm, (sx*1.6, NOSE + 0.02, 1.48), 0.42, 0.14, "Y", segs=14)                   # headlight bezels
    # exhaust pipe dark inner
    cyl(bm, (sx*1.45, TAIL - 0.72, 0.3), 0.17, 0.08, "Y", segs=12)
trim = new_obj("Trim", bm, M_TRIM)

# ---------------- Exhaust (chrome twin pipes) ----------------
bm = bmesh.new()
for sx in (-1, 1):
    cyl(bm, (sx*1.45, TAIL - 0.35, 0.3), 0.25, 0.75, "Y", segs=12)
exhaust = new_obj("Exhaust", bm, M_CHROME, angle=40)

# ---------------- Glass ----------------
bm = bmesh.new()
b, t = [Vector(p) for p in GH_B], [Vector(p) for p in GH_T]
pane(bm, [b[2], b[3], t[3], t[2]], inset=0.2)
pane(bm, [b[0], b[1], t[1], t[0]], inset=0.22)
pane(bm, [b[1], b[2], t[2], t[1]], inset=0.22)
pane(bm, [b[3], b[0], t[0], t[3]], inset=0.22)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
glass = new_obj("Glass", bm, M_GLASS, angle=10)

# ---------------- Glow (round headlights set in the grille) ----------------
bm = bmesh.new()
for sx in (-1, 1):
    cyl(bm, (sx*1.6, NOSE + 0.1, 1.48), 0.32, 0.12, "Y", segs=14)
glow = new_obj("Glow", bm, M_GLOW, angle=10)

# ---------------- Taillights (wide red bar) ----------------
bm = bmesh.new()
for sx in (-1, 1):
    x0, x1 = sorted((sx*0.35, sx*2.6))
    box(bm, x0, x1, TAIL - 0.05, TAIL + 0.05, 1.7, 2.2)
tail = new_obj("Taillights", bm, M_TAIL, angle=10)

# ---------------- Wheels (black, origin at hub, spin axis X) ----------------
def wheel(name, x, y, R, W):
    bm = bmesh.new()
    cyl(bm, (0, 0, 0), R, W, "X", segs=18)
    rim = [e for e in bm.edges if all(abs(abs(v.co.x) - W/2) < 1e-4 and v.co.yz.length > R - 1e-3 for v in e.verts)]
    bmesh.ops.bevel(bm, geom=rim, offset=0.16, segments=1, affect="EDGES", profile=0.5)
    for side in (-1, 1):
        caps = [f for f in bm.faces if f.normal.x * side > 0.99]
        for f in caps:
            bmesh.ops.inset_region(bm, faces=[f], thickness=R * 0.3)
            bmesh.ops.translate(bm, verts=list(f.verts), vec=(-0.1 * side, 0, 0))
    # 5 spokes + hub on each face, so the spin reads
    for side in (-1, 1):
        fx = side * (W/2 - 0.08)
        cyl(bm, (fx, 0, 0), R * 0.18, 0.12, "X", segs=10)
        for k in range(5):
            a = 2 * math.pi * k / 5
            m = (Matrix.Translation((fx, 0, 0)) @ Matrix.Rotation(a, 4, "X") @
                 Matrix.Translation((0, 0, R * 0.33)) @ Matrix.Diagonal((0.1, R * 0.12, R * 0.5, 1)))
            bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    o = new_obj(name, bm, M_TIRE, angle=35)
    o.location = (x, y, 0)
    return o

# rear wheels sit lower-centered so both tires touch the same ground
wheels = [wheel("WheelFL", -FX, FY, FR, FW), wheel("WheelFR", FX, FY, FR, FW),
          wheel("WheelRL", -RX, RY, RR, RW), wheel("WheelRR", RX, RY, RR, RW)]
for w in wheels[:2]:
    w.location.z = HF
for w in wheels[2:]:
    w.location.z = HR
car = [body, stripes, trim, exhaust, glass, glow, tail, *wheels]


# ---------------- center at origin, studs -> meters ----------------
def world_bbox(objs):
    pts = [o.matrix_world @ v.co for o in objs for v in o.data.vertices]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx

bpy.context.view_layer.update()
mn, mx = world_bbox(car)
c = (mn + mx) / 2
for o in car:
    if o.name.startswith("Wheel"):
        o.location = (o.location - c) * STUD
        o.data.transform(Matrix.Scale(STUD, 4))
    else:
        o.data.transform(Matrix.Scale(STUD, 4) @ Matrix.Translation(-c))
bpy.context.view_layer.update()
mn, mx = world_bbox(car)
size = mx - mn

tris = 0
report = []
for o in car:
    o.data.calc_loop_triangles()
    n = len(o.data.loop_triangles); tris += n
    report.append(f"  {o.name}: tris={n} origin={tuple(round(v, 3) for v in o.location)}")
report = [f"triangles={tris}", f"size_m=({size.x:.3f} W, {size.y:.3f} L, {size.z:.3f} H)",
          f"size_studs=({size.x/STUD:.2f} W, {size.y/STUD:.2f} L, {size.z/STUD:.2f} H)",
          f"bbox_center=({((mn+mx)/2).x:.4f}, {((mn+mx)/2).y:.4f}, {((mn+mx)/2).z:.4f})"] + report
print("\n".join(report))
open(os.path.join(OUT, "muscle-coupe-stats.txt"), "w").write("\n".join(report) + "\n")

for o in bpy.context.view_layer.objects:
    o.select_set(o in car)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "muscle-coupe.blend"))
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "muscle-coupe.fbx"), use_selection=True,
                         object_types={"MESH"}, axis_forward="-Z", axis_up="Y",
                         apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                         mesh_smooth_type="FACE", bake_space_transform=False,
                         add_leaf_bones=False, path_mode="AUTO")
if not RENDER:
    sys.exit(0)

# ---------------- previews ----------------
gbm = bmesh.new(); bmesh.ops.create_grid(gbm, x_segments=1, y_segments=1, size=30)
gme = bpy.data.meshes.new("Ground"); gbm.to_mesh(gme)
ground = bpy.data.objects.new("Ground", gme); scene.collection.objects.link(ground)
ground.location.z = mn.z
gme.materials.append(mat("Ground", (0.32, 0.30, 0.28), rough=0.8))
world = bpy.data.worlds.new("W"); scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.62, 0.72, 0.85, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.7
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
sun.data.energy = 3.5; sun.rotation_euler = (math.radians(50), 0, math.radians(35))
scene.collection.objects.link(sun)
fill = bpy.data.objects.new("Fill", bpy.data.lights.new("Fill", "AREA"))
fill.data.energy = 300; fill.data.size = 4; fill.location = (-3, 4, 3)
fill.rotation_euler = (math.radians(-55), math.radians(-35), 0)
scene.collection.objects.link(fill)
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); cam.data.lens = 50
scene.collection.objects.link(cam); scene.camera = cam
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"; scene.cycles.samples = 48; scene.cycles.use_denoising = True
scene.render.resolution_x, scene.render.resolution_y = 1280, 860
scene.view_settings.view_transform = "Standard"

def shoot(name, pos, target=(0, 0, 0)):
    cam.location = pos
    d = Vector(target) - Vector(pos)
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = os.path.join(OUT, name)
    bpy.ops.render.render(write_still=True)

shoot("preview-front-3q.png", (4.4, 5.8, 2.6), (0, 0.1, -0.1))
shoot("preview-rear-3q.png", (-4.6, -5.6, 2.8), (0, -0.1, 0))
shoot("preview-side.png", (7.6, 0, 0.7), (0, 0, 0))
