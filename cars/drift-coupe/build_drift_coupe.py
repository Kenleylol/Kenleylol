"""Low-poly neon drift coupe for Roblox ("Need to Type"). Original design.
Low wedge coupe, wide bolt-on fender flares, big rear wing on uprights,
side-exit exhaust in front of the rear wheels. Glossy black body, cyan
underglow strips (Glow), pink side stripes (Stripes), tinted windows.
Built in studs (0.28 m/stud). Nose = Blender +Y, up = +Z.
Run:  python3 build_drift_coupe.py --out /path/to/folder
"""
import bpy, bmesh, math, sys, os
from mathutils import Vector, Matrix

OUT = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else "/tmp/dc_out"
os.makedirs(OUT, exist_ok=True)
NAME = "drift-coupe"
STUD = 0.28
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def mat(name, rgb, emit=0.0, rough=0.45, metal=0.0, alpha=1.0):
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


M_BODY = mat("GlossBlack", (0.012, 0.012, 0.016), rough=0.12)
M_PINK = mat("NeonPink", (1.0, 0.08, 0.55), emit=4.0, rough=0.3)
M_CYAN = mat("NeonCyan", (0.0, 0.9, 1.0), emit=6.0)
M_GLASS = mat("TintedGlass", (0.02, 0.025, 0.04), rough=0.05)
M_TRIM = mat("TrimCarbon", (0.06, 0.06, 0.07), rough=0.55)
M_CHROME = mat("Chrome", (0.75, 0.75, 0.8), rough=0.15, metal=1.0)
M_HEAD = mat("Headlight", (0.85, 0.95, 1.0), emit=5.0)
M_TAIL = mat("TailRed", (1.0, 0.02, 0.08), emit=3.0, rough=0.3)
M_TIRE = mat("TireBlack", (0.03, 0.03, 0.035), rough=0.85)


def mesh_obj(name, bm, material, angle=35):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bm.edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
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


def box(bm, c, s, rot=None):
    m = Matrix.Translation(c)
    if rot is not None:
        m = m @ rot
    bmesh.ops.create_cube(bm, size=1.0, matrix=m @ Matrix.Diagonal((*s, 1)))


def quad(bm, pts):
    bm.faces.new([bm.verts.new(Vector(p)) for p in pts])


# ------------------------------------------------------------------ body loft
#  y, w (side half-width), zbelt, wt (roof half-width), zt (top), zb (floor)
KEYS = [
    (6.45, 2.85, -0.45, 2.30, -0.30, -1.35),
    (6.20, 3.05, -0.25, 2.60, -0.08, -1.50),
    (4.40, 3.12, 0.08, 2.70, 0.30, -1.55),
    (2.10, 3.12, 0.30, 2.60, 0.58, -1.55),    # windshield base (long hood)
    (0.30, 3.05, 0.42, 2.00, 1.80, -1.55),    # roof front
    (-1.50, 3.05, 0.48, 2.00, 1.74, -1.55),   # roof rear
    (-4.35, 3.12, 0.58, 2.55, 0.80, -1.55),   # fastback end / deck
    (-6.10, 3.08, 0.55, 2.55, 0.74, -1.50),
    (-6.45, 2.85, 0.32, 2.25, 0.52, -1.30),
]
WY_F, WY_R, WZ, WX = 3.6, -4.05, -1.13, 2.95   # wider track than the template
ARCH_R, ARCH_X = 1.45, 2.05
WHEEL_R, WHEEL_W = 1.12, 1.15


def key_at(y):
    for a, b in zip(KEYS, KEYS[1:]):
        if a[0] >= y >= b[0]:
            t = (a[0] - y) / (a[0] - b[0]) if a[0] != b[0] else 0
            return [a[i] + (b[i] - a[i]) * t for i in range(1, 6)]
    return list(KEYS[0][1:] if y > KEYS[0][0] else KEYS[-1][1:])


