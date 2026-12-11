"""Low-poly tuned delivery van race car for Roblox ("Need to Type").
Studs layout matched to CarTemplate wheel hubs, scaled 0.28 m/stud. Nose +Y, up +Z.
Meshes (one color each): Body (teal, paintable), Stripes (orange pinstripes), Bolts (white
lightning bolts), Glass (dark), Trim (charcoal), Spoiler (charcoal roof wing), Glow (orange
headlights), Taillights, Hubcaps (silver, static), WheelFL/FR/RL/RR (origin at hub, spin X;
rear wheels bigger)."""
import bpy, bmesh, math, sys, os
from mathutils import Vector, Matrix

OUT = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else "/tmp/van/out"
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

M_BODY = mat("RustyOrange", (0.62, 0.19, 0.04), rough=0.55)
M_TRIM = mat("DarkGray", (0.09, 0.09, 0.10), rough=0.6, metal=0.3)
M_GLASS = mat("Glass", (0.10, 0.16, 0.22), rough=0.08)
M_GLOW = mat("WarmLight", (1.0, 0.78, 0.42), emit=8.0)
M_TAIL = mat("TailRed", (0.85, 0.05, 0.03), emit=3.0)
M_CREAM = mat("Cream", (0.93, 0.87, 0.70), rough=0.3, metal=0.2)
M_TIRE = mat("Tire", (0.035, 0.035, 0.04), rough=0.85)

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

# ================= Tuned delivery van (studs) =================
GROUND = -1.5
FR_R, FR_W = 1.15, 1.05          # front wheels
RR_R, RR_W = 1.55, 1.5           # big rear wheels
WX_F, WX_R = 2.7, 2.8
WY_F, WY_R = 3.6, -4.05
ZF, ZR = GROUND + FR_R, GROUND + RR_R
NOSE, TAIL = 6.2, -6.1
BOT, BELT, ROOF = -1.0, 1.8, 4.2
W = 2.4

M_BOLT = mat("BoltWhite", (0.95, 0.95, 0.95), rough=0.4)
M_STRIPE = mat("StripeOrange", (1.0, 0.38, 0.02), rough=0.45)
M_HEAD = mat("HeadOrange", (1.0, 0.45, 0.05), emit=6.0)
M_SILVER = mat("Silver", (0.75, 0.77, 0.8), rough=0.25, metal=0.8)
M_BODY.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.0, 0.42, 0.40, 1)
M_BODY.diffuse_color = (0.0, 0.42, 0.40, 1)
M_GLASS.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.02, 0.03, 0.04, 1)

def arch(bm, x0, x1, cy, cz, r_in, r_out, a0=-12, a1=192, segs=12):
    """Half-ring fender flare around a wheel (axis X)."""
    rings = []
    for k in range(segs + 1):
        a = math.radians(a0 + (a1 - a0) * k / segs)
        dy, dz = math.cos(a), math.sin(a)
        rings.append([bm.verts.new((x, cy + dy * r, cz + dz * r)) for (x, r) in
                      ((x0, r_in), (x1, r_in), (x1, r_out), (x0, r_out))])
    for k in range(segs):
        a, b = rings[k], rings[k + 1]
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rings[0]); bm.faces.new(list(reversed(rings[-1])))

def slab(bm, pts, n, thick):
    """Flat plate from a polygon (points on a surface), raised along normal n."""
    n = Vector(n)
    outer = [bm.verts.new(Vector(p) + n * thick) for p in pts]
    inner = [bm.verts.new(Vector(p) - n * 0.02) for p in pts]
    bm.faces.new(outer); bm.faces.new(list(reversed(inner)))
    for i in range(len(pts)):
        j = (i + 1) % len(pts)
        bm.faces.new((inner[i], inner[j], outer[j], outer[i]))

# ---------------- Body (teal, paintable) ----------------
bm = bmesh.new()
box(bm, -W, W, TAIL, 4.3, BOT, BELT, bevel=0.2, segs=2)                     # lower shell
hull(bm, [(-W, 4.2, BOT), (W, 4.2, BOT), (W, NOSE, BOT), (-W, NOSE, BOT)],     # short sloped nose
         [(-2.3, 4.2, BELT), (2.3, 4.2, BELT), (2.3, NOSE - 0.35, BELT - 0.1), (-2.3, NOSE - 0.35, BELT - 0.1)],
     bevel=0.2, segs=2)
GH_B = [(-W, TAIL + 0.05, BELT), (W, TAIL + 0.05, BELT), (W, 4.3, BELT), (-W, 4.3, BELT)]
GH_T = [(-2.2, TAIL + 0.2, ROOF), (2.2, TAIL + 0.2, ROOF), (2.2, 1.6, ROOF), (-2.2, 1.6, ROOF)]
hull(bm, GH_B, GH_T, bevel=0.18, segs=2)                                    # tall cargo box + slanted windshield
for sx in (-1, 1):                                                          # widebody flares
    x0, x1 = sorted((sx * 2.25, sx * (WX_F + FR_W / 2 + 0.12)))
    arch(bm, x0, x1, WY_F, ZF, FR_R + 0.12, FR_R + 0.42)
    x0, x1 = sorted((sx * 2.25, sx * (WX_R + RR_W / 2 + 0.12)))
    arch(bm, x0, x1, WY_R, ZR, RR_R + 0.12, RR_R + 0.45)
