"""Procedural low-poly city taxi race car for Roblox ("Need to Type").
Original design: boxy sunny-yellow cab, black checker band along the sides,
small roof sign, silver bumpers, 4 separate wheels.
Designed in studs (matching the in-game CarTemplate), scaled to meters at 0.28 m/stud.
Nose = Blender +Y, up = +Z. FBX exported with default axes -> nose on Roblox -Z.
Run: python3 build_city_taxi.py --out /path/to/folder
"""
import bpy, bmesh, math, sys, os
from mathutils import Vector, Matrix

OUT = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else "/tmp/taxi_out"
os.makedirs(OUT, exist_ok=True)
STUD = 0.28

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

def mat(name, rgb, emit=0.0, rough=0.45, metal=0.0):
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

M_YELLOW = mat("TaxiYellow", (1.0, 0.76, 0.03), rough=0.3)
M_CHECK = mat("CheckerBlack", (0.02, 0.02, 0.022), rough=0.35)
M_SILVER = mat("BumperSilver", (0.78, 0.8, 0.83), rough=0.22, metal=0.85)
M_GLASS = mat("Glass", (0.06, 0.1, 0.16), rough=0.08)
M_SIGN = mat("SignWhite", (0.96, 0.95, 0.9), rough=0.35)
M_TRIM = mat("TrimBlack", (0.05, 0.05, 0.055), rough=0.6)
M_TAIL = mat("TailRed", (0.9, 0.05, 0.04), emit=1.5, rough=0.3)
M_TIRE = mat("TireBlack", (0.04, 0.04, 0.045), rough=0.85)
M_GLOW = mat("GlowHeadlight", (1.0, 0.95, 0.75), emit=6.0)

def new_obj(name, bm, material, angle=None):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    me.materials.append(material)
    for p in me.polygons:
        p.use_smooth = False
    if angle is not None:
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(angle))
        ob.select_set(False)
    return ob

def prism_x(bm, prof, x0, x1, bevel=0.0):
    """Extrude a side profile [(y,z),...] across X from x0 to x1; optional chamfer on cap rims."""
    tmp = bmesh.new()
    vs = [tmp.verts.new((x0, y, z)) for (y, z) in prof]
    f = tmp.faces.new(vs)
    r = bmesh.ops.extrude_face_region(tmp, geom=[f])
    nv = [g for g in r["geom"] if isinstance(g, bmesh.types.BMVert)]
    bmesh.ops.translate(tmp, verts=nv, vec=(x1 - x0, 0, 0))
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    if bevel:
        caps = [f for f in tmp.faces if abs(f.normal.x) > 0.99]
        edges = {e for c in caps for e in c.edges}
        bmesh.ops.bevel(tmp, geom=list(edges), offset=bevel, segments=1, affect="EDGES",
                        profile=0.5, clamp_overlap=True)
    bmesh.ops.triangulate(tmp, faces=[f for f in tmp.faces if len(f.verts) > 4])
    me = bpy.data.meshes.new("tmp"); tmp.to_mesh(me); tmp.free()
    bm.from_mesh(me); bpy.data.meshes.remove(me)

def slab(bm, pts, normal, thick):
    """Flat polygon (3D points) thickened along normal (half in, half out)."""
    n = Vector(normal).normalized()
    tmp = bmesh.new()
    vs = [tmp.verts.new(Vector(p) - n * thick / 2) for p in pts]
    f = tmp.faces.new(vs)
    r = bmesh.ops.extrude_face_region(tmp, geom=[f])
    nv = [g for g in r["geom"] if isinstance(g, bmesh.types.BMVert)]
    bmesh.ops.translate(tmp, verts=nv, vec=n * thick)
    me = bpy.data.meshes.new("tmp"); tmp.to_mesh(me); tmp.free()
    bm.from_mesh(me); bpy.data.meshes.remove(me)

def box(bm, mn, mx, bevel=0.0, segs=1):
    c = [(a + b) / 2 for a, b in zip(mn, mx)]
    s = [b - a for a, b in zip(mn, mx)]
    tmp = bmesh.new()
    bmesh.ops.create_cube(tmp, size=1.0, matrix=Matrix.Translation(c) @ Matrix.Diagonal((*s, 1)))
    if bevel:
        bmesh.ops.bevel(tmp, geom=list(tmp.edges), offset=bevel, segments=segs, affect="EDGES",
                        profile=0.5, clamp_overlap=True)
    me = bpy.data.meshes.new("tmp"); tmp.to_mesh(me); tmp.free()
    bm.from_mesh(me); bpy.data.meshes.remove(me)