def arch_z(y, zb):
    for yw in (WY_F, WY_R):
        d = abs(y - yw)
        if d < ARCH_R - 1e-6:
            return max(zb, WZ + math.sqrt(ARCH_R ** 2 - d ** 2))
    return zb


ys = set(round(k[0], 4) for k in KEYS)
for i in range(27):
    ys.add(round(6.45 - 12.9 * i / 26, 4))
for yw in (WY_F, WY_R):
    for k in range(-6, 7):
        ys.add(round(yw + ARCH_R * k / 6 * 0.999, 4))
    ys.add(round(yw + ARCH_R * 1.001, 4)); ys.add(round(yw - ARCH_R * 1.001, 4))
GLASS_WS = (2.0, 0.42)
GLASS_SIDE = (1.75, -2.9)
GLASS_REAR = (-1.65, -4.2)
for y in (*GLASS_WS, *GLASS_SIDE, *GLASS_REAR):
    ys.add(y)
ys = sorted(ys, reverse=True)


def profile(y):
    w, zbelt, wt, zt, zb = key_at(y)
    za = arch_z(y, zb)
    pts = [
        (0.0, zb), (ARCH_X, zb), (ARCH_X, za), (w - 0.12, za),
        (w, min(za + 0.12, zbelt - 0.05)),
        (w - 0.1, zbelt),
        (w - 0.1 + (wt - (w - 0.1)) * 0.85, zbelt + (zt - zbelt) * 0.85),
        (wt - 0.35, zt),
        (0.8, zt + 0.03),
        (0.0, zt + 0.04),
    ]
    right = [Vector((x, y, z)) for x, z in pts]
    left = [Vector((-x, y, z)) for x, z in reversed(pts[1:-1])]
    return right + left


NP = 18


def seg_slot(s):
    return s if s <= 8 else 17 - s


def classify(slot, y0, y1):
    ym = (y0 + y1) / 2
    inr = lambda r: r[0] >= ym >= r[1]
    if slot in (7, 8) and (inr(GLASS_WS) or inr(GLASS_REAR)):
        return "Glass"
    if slot == 5 and inr(GLASS_SIDE):
        return "Glass"
    if slot == 0:
        return "Trim"
    return "Body"


rings = [profile(y) for y in ys]
parts = {k: bmesh.new() for k in ("Body", "Glass", "Trim")}
for i in range(len(ys) - 1):
    r0, r1 = rings[i], rings[i + 1]
    for s in range(NP):
        a, b = r0[s], r0[(s + 1) % NP]
        c, d = r1[(s + 1) % NP], r1[s]
        if (a - b).length < 1e-5 and (c - d).length < 1e-5:
            continue
        bm = parts[classify(seg_slot(s), ys[i], ys[i + 1])]
        bm.faces.new([bm.verts.new(p) for p in (a, d, c, b)])
for ring, cy in ((rings[0], ys[0]), (rings[-1], ys[-1])):
    bm = parts["Body"]
    ctr = bm.verts.new(Vector((0, cy, sum(p.z for p in ring) / NP)))
    for s in range(NP):
        p, q = ring[s], ring[(s + 1) % NP]
        if (p - q).length < 1e-5:
            continue
        bm.faces.new([ctr, bm.verts.new(p), bm.verts.new(q)])

# ------------------------------------------------------------------ wide fender flares (Body)
FL_IN, FL_OUT = 2.95, 3.72


def flare(bm, yw, sx):
    r1, r2, n = ARCH_R + 0.02, ARCH_R + 0.42, 12
    a0, a1 = math.radians(-8), math.radians(188)
    prev = None
    rings_ = []
    for k in range(n + 1):
        a = a0 + (a1 - a0) * k / n
        ca, sa = math.cos(a), math.sin(a)
        pts = [
            (sx * FL_IN, yw + r1 * ca, WZ + r1 * sa),
            (sx * FL_OUT, yw + r1 * ca, WZ + r1 * sa),
            (sx * (FL_OUT - 0.12), yw + r2 * ca, WZ + r2 * sa),
            (sx * FL_IN, yw + (r2 + 0.25) * ca, WZ + (r2 + 0.25) * sa),
        ]
        rings_.append([bm.verts.new(Vector(p)) for p in pts])
    for r0, r1_ in zip(rings_, rings_[1:]):
        for s in range(4):
            bm.faces.new([r0[s], r0[(s + 1) % 4], r1_[(s + 1) % 4], r1_[s]])
    bm.faces.new(rings_[0]); bm.faces.new(list(reversed(rings_[-1])))