body = new_obj("Body", bm, M_BODY)

# ---------------- Side stripes (orange, two pinstripes each side) ----------------
bm = bmesh.new()
for sx in (-1, 1):
    x0, x1 = sorted((sx * (W - 0.02), sx * (W + 0.04)))
    for z0, z1 in ((-0.72, -0.5), (-0.36, -0.28)):
        box(bm, x0, x1, TAIL + 0.15, NOSE - 0.15, z0, z1)
stripes = new_obj("Stripes", bm, M_STRIPE, angle=10)

# ---------------- Lightning bolts (white, one each side, pointing forward) ----------------
BOLT = [(0.15, 1.0), (-0.45, -0.05), (-0.05, -0.05), (-0.25, -1.0), (0.5, 0.15), (0.1, 0.15)]
bm = bmesh.new()
S, CY, CZ, TH = 1.85, -0.1, 0.7, math.radians(-12)
pts = []
for (u, v) in BOLT:
    # lay the bolt on its side so the tip points forward (+Y), tilted slightly down
    y = CY + S * (-v * math.cos(TH) + u * math.sin(TH))
    z = CZ + S * (u * math.cos(TH) + v * math.sin(TH))
    pts.append((W, y, z))
slab(bm, pts, (1, 0, 0), 0.05)
bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="EAR_CLIP")
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bmesh.ops.mirror(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], axis="X")   # left side copy
bmesh.ops.reverse_faces(bm, faces=[f for f in bm.faces if f.calc_center_median().x < 0])  # mirror flips winding
bolts = new_obj("Bolts", bm, M_BOLT, angle=10)

# ---------------- Glass (dark tint) ----------------
bm = bmesh.new()
b, t = [Vector(p) for p in GH_B], [Vector(p) for p in GH_T]
pane(bm, [b[2], b[3], t[3], t[2]], inset=0.25)                              # windshield
def side_x(z):
    return W - 0.2 * (z - BELT) / (ROOF - BELT)
def front_y(z):
    return 4.3 - (z - BELT) * (4.3 - 1.6) / (ROOF - BELT)
for sx in (-1, 1):
    zs = (BELT + 0.3, ROOF - 0.3)
    q = [(0.0, zs[0]), (front_y(zs[0]) - 0.4, zs[0]), (front_y(zs[1]) - 0.4, zs[1]), (0.0, zs[1])]
    pts = [(sx * side_x(z), y, z) for (y, z) in q]
    if sx < 0:
        pts.reverse()
    slab(bm, pts, (sx, 0, 0.08), 0.04)
# small twin rear-door windows
for sx in (-1, 1):
    x0, x1 = sorted((sx * 0.25, sx * 1.75))
    box(bm, x0, x1, TAIL - 0.04, TAIL + 0.2, 2.6, 3.8)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
glass = new_obj("Glass", bm, M_GLASS, angle=10)

# ---------------- Trim (charcoal) ----------------
bm = bmesh.new()
box(bm, -2.0, 2.0, TAIL + 0.3, NOSE - 0.4, BOT - 0.15, BOT + 0.3)            # underbody
box(bm, -2.55, 2.55, NOSE - 0.25, NOSE + 0.25, BOT - 0.12, -0.15, bevel=0.12, segs=2)  # front lip bumper
box(bm, -2.5, 2.5, TAIL - 0.3, TAIL + 0.15, BOT - 0.1, -0.2, bevel=0.12, segs=2)       # rear bumper
box(bm, -1.6, 1.6, NOSE - 0.05, NOSE + 0.1, -0.05, 0.75, bevel=0.05)          # grille
for sx in (-1, 1):                                                           # side skirts
    x0, x1 = sorted((sx * 2.2, sx * 2.6))
    box(bm, x0, x1, WY_R + 1.95, WY_F - 1.6, BOT - 0.1, BOT + 0.2, bevel=0.05)
    x0, x1 = sorted((sx * 2.4, sx * 2.85))                                    # mirrors
    box(bm, x0, x1, 3.05, 3.3, 2.3, 2.75, bevel=0.06)
box(bm, -0.06, 0.06, TAIL - 0.05, TAIL + 0.05, 0.0, 3.95)                     # rear door seam
for sx in (-1, 1):                                                           # twin exhaust tips
    cyl(bm, (sx * 0.9, TAIL - 0.2, BOT + 0.05), 0.2, 0.5, "Y", segs=10)
trim = new_obj("Trim", bm, M_TRIM)