# ---------------- dimensions (studs) ----------------
HW = 3.05                 # body half width
CHW = 2.7                 # cabin half width
WY_F, WY_R, WZ, WX = 3.6, -4.05, -1.13, 2.7
WHEEL_R, WHEEL_W, ARCH_R = 1.05, 0.95, 1.18
Z_BOT, Z_BELT, Z_ROOF = -1.5, 0.85, 2.6
YF, YR = 6.0, -6.0        # body front/rear (bumpers stick out further)

# ---------------- Body: lower tub with wheel arches + boxy cabin ----------------
def arch(yc):
    pts = [(yc - ARCH_R, Z_BOT)]
    for i in range(9):
        a = math.pi - math.pi * i / 8
        pts.append((yc + ARCH_R * math.cos(a), WZ + ARCH_R * math.sin(a)))
    pts.append((yc + ARCH_R, Z_BOT))
    return pts

lower = [(YR, Z_BOT)] + arch(WY_R) + arch(WY_F) + [
    (YF, Z_BOT), (YF + 0.2, Z_BOT + 0.4), (YF + 0.2, Z_BELT - 0.25), (YF, Z_BELT),
    (YR, Z_BELT), (YR - 0.2, Z_BELT - 0.25), (YR - 0.2, Z_BOT + 0.4)]
# cabin side profile (front windshield slope, rear window slope)
CF0, CF1, CR1, CR0 = (2.75, Z_BELT - 0.05), (1.15, Z_ROOF), (-2.85, Z_ROOF), (-4.4, Z_BELT - 0.05)
cabin = [CF0, CF1, CR1, CR0]

bm = bmesh.new()
prism_x(bm, lower, -HW, HW, bevel=0.1)
prism_x(bm, cabin, -CHW, CHW, bevel=0.12)
body = new_obj("Body", bm, M_YELLOW)

# ---------------- Glass: windshield, rear window, 4 side windows ----------------
bm = bmesh.new()
def lerp(a, b, t): return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
def slope_pts(p0, p1, inset_x, t0=0.12, t1=0.9):
    a, b = lerp(p0, p1, t0), lerp(p0, p1, t1)
    return [(-inset_x, a[0], a[1]), (inset_x, a[0], a[1]), (inset_x, b[0], b[1]), (-inset_x, b[0], b[1])]
d = Vector((0, CF1[0] - CF0[0], CF1[1] - CF0[1])); nf = Vector((0, d.z, -d.y)).normalized()
if nf.y < 0: nf = -nf
slab(bm, slope_pts(CF0, CF1, CHW - 0.3), nf, 0.06)
d = Vector((0, CR1[0] - CR0[0], CR1[1] - CR0[1])); nr = Vector((0, d.z, -d.y)).normalized()
if nr.y > 0: nr = -nr
slab(bm, slope_pts(CR0, CR1, CHW - 0.3), nr, 0.06)
# side windows: follow the pillars, split by a B-pillar
zb, zt = Z_BELT + 0.22, Z_ROOF - 0.22
def y_front(z): return CF0[0] + (z - CF0[1]) * (CF1[0] - CF0[0]) / (CF1[1] - CF0[1]) - 0.28
def y_rear(z): return CR0[0] + (z - CR0[1]) * (CR1[0] - CR0[0]) / (CR1[1] - CR0[1]) + 0.28
BP0, BP1 = -0.55, -0.95
for sx in (-1, 1):
    x = sx * CHW
    front = [(y_front(zb), zb), (y_front(zt), zt), (BP0, zt), (BP0, zb)]
    rear = [(BP1, zb), (BP1, zt), (y_rear(zt), zt), (y_rear(zb), zb)]
    for poly in (front, rear):
        slab(bm, [(x, y, z) for (y, z) in poly], (1, 0, 0), 0.06)
glass = new_obj("Glass", bm, M_GLASS)