for yw in (WY_F, WY_R):
    for sx in (-1, 1):
        flare(parts["Body"], yw, sx)
# side skirts widened to meet the flares
for sx in (-1, 1):
    box(parts["Body"], (sx * 3.3, -0.22, -1.32), (0.75, 4.75, 0.42))

body = mesh_obj("Body", parts["Body"], M_BODY, angle=32)
glass = mesh_obj("Glass", parts["Glass"], M_GLASS, angle=32)
for v in glass.data.vertices:
    v.co += v.normal * 0.01

# ------------------------------------------------------------------ trim (carbon)
tb = parts["Trim"]
box(tb, (0, 6.43, -0.85), (3.2, 0.12, 0.38))                  # grille slot
box(tb, (0, 6.3, -1.42), (6.6, 0.6, 0.1))                    # front splitter
for sx in (-1, 1):
    box(tb, (sx * 3.15, 6.2, -1.0), (0.5, 0.6, 0.06), Matrix.Rotation(math.radians(sx * 12), 4, "Y"))  # canards
    box(tb, (sx * 3.15, 1.95, 0.72), (0.38, 0.22, 0.26), Matrix.Rotation(math.radians(sx * 8), 4, "Z"))  # mirrors
    box(tb, (sx * 2.55, 1.95, 0.6), (0.7, 0.08, 0.06))         # mirror stalks
box(tb, (0, -6.42, -1.15), (5.6, 0.25, 0.5))                  # rear diffuser
for k in range(5):
    box(tb, (-2.0 + k, -6.55, -1.3), (0.06, 0.4, 0.3))         # diffuser fins
for sx in (-1, 1):
    box(tb, (sx * 1.1, 4.7, 0.27), (0.9, 0.9, 0.06), Matrix.Rotation(math.radians(-7), 4, "X"))  # hood vents
trim = mesh_obj("Trim", tb, M_TRIM, angle=40)

# ------------------------------------------------------------------ rear wing (Spoiler, gloss black)
sb = bmesh.new()
WING_Y, WING_Z = -5.55, 2.45
for sx in (-1, 1):
    box(sb, (sx * 1.85, WING_Y + 0.05, 1.55), (0.14, 0.55, 1.75), Matrix.Rotation(math.radians(-12), 4, "X"))  # swan-neck uprights
    box(sb, (sx * 3.45, WING_Y, WING_Z - 0.1), (0.1, 1.9, 1.0))  # endplates
box(sb, (0, WING_Y, WING_Z), (6.8, 1.55, 0.14), Matrix.Rotation(math.radians(-9), 4, "X"))          # main plane
box(sb, (0, WING_Y - 0.65, WING_Z + 0.3), (6.8, 0.5, 0.1), Matrix.Rotation(math.radians(-28), 4, "X"))  # gurney flap
spoiler = mesh_obj("Spoiler", sb, M_BODY, angle=30)

# ------------------------------------------------------------------ pink side stripes (emissive)
pb = bmesh.new()
Y0, Y1 = WY_F - ARCH_R - 0.5, WY_R + ARCH_R + 0.5


def side_x(y, z):
    w, zbelt, *_ = key_at(y)
    return w - 0.1 * max(0.0, min(1.0, (z - (zbelt - 0.5)) / 0.5)) + 0.04