# ---------------- Roof spoiler (charcoal) ----------------
bm = bmesh.new()
hull(bm, [(-2.45, TAIL - 0.35, 4.75), (2.45, TAIL - 0.35, 4.75), (2.45, TAIL + 1.0, 4.95), (-2.45, TAIL + 1.0, 4.95)],
         [(-2.45, TAIL - 0.35, 4.9), (2.45, TAIL - 0.35, 4.9), (2.45, TAIL + 1.0, 5.05), (-2.45, TAIL + 1.0, 5.05)],
     bevel=0.04)
for sx in (-1, 1):
    box(bm, sx * 1.3 - 0.1, sx * 1.3 + 0.1, TAIL + 0.3, TAIL + 0.75, ROOF - 0.05, 4.85)   # struts
    x0, x1 = sorted((sx * 2.45, sx * 2.58))
    box(bm, x0, x1, TAIL - 0.45, TAIL + 1.1, 4.5, 5.25, bevel=0.03)                     # endplates
spoiler = new_obj("Spoiler", bm, M_TRIM)

# ---------------- Glow (orange headlights) ----------------
bm = bmesh.new()
for sx in (-1, 1):
    x0, x1 = sorted((sx * 0.95, sx * 2.15))
    hull(bm, [(x0, NOSE - 0.32, 0.95), (x1, NOSE - 0.32, 0.95), (x1, NOSE - 0.05, 0.95), (x0, NOSE - 0.05, 0.95)],
             [(x0, NOSE - 0.42, 1.4), (x1, NOSE - 0.42, 1.4), (x1, NOSE - 0.2, 1.4), (x0, NOSE - 0.2, 1.4)])
glow = new_obj("Glow", bm, M_HEAD, angle=10)

# ---------------- Taillights ----------------
bm = bmesh.new()
for sx in (-1, 1):
    x0, x1 = sorted((sx * 1.95, sx * 2.38))
    box(bm, x0, x1, TAIL - 0.06, TAIL + 0.05, 0.3, 2.4)
tail = new_obj("Taillights", bm, M_TAIL, angle=10)

# ---------------- Wheels (origin at hub, spin axis X) ----------------
def wheel(name, x, y, z, R, Wd):
    bm = bmesh.new()
    cyl(bm, (0, 0, 0), R, Wd, "X", segs=18)
    rim = [e for e in bm.edges if all(abs(abs(v.co.x) - Wd/2) < 1e-4 and v.co.yz.length > R - 1e-3 for v in e.verts)]
    bmesh.ops.bevel(bm, geom=rim, offset=0.15 * R, segments=1, affect="EDGES", profile=0.5)
    for side in (-1, 1):
        caps = [f for f in bm.faces if f.normal.x * side > 0.99]
        for f in caps:
            bmesh.ops.inset_region(bm, faces=[f], thickness=0.3 * R)
            bmesh.ops.translate(bm, verts=list(f.verts), vec=(-0.1 * side, 0, 0))
    n = 18
    for k in range(n):
        a = 2 * math.pi * (k + 0.5) / n
        m = (Matrix.Rotation(a, 4, "X") @ Matrix.Translation((0, 0, R + 0.02))
             @ Matrix.Diagonal((Wd * 0.85, 0.22 * R, 0.08, 1)))
        bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    o = new_obj(name, bm, M_TIRE, angle=35)
    o.location = (x, y, z)
    return o

wheels = [wheel("WheelFL", -WX_F, WY_F, ZF, FR_R, FR_W), wheel("WheelFR", WX_F, WY_F, ZF, FR_R, FR_W),
          wheel("WheelRL", -WX_R, WY_R, ZR, RR_R, RR_W), wheel("WheelRR", WX_R, WY_R, ZR, RR_R, RR_W)]

# ---------------- Hubcaps (silver, round deep-dish rims; static) ----------------
bm = bmesh.new()
for (x, y, z, R, Wd) in [(-WX_F, WY_F, ZF, FR_R, FR_W), (WX_F, WY_F, ZF, FR_R, FR_W),
                         (-WX_R, WY_R, ZR, RR_R, RR_W), (WX_R, WY_R, ZR, RR_R, RR_W)]:
    s = 1 if x > 0 else -1
    fx = x + s * (Wd / 2 - 0.1)
    cyl(bm, (fx + s * 0.04, y, z), 0.68 * R, 0.1, "X", segs=18)
    cyl(bm, (fx + s * 0.12, y, z), 0.2 * R, 0.12, "X", segs=10)
hubs = new_obj("Hubcaps", bm, M_SILVER, angle=35)
car = [body, stripes, bolts, glass, trim, spoiler, glow, tail, hubs, *wheels]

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
open(os.path.join(OUT, "tuned-van-stats.txt"), "w").write("\n".join(report) + "\n")

for o in bpy.context.view_layer.objects:
    o.select_set(o in car)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "tuned-van.blend"))
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "tuned-van.fbx"), use_selection=True,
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