# ---------------- Checker band along both sides (black squares only) ----------------
bm = bmesh.new()
COLS, ROWS = 44, 2
y0, y1 = YR + 0.2, YF - 0.2
z0, z1 = 0.14, 0.66
sy, sz = (y1 - y0) / COLS, (z1 - z0) / ROWS
for sx in (-1, 1):
    for i in range(COLS):
        for j in range(ROWS):
            if (i + j) % 2 == 0:
                ya, za = y0 + i * sy, z0 + j * sz
                xa = sx * HW
                box(bm, (xa - 0.02, ya, za), (xa + 0.02, ya + sy, za + sz))
# matching checker row on the roof sign faces (front and back)
SIGN_Y, SIGN_D = -0.85, 0.8
SIGN_Z0 = Z_ROOF + 0.22
SIGN_BW, SIGN_TW, SIGN_H = 1.25, 1.0, 0.72
for sy_ in (-1, 1):
    yface = SIGN_Y + sy_ * SIGN_D / 2
    n = 8
    w = 2 * SIGN_TW * 0.92
    s = w / n
    for i in range(n):
        if i % 2 == 0:
            xa = -w / 2 + i * s
            box(bm, (xa, yface - 0.02, SIGN_Z0 + 0.06), (xa + s, yface + 0.02, SIGN_Z0 + 0.06 + s))
checker = new_obj("Checker", bm, M_CHECK)

# ---------------- Roof sign: small trapezoid box on a black plinth ----------------
bm = bmesh.new()
sign_prof = [(-SIGN_BW, SIGN_Z0), (SIGN_BW, SIGN_Z0), (SIGN_TW, SIGN_Z0 + SIGN_H), (-SIGN_TW, SIGN_Z0 + SIGN_H)]
tmp = bmesh.new()
vs = [tmp.verts.new((x, SIGN_Y - SIGN_D / 2, z)) for (x, z) in sign_prof]
f = tmp.faces.new(vs)
r = bmesh.ops.extrude_face_region(tmp, geom=[f])
bmesh.ops.translate(tmp, verts=[g for g in r["geom"] if isinstance(g, bmesh.types.BMVert)], vec=(0, SIGN_D, 0))
bmesh.ops.bevel(tmp, geom=list(tmp.edges), offset=0.06, segments=1, affect="EDGES", clamp_overlap=True)
me = bpy.data.meshes.new("tmp"); tmp.to_mesh(me); tmp.free(); bm.from_mesh(me); bpy.data.meshes.remove(me)
sign = new_obj("RoofSign", bm, M_SIGN)

# ---------------- Trim: grille, sign plinth, mirrors, door seams ----------------
bm = bmesh.new()
box(bm, (-0.95, SIGN_Y - 0.3, Z_ROOF - 0.05), (0.95, SIGN_Y + 0.3, SIGN_Z0), bevel=0.04)    # plinth
box(bm, (-1.35, YF + 0.16, -0.75), (1.35, YF + 0.26, 0.3), bevel=0.04)                     # grille
for k in range(3):
    zz = -0.55 + k * 0.3
    box(bm, (-1.2, YF + 0.24, zz), (1.2, YF + 0.3, zz + 0.1))                              # grille bars
for sx in (-1, 1):
    box(bm, (sx * HW - 0.05 if sx > 0 else -HW - 0.45, 2.35, 1.0),
            (HW + 0.45 if sx > 0 else -HW + 0.05, 2.75, 1.35), bevel=0.05)                 # mirrors
    for yy in (2.3, -0.75):                                                                # door seams
        box(bm, (sx * HW - 0.025, yy - 0.03, -1.0), (sx * HW + 0.025, yy + 0.03, 0.12))
trim = new_obj("Trim", bm, M_TRIM)

# ---------------- Bumpers (silver) ----------------
bm = bmesh.new()
box(bm, (-2.95, YF - 0.1, -1.4), (2.95, YF + 0.5, -0.82), bevel=0.14, segs=2)
box(bm, (-2.95, YR - 0.5, -1.4), (2.95, YR + 0.1, -0.82), bevel=0.14, segs=2)
bumpers = new_obj("Bumpers", bm, M_SILVER, angle=40)