for sx in (-1, 1):
    # thick upper stripe with a forward-raked kick at the front, thin lower stripe
    for (za, zbb, kick) in ((-0.05, -0.38, 0.55), (-0.58, -0.7, 0.3)):
        n = 10
        prev = None
        for k in range(n + 1):
            y = Y0 + (Y1 - Y0) * k / n
            lift = kick * max(0.0, (y - (Y0 - 1.0)) / 1.0) if y > Y0 - 1.0 else 0.0
            top, bot = za + lift, zbb + lift
            vt = Vector((sx * side_x(y, top), y, top))
            vb = Vector((sx * side_x(y, bot), y, bot))
            cur = (pb.verts.new(vt), pb.verts.new(vb))
            if prev:
                pb.faces.new([prev[0], prev[1], cur[1], cur[0]])
            prev = cur
    # pink accent along the wing endplates
    box(pb, (sx * 3.52, WING_Y, WING_Z - 0.35), (0.05, 1.7, 0.12))
box(pb, (0, WING_Y + 0.72, WING_Z + 0.12), (6.6, 0.06, 0.05), Matrix.Rotation(math.radians(-9), 4, "X"))  # wing leading edge
stripes = mesh_obj("Stripes", pb, M_PINK, angle=30)

# ------------------------------------------------------------------ cyan underglow strips (Glow)
gb = bmesh.new()
for sx in (-1, 1):
    box(gb, (sx * 3.25, -0.22, -1.56), (0.18, 4.6, 0.08))       # under each skirt
    box(gb, (sx * 2.2, 0.0, -1.6), (0.14, 9.0, 0.06))           # under the floor edges
box(gb, (0, 6.56, -1.42), (6.2, 0.06, 0.08))                    # splitter edge
box(gb, (0, -6.5, -1.42), (5.2, 0.1, 0.06))                     # diffuser edge
glow = mesh_obj("Glow", gb, M_CYAN, angle=30)

# ------------------------------------------------------------------ headlights / taillights
hb = bmesh.new()
for sx in (-1, 1):
    # slim angular light bars across the nose corners
    box(hb, (sx * 1.85, 6.38, -0.5), (1.55, 0.2, 0.26), Matrix.Rotation(math.radians(sx * 8), 4, "Y") @
        Matrix.Rotation(math.radians(sx * -10), 4, "Z"))
headlights = mesh_obj("Headlights", hb, M_HEAD, angle=30)
lb = bmesh.new()
box(lb, (0, -6.47, 0.22), (5.0, 0.08, 0.16))                    # full-width light bar
for sx in (-1, 1):
    box(lb, (sx * 2.35, -6.47, 0.05), (0.7, 0.08, 0.3))
taillights = mesh_obj("Taillights", lb, M_TAIL, angle=30)

# ------------------------------------------------------------------ side exhaust (chrome)
eb = bmesh.new()
EX_Y = Y1 - 0.25
for sx in (-1, 1):
    for dy in (0.0, 0.42):
        m = (Matrix.Translation((sx * 3.62, EX_Y + dy, -1.25)) @
             Matrix.Rotation(math.radians(sx * 90), 4, "Y"))
        r = bmesh.ops.create_cone(eb, cap_ends=True, segments=12, radius1=0.2, radius2=0.2, depth=0.5, matrix=m)
        cap = [f for f in eb.faces if all(v in r["verts"] for v in f.verts) and len(f.verts) == 12
               and (f.calc_center_median().x * sx) > 3.7]
        for f in cap:
            res = bmesh.ops.inset_region(eb, faces=[f], thickness=0.05)
            bmesh.ops.translate(eb, verts=list(f.verts), vec=(-0.3 * sx, 0, 0))
exhaust = mesh_obj("Exhaust", eb, M_CHROME, angle=40)

# ------------------------------------------------------------------ wheels (deep-dish, 6 spokes)


def wheel(name, x, y, z):
    bm = bmesh.new()
    rot = Matrix.Rotation(math.radians(90), 4, "Y")
    bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=WHEEL_R, radius2=WHEEL_R, depth=WHEEL_W, matrix=rot)
    rim = [e for e in bm.edges if all(abs(abs(v.co.x) - WHEEL_W / 2) < 1e-4 for v in e.verts)
           and all(v.co.yz.length > WHEEL_R - 1e-3 for v in e.verts)]
    bmesh.ops.bevel(bm, geom=rim, offset=0.12, segments=2, affect="EDGES", profile=0.5)
    outer = 1 if x > 0 else -1
    caps = [f for f in bm.faces if abs(f.normal.x) > 0.99 and f.normal.x * outer > 0]
    for f in caps:
        bmesh.ops.inset_region(bm, faces=[f], thickness=0.22)
        bmesh.ops.translate(bm, verts=list(f.verts), vec=(-0.3 * outer, 0, 0))
    xs = outer * (WHEEL_W / 2 - 0.22)
    for k in range(6):
        a = math.radians(60 * k)
        box(bm, (xs, 0.36 * math.cos(a), 0.36 * math.sin(a)), (0.12, 0.62, 0.16), Matrix.Rotation(a, 4, "X"))
    bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.2, radius2=0.2, depth=0.16,
                          matrix=Matrix.Translation((xs, 0, 0)) @ rot)
    o = mesh_obj(name, bm, M_TIRE, angle=35)
    o.location = (x, y, z)
    return o


wheels = [wheel("WheelFL", -WX, WY_F, WZ), wheel("WheelFR", WX, WY_F, WZ),
          wheel("WheelRL", -WX, WY_R, WZ), wheel("WheelRR", WX, WY_R, WZ)]

car = [body, glass, trim, spoiler, stripes, glow, headlights, taillights, exhaust, *wheels]

# ------------------------------------------------------------------ centre + scale to meters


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
open(os.path.join(OUT, f"{NAME}-stats.txt"), "w").write("\n".join(report) + "\n")

for o in bpy.context.view_layer.objects:
    o.select_set(o in car)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{NAME}.blend"))
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, f"{NAME}.fbx"), use_selection=True,
                         object_types={"MESH"}, axis_forward="-Z", axis_up="Y",
                         apply_scale_options="FBX_SCALE_UNITS", mesh_smooth_type="FACE",
                         add_leaf_bones=False, bake_anim=False, path_mode="COPY", embed_textures=True)

# ------------------------------------------------------------------ previews
if "--no-render" in sys.argv:
    sys.exit(0)
gbm = bmesh.new()
bmesh.ops.create_grid(gbm, x_segments=1, y_segments=1, size=30)
gme = bpy.data.meshes.new("Ground"); gbm.to_mesh(gme)
ground = bpy.data.objects.new("Ground", gme); scene.collection.objects.link(ground)
ground.location.z = mn.z
gme.materials.append(mat("Ground", (0.2, 0.2, 0.24), rough=0.7))

world = bpy.data.worlds.new("W"); scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.62, 0.8, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.7
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
sun.data.energy = 3.5; sun.rotation_euler = (math.radians(45), 0, math.radians(35))
scene.collection.objects.link(sun)
fill = bpy.data.objects.new("Fill", bpy.data.lights.new("Fill", "AREA"))
fill.data.energy = 300; fill.data.size = 4; fill.location = (-3, 4, 3)
fill.rotation_euler = (math.radians(-55), math.radians(-35), 0)
scene.collection.objects.link(fill)

cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
cam.data.lens = 50
scene.collection.objects.link(cam); scene.camera = cam
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"; scene.cycles.samples = 32; scene.cycles.use_denoising = True
scene.render.resolution_x, scene.render.resolution_y = 1280, 860
scene.view_settings.view_transform = "Standard"


def shoot(name, pos, target=(0, 0, 0)):
    cam.location = pos
    d = Vector(target) - Vector(pos)
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = os.path.join(OUT, name)
    bpy.ops.render.render(write_still=True)


shoot("preview-front-3q.png", (4.2, 5.6, 2.6), (0, 0.1, -0.05))
shoot("preview-rear-3q.png", (-4.4, -5.4, 2.8), (0, -0.1, 0))
shoot("preview-side.png", (7.5, 0, 0.6), (0, 0, 0))