# ---------------- Lights ----------------
bm = bmesh.new()
for sx in (-1, 1):
    box(bm, (sx * 1.75 if sx > 0 else -2.75, YF + 0.14, -0.2) , (2.75 if sx > 0 else -1.75, YF + 0.28, 0.42), bevel=0.05)
glow = new_obj("Glow", bm, M_GLOW)
bm = bmesh.new()
for sx in (-1, 1):
    box(bm, (2.05 if sx > 0 else -2.85, YR - 0.28, -0.1), (2.85 if sx > 0 else -2.05, YR - 0.14, 0.45), bevel=0.04)
tail = new_obj("Taillights", bm, M_TAIL)

# ---------------- Wheels: 4 separate, origin at hub, spin axis X ----------------
def wheel(name, x, y, z):
    bm = bmesh.new()
    rot = Matrix.Rotation(math.radians(90), 4, "Y")
    bmesh.ops.create_cone(bm, cap_ends=True, segments=18, radius1=WHEEL_R, radius2=WHEEL_R,
                          depth=WHEEL_W, matrix=rot)
    rim = [e for e in bm.edges if all(abs(abs(v.co.x) - WHEEL_W / 2) < 1e-4 for v in e.verts)
           and all(v.co.yz.length > WHEEL_R - 1e-3 for v in e.verts)]
    bmesh.ops.bevel(bm, geom=rim, offset=0.14, segments=2, affect="EDGES", profile=0.5)
    outer = 1 if x > 0 else -1
    for f in [f for f in bm.faces if abs(f.normal.x) > 0.99 and f.normal.x * outer > 0]:
        bmesh.ops.inset_region(bm, faces=[f], thickness=0.3)
        bmesh.ops.translate(bm, verts=list(f.verts), vec=(-0.12 * outer, 0, 0))
    o = new_obj(name, bm, M_TIRE, angle=35)
    o.location = (x, y, z)
    return o

wheels = [wheel("WheelFL", -WX, WY_F, WZ), wheel("WheelFR", WX, WY_F, WZ),
          wheel("WheelRL", -WX, WY_R, WZ), wheel("WheelRR", WX, WY_R, WZ)]

car = [body, glass, checker, sign, trim, bumpers, glow, tail, *wheels]

# ---------------- Center at origin, studs -> meters ----------------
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
    t = len(o.data.loop_triangles); tris += t
    report.append(f"  {o.name}: tris={t} origin={tuple(round(v, 3) for v in o.location)}")
report = [f"triangles={tris}", f"size_m=({size.x:.3f} W, {size.y:.3f} L, {size.z:.3f} H)",
          f"size_studs=({size.x/STUD:.2f} W, {size.y/STUD:.2f} L, {size.z/STUD:.2f} H)",
          f"bbox_center=({((mn+mx)/2).x:.4f}, {((mn+mx)/2).y:.4f}, {((mn+mx)/2).z:.4f})"] + report
print("\n".join(report))
open(os.path.join(OUT, "city-taxi-stats.txt"), "w").write("\n".join(report) + "\n")

for o in bpy.context.view_layer.objects:
    o.select_set(o in car)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "city-taxi.blend"))
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "city-taxi.fbx"), use_selection=True,
                         object_types={"MESH"}, axis_forward="-Z", axis_up="Y",
                         apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                         mesh_smooth_type="FACE", bake_space_transform=False,
                         add_leaf_bones=False, path_mode="AUTO")

if "--no-render" in sys.argv:
    sys.exit(0)

# ---------------- Preview renders ----------------
gbm = bmesh.new(); bmesh.ops.create_grid(gbm, x_segments=1, y_segments=1, size=30)
gme = bpy.data.meshes.new("Ground"); gbm.to_mesh(gme)
ground = bpy.data.objects.new("Ground", gme); scene.collection.objects.link(ground)
ground.location.z = mn.z
gme.materials.append(mat("Asphalt", (0.16, 0.17, 0.19), rough=0.8))
world = bpy.data.worlds.new("W"); scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.7, 0.9, 1)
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

shoot("preview-front-3q.png", (4.2, 5.6, 2.4), (0, 0.1, -0.05))
shoot("preview-rear-3q.png", (-4.4, -5.4, 2.6), (0, -0.1, 0))
shoot("preview-side.png", (7.5, 0, 0.6), (0, 0, 0))
