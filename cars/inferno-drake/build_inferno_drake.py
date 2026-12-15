"""Inferno Drake - Secret car for "Need to Type" (boss drop only), original model from kb's dragon-hypercar concept art.
Dark red dragon-scale hypercar: curved horns, black back spines, bat-wing spoiler (Wing_R/Wing_L flap in game),
slit orange dragon eyes, a fanged glowing mouth (FireMouth: the fire-breath point in game), orange rims, round glowing exhaust.
Body uses an embedded dragon-scale texture (DragonScales.png, made by this script) via planar UVs.
Run: python3 build_inferno_drake.py --out <dir> [--norender] [--more]
Built on legendary-cars/build_legendary.py (same scale: studs -> meters at 0.28, nose Blender +Y).
"""
import bpy, bmesh, math, sys, os, json
from mathutils import Vector, Matrix

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
def arg(k, d=None):
    return args[args.index(k) + 1] if k in args else d
CAR = arg("--car", "infernodrake")
OUT = arg("--out", "/tmp/drake")
RENDER = "--norender" not in args
os.makedirs(OUT, exist_ok=True)
STUD = 0.28

# ---------------------------------------------------------------- car table
# colors are Roblox rgb 0-255. kind: plastic / neon / metal / glass
CARS = {
 "infernodrake": dict(name="Inferno Drake", body=(255, 255, 255), accent=(30, 20, 22), glow=(255, 140, 20), rim=(255, 100, 15),
                      wing="bat", extras=["dragon", "swoosh"]),
}
C = CARS[CAR]
TRIM = (20, 20, 24)
GLASS = (18, 16, 26)
TIRE = (16, 16, 18)
COLORS = {"Body": (C["body"], "plastic"), "Accent": (C["accent"], "plastic"), "Glass": (GLASS, "glass"),
          "Trim": (TRIM, "plastic"), "Glow": (C["glow"], "neon"), "RimGlow": (C["rim"], "neon")}
for w in ("WheelFL", "WheelFR", "WheelRL", "WheelRR"):
    COLORS[w] = (TIRE, "plastic")

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

def lin(c):
    return tuple((v / 255.0) ** 2.2 for v in c)

def mat(name, rgb255, kind):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    rgb = lin(rgb255)
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = {"plastic": 0.35, "neon": 0.4, "metal": 0.25, "glass": 0.05}[kind]
    b.inputs["Metallic"].default_value = 1.0 if kind == "metal" else 0.0
    if kind == "neon":
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = 6.0
    m.diffuse_color = (*rgb, 1)
    return m

# ---------------------------------------------------------------- geometry helpers
def bevel_verts(bm, verts, bevel, segs):
    vs = set(verts)
    es = [e for e in bm.edges if e.verts[0] in vs and e.verts[1] in vs]
    bmesh.ops.bevel(bm, geom=es, offset=bevel, segments=segs, affect="EDGES", profile=0.5)

def box(bm, x0, x1, y0, y1, z0, z1, bevel=0.0, segs=1):
    m = Matrix.Translation(((x0+x1)/2, (y0+y1)/2, (z0+z1)/2)) @ Matrix.Diagonal((x1-x0, y1-y0, z1-z0, 1))
    r = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    if bevel > 0:
        bevel_verts(bm, r["verts"], bevel, segs)

def hull(bm, bottom, top):
    vb = [bm.verts.new(p) for p in bottom]
    vt = [bm.verts.new(p) for p in top]
    bm.faces.new(list(reversed(vb))); bm.faces.new(vt)
    n = len(bottom)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((vb[i], vb[j], vt[j], vt[i]))

def cyl(bm, center, radius, depth, axis="Y", segs=16, r2=None):
    rot = {"X": Matrix.Rotation(math.radians(90), 4, "Y"),
           "Y": Matrix.Rotation(math.radians(90), 4, "X"),
           "Z": Matrix.Identity(4)}[axis]
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=radius,
                          radius2=radius if r2 is None else r2, depth=depth,
                          matrix=Matrix.Translation(center) @ rot)

def cone_to(bm, base, tip, r, segs=6):
    """Cone from base point to tip point."""
    base, tip = Vector(base), Vector(tip)
    d = tip - base
    q = d.normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=0.0, depth=d.length,
                          matrix=Matrix.Translation((base + tip) / 2) @ q)

def sphere(bm, c, r, sx=1, sy=1, sz=1, segs=10, rings=6):
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=r,
                              matrix=Matrix.Translation(c) @ Matrix.Diagonal((sx, sy, sz, 1)))

def loft(bm, rings, cap=True):
    """rings: list of lists of points (same count), consecutive rings joined by quads."""
    vr = [[bm.verts.new(p) for p in r] for r in rings]
    n = len(rings[0])
    for a, b in zip(vr, vr[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if cap:
        bm.faces.new(vr[0]); bm.faces.new(list(reversed(vr[-1])))

def ribbon(bm, pts, u, v, hw, ht, taper=None):
    """Bar along a path. u = width direction, v = thickness direction (vectors)."""
    u, v = Vector(u).normalized(), Vector(v).normalized()
    rings = []
    for i, p in enumerate(pts):
        s = taper[i] if taper else 1.0
        p = Vector(p)
        w = hw * s
        rings.append([p - u*w - v*ht, p + u*w - v*ht, p + u*w + v*ht, p - u*w + v*ht])
    loft(bm, rings)

def plate(bm, outline, thick, mtx=Matrix.Identity(4)):
    """Flat ngon plate (outline in local XY), thickness along local Z, then transformed."""
    bot = [bm.verts.new(mtx @ Vector((x, y, -thick/2))) for x, y in outline]
    top = [bm.verts.new(mtx @ Vector((x, y, thick/2))) for x, y in outline]
    bm.faces.new(top); bm.faces.new(list(reversed(bot)))
    n = len(outline)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bot[i], bot[j], top[j], top[i]))

def flame(bm, base, length, r0, back=(0, -1, 0), rise=0.6, wiggle=0.25, flat=0.55, segs=7, phase=0.0):
    base = Vector(base); back = Vector(back).normalized()
    side = back.cross(Vector((0, 0, 1))).normalized()
    up = side.cross(back).normalized()
    rings = []
    for k in range(segs + 1):
        t = k / segs
        c = base + back * (length * t) + up * (rise * t * t) + side * (wiggle * math.sin(t * 3.2 + phase))
        r = max(r0 * (1 - t) ** 0.9, 0.015)
        ring = []
        for a in range(6):
            ang = 2 * math.pi * a / 6
            ring.append(c + side * (math.cos(ang) * r * flat) + up * (math.sin(ang) * r))
        rings.append(ring)
    loft(bm, rings)

def ring_torus(bm, center, R, w, t, axis="X", segs=28):
    """Flat ring (washer) facing along axis."""
    rings = []
    c = Vector(center)
    for k in range(segs):
        a = 2 * math.pi * k / segs
        if axis == "X":
            d = Vector((0, math.cos(a), math.sin(a))); n = Vector((1, 0, 0))
        else:
            d = Vector((math.cos(a), math.sin(a), 0)); n = Vector((0, 0, 1))
        rings.append([c + d*(R - w) - n*t, c + d*(R + w) - n*t, c + d*(R + w) + n*t, c + d*(R - w) + n*t])
    vr = [[bm.verts.new(p) for p in r] for r in rings]
    for i in range(segs):
        a, b = vr[i], vr[(i + 1) % segs]
        for q in range(4):
            j = (q + 1) % 4
            bm.faces.new((a[q], a[j], b[j], b[q]))

# ---------------------------------------------------------------- body profile (studs)
# (y, hw, zb, zbelt, ws, zs, zt): half width, bottom, beltline, shoulder x/z, centre top z
KEYS = [
    (7.0, 0.8, 0.5, 0.62, 0.55, 0.7, 0.66),
    (6.4, 1.9, 0.45, 0.85, 1.4, 1.1, 0.95),
    (5.8, 2.9, 0.45, 1.15, 2.3, 1.85, 1.2),
    (4.8, 3.25, 0.42, 1.55, 2.45, 2.55, 1.5),
    (3.7, 3.3, 0.42, 1.75, 2.3, 2.85, 1.7),
    (2.5, 3.2, 0.42, 1.75, 2.3, 2.6, 1.95),
    (1.2, 2.95, 0.42, 1.6, 2.4, 2.35, 2.2),
    (-0.5, 2.85, 0.42, 1.55, 2.3, 2.4, 2.35),
    (-2.2, 3.2, 0.42, 1.75, 2.4, 2.7, 2.4),
    (-4.0, 3.4, 0.45, 1.95, 2.45, 3.05, 2.4),
    (-5.6, 3.3, 0.55, 2.0, 2.5, 2.9, 2.35),
    (-6.5, 3.05, 0.8, 1.9, 2.7, 2.7, 2.2),
]
NOSE, TAIL = KEYS[0][0], KEYS[-1][0]

def P(y):
    if y >= KEYS[0][0]: return KEYS[0][1:]
    if y <= KEYS[-1][0]: return KEYS[-1][1:]
    for a, b in zip(KEYS, KEYS[1:]):
        if a[0] >= y >= b[0]:
            t = (a[0] - y) / (a[0] - b[0])
            t = t * t * (3 - 2 * t)
            return tuple(av + (bv - av) * t for av, bv in zip(a[1:], b[1:]))

def body_ring(y):
    hw, zb, zbelt, ws, zs, zt = P(y)
    tw = min(0.45 * ws, 1.4)
    R = [(hw*0.78, zb), (hw*0.95, zb + 0.3*(zbelt - zb)), (hw*1.04, zbelt), (hw*0.9, zbelt + 0.2*(zs - zbelt)),
         (ws, zs), (ws*0.92, zs + 0.06), (tw, zt)]
    L = [(-x, z) for x, z in reversed(R)]
    return [Vector((x, y, z)) for x, z in R + L]

def top_z(y): return P(y)[5]
def belt(y): return P(y)[0], P(y)[2]

FX, FY, FR, FW = 2.72, 3.7, 1.25, 1.0
RX, RY, RR, RW = 2.78, -4.0, 1.35, 1.25

parts = {}
def part(name, color=None, kind="plastic"):
    if name not in parts:
        parts[name] = bmesh.new()
        if color is not None:
            COLORS[name] = (color, kind)
    return parts[name]

# ---------------------------------------------------------------- Body
bm = bmesh.new()
ys = [NOSE - (NOSE - TAIL) * i / 24 for i in range(25)]
loft(bm, [body_ring(y) for y in ys])
me = bpy.data.meshes.new("Body"); bm.to_mesh(me); bm.free()
body = bpy.data.objects.new("Body", me); scene.collection.objects.link(body)
sub = body.modifiers.new("Smooth", "SUBSURF"); sub.levels = 1; sub.render_levels = 1
bpy.context.view_layer.objects.active = body
bpy.ops.object.modifier_apply(modifier="Smooth")
cbm = bmesh.new()
for (x, y, r) in [(FX, FY, FR + 0.16), (RX, RY, RR + 0.16)]:
    for sx in (-1, 1):
        cyl(cbm, (sx * (x + 0.65), y, r - 0.16), r, 2.4, "X", segs=24)
cme = bpy.data.meshes.new("Cut"); cbm.to_mesh(cme); cbm.free()
cutter = bpy.data.objects.new("Cut", cme); scene.collection.objects.link(cutter)
mod = body.modifiers.new("Arches", "BOOLEAN")
mod.operation = "DIFFERENCE"; mod.object = cutter; mod.solver = "EXACT"
bpy.context.view_layer.objects.active = body
bpy.ops.object.modifier_apply(modifier="Arches")
bpy.data.objects.remove(cutter)
parts["Body"] = bmesh.new(); parts["Body"].from_mesh(body.data)
bpy.data.objects.remove(body)

# ---------------------------------------------------------------- Glass canopy
CAN = [(2.6, 0.25, 0.02), (1.4, 1.45, 0.85), (0.2, 1.65, 1.4), (-1.1, 1.6, 1.45), (-2.3, 1.35, 0.95), (-3.6, 0.3, 0.05)]
rings = []
for y, w, h in CAN:
    b0 = top_z(y) - 0.12
    rings.append([Vector(p) for p in [(-w, y, b0), (w, y, b0), (w*0.92, y, b0 + h*0.6), (w*0.5, y, b0 + h),
                                      (-w*0.5, y, b0 + h), (-w*0.92, y, b0 + h*0.6)]])
loft(part("Glass"), rings)
bmesh.ops.subdivide_edges(part("Glass"), edges=part("Glass").edges[:], cuts=1, use_grid_fill=True, smooth=1.0)

# ---------------------------------------------------------------- Accent: splitter, skirts, diffuser, intakes
A = part("Accent")
box(A, -2.7, 2.7, 5.7, 6.85, 0.28, 0.5, bevel=0.08)                       # front splitter
for sx in (-1, 1):
    hwm = P(0.0)[0]
    x0, x1 = sorted((sx * (hwm - 0.35), sx * (hwm + 0.12)))
    box(A, x0, x1, RY + 1.5, FY - 1.35, 0.3, 0.85, bevel=0.08)            # side skirt
box(A, -2.6, 2.6, TAIL - 0.15, TAIL + 1.4, 0.3, 0.85, bevel=0.06)         # diffuser
T = part("Trim")
for i in range(5):                                                         # diffuser fins
    x = -1.6 + i * 0.8
    box(T, x - 0.06, x + 0.06, TAIL - 0.2, TAIL + 1.0, 0.15, 0.8)
for sx in (-1, 1):                                                         # side intakes (dark scoops at the waist)
    pts = []
    for k in range(6):
        y = 1.2 - k * 0.6
        hw, zb, zbelt, *_ = P(y)
        pts.append((sx * (hw - 0.05), y, zbelt - 0.35))
    ribbon(T, pts, (0, 0, 1), (1, 0, 0), 0.38, 0.12, taper=[0.4, 0.8, 1, 1, 0.9, 0.5])
box(T, -2.2, 2.2, NOSE - 0.55, NOSE + 0.05, 0.55, 0.95, bevel=0.05)        # front grille mouth

if "twotone" in C["extras"]:                                               # accent hood stripe + roof spine
    pts = [(0, y, top_z(y) + 0.02) for y in [6.45, 5.8, 5.0, 4.0, 3.0, 2.3]]
    ribbon(A, pts, (1, 0, 0), (0, 0, 1), 0.75, 0.05, taper=[0.35, 0.8, 1, 1, 1, 0.9])
    pts = [(0, y, top_z(y) + 0.02) for y in [-3.3, -4.2, -5.2, -6.3]]
    ribbon(A, pts, (1, 0, 0), (0, 0, 1), 0.7, 0.05)
    for sx in (-1, 1):                                                     # fender-top blades
        pts = []
        for y in [5.6, 4.8, 3.9, 3.0, 2.2]:
            hw, zb, zbelt, ws, zs, zt = P(y)
            pts.append((sx * ws, y, zs + 0.02))
        ribbon(A, pts, (1, 0, 0), (0, 0, 1), 0.32, 0.05, taper=[0.4, 1, 1, 0.8, 0.3])

# ---------------------------------------------------------------- Glow: headlights, tail bar, underglow
G = part("Glow")
if not {"roundlamps", "orbs", "beak", "dragon"} & set(C["extras"]):
    for sx in (-1, 1):                                                     # slit headlights
        pts = []
        for k in range(5):
            y = 6.1 - k * 0.32
            hw, zb, zbelt, ws, zs, zt = P(y)
            pts.append((sx * (hw * 0.62 + k * 0.1), y + 0.22, zbelt + 0.18 + k * 0.12))
        ribbon(G, pts, (0, 0, 1), (0, 1, 0), 0.09, 0.12, taper=[0.5, 1, 1, 0.8, 0.4])
box(G, -2.7, 2.7, TAIL - 0.12, TAIL + 0.05, 1.55, 1.75)                   # full-width tail bar
for sx in (-1, 1):
    x0, x1 = sorted((sx * 1.6, sx * 2.8))
    box(G, x0, x1, TAIL - 0.16, TAIL + 0.05, 1.3, 2.0, bevel=0.05)
    hwm = P(0.0)[0]
    x0, x1 = sorted((sx * (hwm - 0.3), sx * (hwm - 0.05)))
    box(G, x0, x1, RY + 1.6, FY - 1.45, 0.18, 0.3)                       # underglow strip

if "swoosh" in C["extras"]:                                                # rising glow line along the door
    for sx in (-1, 1):
        pts = []
        for k in range(7):
            y = 2.3 - k * 0.8
            hw, zb, zbelt, *_ = P(y)
            pts.append((sx * (hw + 0.03), y, zbelt - 0.55 + k * 0.12))
        ribbon(G, pts, (0, 0, 1), (1, 0, 0), 0.07, 0.04, taper=[0.3, 1, 1, 1, 1, 0.8, 0.3])

# ---------------------------------------------------------------- rear wings
def wing_plate(bm, z, y0, y1, span, tilt=0.12, th=0.16):
    """Airfoil plate between y0 (front) and y1 (back), leading edge lower."""
    hull(bm, [(-span, y0, z), (span, y0, z), (span, y1, z + tilt), (-span, y1, z + tilt)],
             [(-span, y0, z + th), (span, y0, z + th), (span, y1, z + tilt + th*0.6), (-span, y1, z + tilt + th*0.6)])

def struts(bm, z, ys=(-5.2,), xs=(1.1,)):
    for y in ys:
        for x in xs:
            for sx in (-1, 1):
                base = top_z(y)
                hull(bm, [(sx*x - 0.08, y - 0.35, base - 0.1), (sx*x + 0.08, y - 0.35, base - 0.1),
                          (sx*x + 0.08, y + 0.25, base - 0.1), (sx*x - 0.08, y + 0.25, base - 0.1)],
                         [(sx*x - 0.08, y - 0.55, z), (sx*x + 0.08, y - 0.55, z),
                          (sx*x + 0.08, y - 0.15, z), (sx*x - 0.08, y - 0.15, z)])

def endplates(bm, z0, z1, y0, y1, span, sweep=0.6, spikes=False):
    for sx in (-1, 1):
        x0, x1 = sorted((sx * span, sx * (span + 0.12)))
        outline = [(y0 + 0.3, z0), (y1 - 0.2, z0 - 0.15), (y1 - sweep, z1 + 0.4), (y0 - 0.1, z1 + 0.1)]
        if not spikes:
            outline = [(y0 + 0.3, z0), (y1 - 0.2, z0 - 0.15), (y1 - sweep - 0.5, z1 + 0.8), (y1 - 0.1, z1 + 0.2), (y0 - 0.1, z1 + 0.1)]
        if spikes:
            outline = [(y0 + 0.3, z0), (y1 - 0.2, z0 - 0.15), (y1 - 0.9, z1 + 1.1), (y1 - 0.3, z1 + 0.3),
                       (y0 - 0.3, z1 + 0.9), (y0 - 0.2, z1 + 0.2)]
        bot = [(x0, a, b) for a, b in outline]
        vb = [bm.verts.new(p) for p in bot]
        vt = [bm.verts.new((x1, a, b)) for a, b in outline]
        bm.faces.new(vb); bm.faces.new(list(reversed(vt)))
        for i in range(len(outline)):
            j = (i + 1) % len(outline)
            bm.faces.new((vb[i], vb[j], vt[j], vt[i]))

W = C.get("wing")
WB = part("WingPart", C["wingcol"], "plastic") if "wingcol" in C and W else part("Accent")
if W == "high" or W == "fin":
    zw = 4.6 if "house" in C["extras"] else 3.95
    wing_plate(WB, zw, -4.9, -6.4, 3.1)
    struts(T, zw)
    endplates(WB, zw - 0.5, zw + 0.3, -4.7, -6.6, 3.1, sweep=1.2 if W == "fin" else 0.6)
    if W == "fin":
        for sx in (-1, 1):                                                 # tall swept fins
            outline = [(0, 0), (1.9, 0.9), (2.1, 1.6), (0.9, 0.9), (0, 0.6)]
            m = Matrix.Translation((sx * 3.15, -4.8, zw)) @ Matrix.Rotation(math.radians(90), 4, "Y") \
                @ Matrix.Rotation(math.radians(-90), 4, "Z")
            pl = [(-y, -x) for x, y in outline]
            plate(WB, [(a, b) for a, b in pl], 0.1, Matrix.Translation((sx * 3.18, -4.8, zw + 0.1)) @
                  Matrix.Rotation(math.radians(90), 4, "Y"))
elif W == "twin":
    wing_plate(WB, 3.55, -4.9, -6.3, 3.0)
    wing_plate(WB, 4.35, -5.2, -6.5, 3.0)
    struts(T, 4.35)
    endplates(WB, 3.2, 4.6, -4.7, -6.6, 3.0)
elif W == "tall":
    wing_plate(WB, 4.7, -5.0, -6.5, 3.2, tilt=0.25)
    struts(T, 4.7, xs=(0.9, 2.0))
    endplates(WB, 3.6, 5.0, -4.6, -6.6, 3.2, sweep=1.4)
elif W == "swept":
    wing_plate(WB, 3.7, -4.9, -6.3, 2.9)
    struts(T, 3.7)
    for sx in (-1, 1):                                                     # upswept blade tips
        outline = [(0, 0), (2.2, 0.4), (2.6, 1.9), (1.0, 0.7)]
        plate(WB, outline, 0.1, Matrix.Translation((sx * 2.98, -4.7, 3.6)) @ Matrix.Rotation(math.radians(90), 4, "Y")
              @ Matrix.Rotation(math.radians(-90), 4, "Z") @ Matrix.Diagonal((1, -1, 1, 1)) if False else
              Matrix.Translation((sx * 2.98, -4.7, 3.6)) @ Matrix.Rotation(math.radians(90), 4, "Y")
              @ Matrix.Rotation(math.radians(90), 4, "Z") @ Matrix.Diagonal((-1, 1, 1, 1)))
elif W == "bat":
    wing_plate(WB, 3.95, -4.9, -6.4, 2.35)                                # short centre plane, bat wings on its ends
    struts(T, 3.95)
elif W == "spiky":
    wing_plate(WB, 3.9, -4.9, -6.4, 3.1)
    struts(T, 3.9)
    endplates(WB, 3.4, 4.2, -4.7, -6.6, 3.1, spikes=True)

# ---------------------------------------------------------------- extras
pivots = {}   # objects whose origin is not the car center: name -> pivot point (studs)
X = C["extras"]

def blade(bm, base_y, z0, height, x, back=1.4, thick=0.12, sx=1):
    """Shark-fin blade standing on the body, front at base_y, raking back."""
    outline = [(base_y, z0), (base_y - back * 1.6, z0), (base_y - back * 1.9, z0 + height), (base_y - back * 1.2, z0 + height * 0.7)]
    vb = [bm.verts.new((x - thick/2, a, b)) for a, b in outline]
    vt = [bm.verts.new((x + thick/2, a, b)) for a, b in outline]
    bm.faces.new(vb); bm.faces.new(list(reversed(vt)))
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((vb[i], vb[j], vt[j], vt[i]))

if "rearfins" in X:                                                        # twin shark fins on the haunches
    for sx in (-1, 1):
        blade(part("Body"), -3.0, 2.6, 1.0, sx * 2.0, back=1.1)
        blade(part("Accent"), 3.0, 2.2, 0.55, sx * 2.35, back=0.9)        # small front fender fins

if "beak" in X:                                                            # long pointed nose blade
    hull(A, [(-0.9, 6.4, 0.35), (0.9, 6.4, 0.35), (0.15, 8.0, 0.45), (-0.15, 8.0, 0.45)],
            [(-0.9, 6.4, 0.6), (0.9, 6.4, 0.6), (0.15, 8.0, 0.55), (-0.15, 8.0, 0.55)])
    for sx in (-1, 1):                                                     # red eye lamps
        sphere(G, (sx * 1.7, 5.75, 1.45), 0.28, sx=1.8, sy=1.0, sz=0.6, segs=8, rings=5)

if "engine" in X or "blower" in X:
    E = part("Engine", (235, 180, 45) if "engine" in X else (235, 190, 60), "metal")
    box(T, -1.4, 1.4, -2.9, -4.8, 2.0, 2.75, bevel=0.1)                    # engine block on the deck
    for sx in (-1, 1):                                                     # cam covers
        x0, x1 = sorted((sx * 0.35, sx * 1.25))
        box(E, x0, x1, -3.0, -4.7, 2.75, 3.0, bevel=0.08)
    if "blower" in X:                                                      # supercharger + scoop sticking up
        box(E, -0.9, 0.9, -2.6, -4.0, 3.0, 3.6, bevel=0.1)
        hull(T, [(-0.8, -2.2, 3.6), (0.8, -2.2, 3.6), (0.8, -3.6, 3.6), (-0.8, -3.6, 3.6)],
                [(-0.8, -2.0, 4.5), (0.8, -2.0, 4.5), (0.8, -3.4, 4.3), (-0.8, -3.4, 4.3)])
        for sx in (-1, 1):                                                 # chrome side pipes
            for k in range(3):
                y = -2.0 - k * 0.6
                cyl(E, (sx * 3.2, y - 1.0, 1.25), 0.16, 0.9, "X", segs=8)
            cyl(E, (sx * 3.55, -3.6, 1.25), 0.2, 1.5, "Y", segs=10)
    else:
        for k in range(4):                                                 # crane: open intake trumpets
            for sx in (-1, 1):
                cyl(E, (sx * 0.8, -3.1 - k * 0.45, 3.15), 0.16, 0.4, "Z", segs=8)

if "tanks" in X:                                                           # red nitro bottles on the flanks
    K = part("Tank", (220, 30, 30), "plastic")
    for sx in (-1, 1):
        cyl(K, (sx * 2.45, -3.0, 3.05), 0.55, 2.4, "Y", segs=14)
        sphere(K, (sx * 2.45, -1.8, 3.05), 0.55, sy=0.6, segs=14, rings=6)
        sphere(K, (sx * 2.45, -4.2, 3.05), 0.55, sy=0.6, segs=14, rings=6)
        for yy in (-2.3, -3.7):
            ring_torus(part("Engine", (235, 190, 60), "metal"), (sx * 2.45, yy, 3.05), 0.57, 0.05, 0.1, axis="Y")

def wings(outline, root, tilt, thick=0.1, sweep_rot=0.0):
    """Wing_R / Wing_L: outline in (outward, along-y) from the root, tilted up by `tilt` degrees."""
    for nm, sx in (("Wing_R", 1), ("Wing_L", -1)):
        bm = part(nm, C.get("wingcol", C["accent"]), "plastic")
        m = Matrix.Rotation(math.radians(-tilt * sx), 4, "Y") @ Matrix.Diagonal((sx, 1, 1, 1))
        plate(bm, outline, thick, m)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        pivots[nm] = Vector((sx * root[0], root[1], root[2]))

if "cranewings" in X:
    outline = [(0, 0.6), (1.2, 0.2), (2.6, -0.8), (3.6, -2.2), (3.2, -2.3), (2.4, -1.8), (2.6, -2.6),
               (1.8, -2.2), (1.7, -2.9), (0.9, -2.0), (0, -1.4)]
    wings(outline, (2.45, -1.0, 2.55), 22)
    C["wingcol"] = C["body"]
    COLORS["Wing_R"] = COLORS["Wing_L"] = (C["body"], "plastic")
    for sx in (-1, 1):                                                     # gold leading-edge trims
        pts = [(sx * (2.45 + 1.2 * math.cos(math.radians(22)) * t / 1.2), -0.4 - 0.4 * t, 0) for t in []]

if "mothwings" in X:
    outline = [(0, 0.5), (1.0, 0.9), (2.2, 0.6), (3.0, -0.3), (3.3, -1.4), (2.8, -2.2), (2.2, -2.0),
               (1.6, -2.6), (0.9, -2.3), (0, -1.6)]
    wings(outline, (2.4, -3.3, 2.85), 18)
    O = part("Orbs", C["glow"], "neon")
    for sx in (-1, 1):
        sphere(O, (sx * 1.95, 5.55, 1.45), 0.55, sy=0.75, segs=14, rings=8)  # big round headlamps
        sphere(O, (sx * 3.25, -1.0, 1.75), 0.38, segs=10, rings=6)          # side orb lamps
        sphere(O, (sx * 2.1, -6.45, 2.05), 0.3, segs=8, rings=5)            # round tail lamps
    for sx in (-1, 1):                                                     # wing "eye spots"
        pass

if "foxears" in X:
    for sx in (-1, 1):
        hull(part("Body"), [(sx * 1.2 - 0.5, -3.6, 2.3), (sx * 1.2 + 0.5, -3.6, 2.3), (sx * 1.2 + 0.5, -4.6, 2.3), (sx * 1.2 - 0.5, -4.6, 2.3)],
             [(sx * 1.25 - 0.04, -4.5, 3.9), (sx * 1.25 + 0.04, -4.5, 3.9), (sx * 1.25 + 0.04, -4.7, 3.9), (sx * 1.25 - 0.04, -4.7, 3.9)])
if "swirls" in X:                                                          # ink swirl glow lines
    for sx in (-1, 1):
        for (y0, zoff, ph) in [(5.2, 0.0, 0.0), (1.6, -0.2, 1.4), (-2.6, 0.1, 2.7)]:
            pts = []
            for k in range(9):
                y = y0 - k * 0.42
                hw, zb, zbelt, ws, zs, zt = P(y)
                pts.append((sx * (hw + 0.03), y, zbelt - 0.35 + zoff + 0.35 * math.sin(k * 0.8 + ph)))
            ribbon(G, pts, (0, 0, 1), (1, 0, 0), 0.08, 0.04, taper=[0.3, 0.7, 1, 1, 1, 1, 0.9, 0.6, 0.2])

if "sealring" in X:                                                        # glowing seal on each door
    for sx in (-1, 1):
        hw = P(-0.6)[0]
        c = (sx * (hw + 0.05), -0.6, 1.25)
        ring_torus(G, c, 0.75, 0.07, 0.04, axis="X", segs=28)
        ring_torus(G, c, 0.45, 0.05, 0.04, axis="X", segs=20)
        for a in range(3):                                                 # triangle sigil
            a0, a1 = 2 * math.pi * a / 3 + math.pi / 2, 2 * math.pi * (a + 1) / 3 + math.pi / 2
            p0 = Vector(c) + Vector((0, math.cos(a0) * 0.7, math.sin(a0) * 0.7))
            p1 = Vector(c) + Vector((0, math.cos(a1) * 0.7, math.sin(a1) * 0.7))
            ribbon(G, [p0, p1], (0, 0, 1) if abs(p1.y - p0.y) > 0.3 else (0, 1, 0), (1, 0, 0), 0.04, 0.04)

if "house" in X:                                                           # haunted mansion on the rear deck
    H = part("House", C["housecol"], "plastic")
    Wn = part("Windows", C["wincol"], "neon")
    zb = 2.35
    box(H, -1.3, 1.3, -3.4, -4.9, zb, zb + 0.95)
    hull(H, [(-1.45, -3.3, zb + 0.95), (1.45, -3.3, zb + 0.95), (1.45, -5.0, zb + 0.95), (-1.45, -5.0, zb + 0.95)],
            [(-1.45, -4.12, zb + 1.6), (1.45, -4.12, zb + 1.6), (1.45, -4.18, zb + 1.6), (-1.45, -4.18, zb + 1.6)])
    box(H, 0.7, 1.4, -3.3, -4.0, zb, zb + 1.9)                             # tower
    cone_to(H, (1.05, -3.65, zb + 1.9), (1.05, -3.65, zb + 2.9), 0.55, segs=4)
    box(H, -1.6, -1.0, -4.4, -5.1, zb, zb + 1.35)                          # side wing
    cone_to(H, (-1.3, -4.75, zb + 1.35), (-1.3, -4.75, zb + 2.0), 0.48, segs=4)
    for x in (-0.8, -0.2, 0.4):
        box(Wn, x - 0.15, x + 0.15, -3.36, -3.42, zb + 0.35, zb + 0.7)
    box(Wn, 0.9, 1.2, -3.26, -3.3, zb + 1.2, zb + 1.55)
    for sx in (-1, 1):
        box(Wn, sx * 1.31 - 0.03, sx * 1.31 + 0.03, -3.8, -4.2, zb + 0.35, zb + 0.7)

if "ghostflames" in X or "koifins" in X:
    nm = "SideFlame" if "ghostflames" in X else "Fins"
    col = C["glow"] if "ghostflames" in X else C["fincol"]
    Fm = part(nm, col, "neon")
    for sx in (-1, 1):
        if "ghostflames" in X:
            for (y, z, L, r, ph) in [(FY - 0.9, 1.0, 2.4, 0.55, 0.0), (FY - 1.0, 1.9, 1.8, 0.4, 1.2),
                                     (RY - 1.1, 1.2, 3.0, 0.6, 0.5), (RY - 1.2, 2.3, 2.2, 0.45, 2.0)]:
                flame(Fm, (sx * 3.25, y, z), L, r, rise=0.5, wiggle=0.2 * sx, phase=ph)
        else:
            for (y, z, L, r, ph) in [(-5.6, 2.6, 3.2, 0.7, 0.0), (-5.8, 1.6, 2.6, 0.55, 1.0), (-4.5, 3.3, 2.8, 0.5, 2.1)]:
                flame(Fm, (sx * 2.6, y, z), L, r, rise=1.1, wiggle=0.35 * sx, phase=ph)
            flame(Fm, (sx * 3.2, 4.6, 2.0), 2.2, 0.45, rise=0.7, wiggle=0.2 * sx)
    if "koifins" in X:                                                     # dorsal fin on the roof
        blade(part("Accent"), -0.6, top_z(-0.6) + 1.3, 0.9, 0.0, back=1.0)

if "lanterns" in X or "sidelanterns" in X:
    L = part("Lanterns", C["lanterncol"], "neon")
    spots = []
    if "lanterns" in X:
        spots += [(sx * 3.3, -5.6, 2.9) for sx in (-1, 1)]
    if "sidelanterns" in X:
        spots += [(sx * 3.45, 1.5, 2.05) for sx in (-1, 1)]
    for (x, y, z) in spots:
        cyl(L, (x, y, z), 0.45, 0.8, "Z", segs=12)
        sphere(L, (x, y, z), 0.5, sz=0.85, segs=12, rings=6)
        cyl(T, (x, y, z + 0.5), 0.3, 0.12, "Z", segs=10)
        cyl(T, (x, y, z - 0.5), 0.3, 0.12, "Z", segs=10)
        box(T, x - 0.03, x + 0.03, y - 0.03, y + 0.03, z + 0.5, z + 0.95)   # hanger
    if "sidelanterns" in X:
        for sx in (-1, 1):                                                 # little arms from the cowl
            box(T, sorted((sx * 2.7, sx * 3.48))[0], sorted((sx * 2.7, sx * 3.48))[1], 1.45, 1.55, 2.95, 3.05)

if "roundlamps" in X:
    for sx in (-1, 1):
        sphere(G, (sx * 1.95, 5.55, 1.45), 0.55, sy=0.75, segs=14, rings=8)
        sphere(G, (sx * 0.95, 6.25, 0.95), 0.3, sy=0.7, segs=10, rings=6)

if "spikes" in X:                                                          # dragon spines
    S = part("Accent")
    for sx in (-1, 1):
        for k, y in enumerate([5.0, 4.2, 3.4, 2.6]):                       # front fender spikes
            hw, zb, zbelt, ws, zs, zt = P(y)
            cone_to(S, (sx * ws, y, zs - 0.05), (sx * (ws + 0.5), y - 0.9, zs + 0.7 - k * 0.08), 0.22)
        for k, y in enumerate([-2.6, -3.4, -4.2, -5.0, -5.8]):             # rear haunch spikes
            hw, zb, zbelt, ws, zs, zt = P(y)
            cone_to(S, (sx * ws, y, zs - 0.05), (sx * (ws + 0.6), y - 1.0, zs + 0.9 + k * 0.08), 0.26)
    for k, y in enumerate([-3.2, -3.9, -4.6]):                             # roof-spine spikes
        cone_to(S, (0, y, top_z(y)), (0, y - 0.7, top_z(y) + 0.8), 0.22)
if "cracks" in X:                                                          # glowing lava cracks
    import random
    rnd = random.Random(7)
    for sx in (-1, 1):
        for (y0, n) in [(6.0, 5), (2.2, 6), (-2.4, 6)]:
            pts = []
            for k in range(n):
                y = y0 - k * 0.55
                hw, zb, zbelt, ws, zs, zt = P(y)
                pts.append((sx * (hw + 0.03), y, zbelt - 0.2 + rnd.uniform(-0.35, 0.35)))
            ribbon(G, pts, (0, 0, 1), (1, 0, 0), 0.06, 0.04, taper=[0.3] + [1] * (n - 2) + [0.3])
        for k, y in enumerate([5.0, 4.2, 3.4, -2.6, -3.4, -4.2, -5.0]):    # glowing spike roots
            hw, zb, zbelt, ws, zs, zt = P(y)
            sphere(G, (sx * ws, y, zs - 0.05), 0.2, segs=6, rings=4)


# ---------------------------------------------------------------- dragon parts (Inferno Drake)
def tube(bm, pts, radii, segs=8):
    """Tapered round tube along a polyline (for horns / bones)."""
    pts = [Vector(p) for p in pts]
    rings = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        a = d.cross(Vector((0, 0, 1)))
        if a.length < 1e-3: a = d.cross(Vector((1, 0, 0)))
        a.normalize(); b = d.cross(a).normalized()
        r = max(radii[i], 0.01)
        rings.append([p + a * math.cos(2 * math.pi * k / segs) * r + b * math.sin(2 * math.pi * k / segs) * r for k in range(segs)])
    loft(bm, rings)

def tplate(bm, outline, thick, mtx):
    """Like plate() but with the faces triangulated properly (works for concave outlines like bat wings)."""
    from mathutils.geometry import tessellate_polygon
    tris = tessellate_polygon([[Vector((x, y, 0)) for x, y in outline]])
    bot = [bm.verts.new(mtx @ Vector((x, y, -thick/2))) for x, y in outline]
    top = [bm.verts.new(mtx @ Vector((x, y, thick/2))) for x, y in outline]
    for a, b, c in tris:
        bm.faces.new((top[a], top[b], top[c])); bm.faces.new((bot[c], bot[b], bot[a]))
    n = len(outline)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bot[i], bot[j], top[j], top[i]))

def can_top(y):
    for (y0, w0, h0), (y1, w1, h1) in zip(CAN, CAN[1:]):
        if y0 >= y >= y1:
            t = (y0 - y) / (y0 - y1)
            return top_z(y) - 0.12 + h0 + (h1 - h0) * t
    return top_z(y)

if "dragon" in X:
    HN = part("Horns", (34, 20, 22), "plastic")
    for sx in (-1, 1):
        # big curved horns rising from the front fenders, sweeping back and up
        hw, zb, zbelt, ws, zs, zt = P(4.9)
        base = Vector((sx * ws * 0.9, 4.9, zs - 0.1))
        pts, rad = [], []
        for k in range(9):
            t = k / 8
            pts.append(base + Vector((sx * (0.45 * t), -3.1 * t, 0.1 + 1.45 * math.sin(t * math.pi * 0.55) - 0.25 * t * t)))
            rad.append(0.38 * (1 - t) ** 0.85 + 0.02)
        tube(HN, pts, rad, segs=10)
        # little brow horns above the eyes
        hw, zb, zbelt, ws, zs, zt = P(5.9)
        cone_to(HN, (sx * ws * 0.75, 5.9, zs), (sx * (ws * 0.75 + 0.35), 4.9, zs + 0.75), 0.2, segs=6)

    S = part("Spines", (28, 18, 20), "plastic")
    # back spines: down the hood, over the roof, down the rear deck
    spine_ys = [5.4, 4.6, 3.8, 3.0] + [1.6, 0.6, -0.4, -1.4, -2.4] + [-3.9, -4.6]
    for k, y in enumerate(spine_ys):
        z0 = can_top(y) - 0.05 if 2.6 > y > -3.6 else top_z(y) - 0.05
        h = 0.45 + 0.5 * math.sin(min(1, (6.0 - y) / 8.0) * math.pi * 0.9)
        blade(S, y + 0.35, z0, h, 0.0, back=0.42 + 0.06 * h, thick=0.16)
    # twin rows of black chevron scales on the hood + spike rows on the haunches
    for sx in (-1, 1):
        for k, y in enumerate([5.6, 4.9, 4.2, 3.5]):
            z = top_z(y) + 0.02
            hull(S, [(sx * 0.35, y, z - 0.08), (sx * 1.05, y - 0.15, z - 0.12), (sx * 0.95, y - 0.55, z - 0.12), (sx * 0.3, y - 0.45, z - 0.08)],
                    [(sx * 0.4, y - 0.05, z + 0.08), (sx * 0.95, y - 0.2, z + 0.02), (sx * 1.25, y - 0.75, z + 0.0), (sx * 0.35, y - 0.5, z + 0.06)])
        for k, y in enumerate([-2.4, -3.2, -4.0, -4.8, -5.6]):
            hw, zb, zbelt, ws, zs, zt = P(y)
            cone_to(S, (sx * ws * 0.95, y, zs - 0.08), (sx * (ws * 0.95 + 0.25), y - 0.8, zs + 0.55 + 0.1 * k), 0.2, segs=5)

    # slit dragon eyes: big almond lamps on the front corners with a black slit pupil
    E = part("Eyes", (255, 150, 20), "neon")
    for sx in (-1, 1):
        pts = []
        for k in range(7):
            y = 6.25 - k * 0.3
            hw, zb, zbelt, ws, zs, zt = P(y)
            pts.append((sx * (hw * 0.6 + k * 0.17), y + 0.18, zbelt + 0.12 + k * 0.13))
        ribbon(E, pts, (0, 0, 1), (0, 1, 0), 0.2, 0.13, taper=[0.25, 0.7, 1, 1.05, 0.95, 0.65, 0.25])
        px, py, pz = pts[3]
        hull(part("Accent"), [(px - 0.05, py + 0.12, pz - 0.18), (px + 0.05, py + 0.12, pz - 0.18), (px + 0.05, py + 0.2, pz - 0.18), (px - 0.05, py + 0.2, pz - 0.18)],
             [(px - 0.02, py + 0.12, pz + 0.18), (px + 0.02, py + 0.12, pz + 0.18), (px + 0.02, py + 0.2, pz + 0.18), (px - 0.02, py + 0.2, pz + 0.18)])

    # the mouth: glowing maw in the grille (fire-breath origin in game) with fangs
    FM = part("FireMouth", (255, 110, 20), "neon")
    box(FM, -1.5, 1.5, 6.95, 7.12, 0.58, 0.92, bevel=0.04)
    for k in range(7):
        x = -1.35 + k * 0.45
        cone_to(part("Accent"), (x, 7.16, 0.95), (x, 7.22, 0.7 if k % 2 == 0 else 0.78), 0.1, segs=5)   # upper fangs
        if k % 2:
            cone_to(part("Accent"), (x, 7.16, 0.55), (x, 7.2, 0.72), 0.08, segs=5)                  # lower fangs
    for sx in (-1, 1):                                                     # nostrils
        sphere(FM, (sx * 0.45, 6.95, 1.05), 0.1, sx=1.6, sz=0.6, segs=6, rings=4)

    # round glowing exhaust in a hex housing (rear centre)
    box(part("Accent"), -0.95, 0.95, TAIL - 0.25, TAIL + 0.3, 0.75, 2.2, bevel=0.15, segs=2)
    cyl(G, (0, TAIL - 0.27, 1.45), 0.55, 0.12, "Y", segs=20)

    # bat wings on the spoiler ends (flap in game): membrane in the (out, up) plane, raked back 28 deg
    bat = [(0, -0.15), (0.35, 0.75), (1.2, 1.45), (2.3, 1.9), (3.3, 2.15),
           (2.85, 1.15), (2.45, 1.4), (2.05, 0.55), (1.6, 0.9), (1.1, 0.1), (0.65, 0.4), (0.25, -0.3)]
    for nm, sx in (("Wing_R", 1), ("Wing_L", -1)):
        bm = part(nm, (200, 55, 25), "plastic")
        m = Matrix.Diagonal((sx, 1, 1, 1)) @ Matrix.Rotation(math.radians(90 + 28), 4, "X")
        tplate(bm, bat, 0.12, m)
        for tip in [(3.3, 2.15), (2.85, 1.15), (2.05, 0.55), (1.1, 0.1)]:   # finger bones on the back face
            a0 = m @ Vector((0.15, 0.1, 0.09)); b0 = m @ Vector((tip[0], tip[1], 0.09))
            tube(bm, [a0, (a0 + b0) / 2, b0], [0.1, 0.07, 0.02], segs=5)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        pivots[nm] = Vector((sx * 2.35, -5.7, 4.05))
        COLORS[nm] = ((200, 55, 25), "plastic")

# ---------------------------------------------------------------- sharp blades on every car
def side_plate(bm, sx, outline, out0=0.02, out1=0.2):
    vi = [bm.verts.new((sx * (P(y)[0] * 1.02 + out0), y, z)) for y, z in outline]
    vo = [bm.verts.new((sx * (P(y)[0] * 1.02 + out1), y, z)) for y, z in outline]
    bm.faces.new(vi); bm.faces.new(list(reversed(vo)))
    for i in range(len(outline)):
        j = (i + 1) % len(outline)
        bm.faces.new((vi[i], vi[j], vo[j], vo[i]))
for sx in (-1, 1):
    # dagger blade along the door, pointing back
    side_plate(part("Accent"), sx, [(2.2, 1.05), (1.6, 1.45), (-1.4, 1.9), (-2.7, 2.35), (-1.9, 1.55), (-0.2, 1.05)])
    # knife ridge on the front fender, pointing forward
    out = [(5.9, 0.0), (4.6, 0.0), (3.2, 0.0)]
    pts = []
    for y in (6.2, 5.2, 4.2, 3.2, 2.4):
        hw, zb, zbelt, ws, zs, zt = P(y)
        pts.append((sx * ws * 0.97, y, zs - 0.16))
    for a, b in zip(pts, pts[1:]):
        hull(part("Body"), [(a[0] - 0.06, a[1], a[2] - 0.05), (a[0] + 0.06, a[1], a[2] - 0.05), (b[0] + 0.06, b[1], b[2] - 0.05), (b[0] - 0.06, b[1], b[2] - 0.05)],
             [(a[0] - 0.01, a[1], a[2] + 0.18), (a[0] + 0.01, a[1], a[2] + 0.18), (b[0] + 0.01, b[1], b[2] + 0.18), (b[0] - 0.01, b[1], b[2] + 0.18)])
    # rear haunch kick-up spike at the tail corners
    hw, zb, zbelt, ws, zs, zt = P(-6.0)
    hull(part("Body"), [(sx * ws - 0.3, -5.0, zs - 0.1), (sx * ws + 0.3, -5.0, zs - 0.1), (sx * ws + 0.3, -6.4, zs - 0.1), (sx * ws - 0.3, -6.4, zs - 0.1)],
         [(sx * ws - 0.02, -6.2, zs + 0.55), (sx * ws + 0.02, -6.2, zs + 0.55), (sx * ws + 0.02, -6.9, zs + 0.75), (sx * ws - 0.02, -6.9, zs + 0.75)])
    # front splitter fangs
    hull(part("Accent"), [(sx * 2.0, 6.0, 0.3), (sx * 2.9, 6.0, 0.3), (sx * 2.9, 6.0, 0.5), (sx * 2.0, 6.0, 0.5)],
         [(sx * 2.5, 7.3, 0.38), (sx * 2.55, 7.3, 0.38), (sx * 2.55, 7.3, 0.42), (sx * 2.5, 7.3, 0.42)])

# ---------------------------------------------------------------- wheels + rim glow
def wheel(name, x, y, r, w):
    bm = bmesh.new()
    cyl(bm, (0, 0, 0), r, w, "X", segs=22)
    rim = [e for e in bm.edges if all(abs(abs(v.co.x) - w/2) < 1e-4 and v.co.yz.length > r - 1e-3 for v in e.verts)]
    bmesh.ops.bevel(bm, geom=rim, offset=0.14, segments=2, affect="EDGES", profile=0.5)
    sx = 1 if x > 0 else -1
    face = sx * (w / 2)
    cyl(bm, (face + sx * 0.01, 0, 0), r * 0.7, 0.06, "X", segs=20)          # dark dish
    cyl(bm, (face + sx * 0.06, 0, 0), r * 0.18, 0.12, "X", segs=10)         # hub cap
    for k in range(6):                                                     # twisted spokes
        a = 2 * math.pi * k / 6
        m = (Matrix.Translation((face + sx * 0.05, 0, 0)) @ Matrix.Rotation(a, 4, "X")
             @ Matrix.Translation((0, 0, r * 0.4)) @ Matrix.Rotation(math.radians(18), 4, "X")
             @ Matrix.Diagonal((0.08, 0.16, r * 0.55, 1)))
        bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    parts[name] = bm
    pivots[name] = Vector((x, y, r))
    ring_torus(part("RimGlow"), (x + sx * (w / 2 + 0.02), y, r), r * 0.74, 0.05, 0.03, axis="X", segs=24)

wheel("WheelFL", -FX, FY, FR, FW); wheel("WheelFR", FX, FY, FR, FW)
wheel("WheelRL", -RX, RY, RR, RW); wheel("WheelRR", RX, RY, RR, RW)


# ---------------------------------------------------------------- dragon-scale texture (Body)
import numpy as np
from PIL import Image
TEX_SPAN = 16.0                     # studs covered by the texture in each direction (no wrapping needed)
def make_scales(path, N=1024, cw=42, chh=27):
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    best_d = np.full((N, N), 9.0, np.float32); best_row = np.full((N, N), -1e9, np.float32)
    R = cw * 0.62
    rows = int(N / chh) + 3
    for r in range(-1, rows):
        off = (r % 2) * cw / 2
        cy = r * chh
        for c in range(-1, int(N / cw) + 2):
            cx = c * cw + off
            d = np.sqrt((xx - cx) ** 2 + ((yy - cy) * 1.15) ** 2) / R
            m = (d < 1.0) & (yy >= cy - 2) & (r > best_row - 0.5)
            m &= True
            sel = (d < 1.0) & (yy >= cy - R * 0.25)
            upd = sel & (r >= best_row)
            best_d = np.where(upd, d, best_d); best_row = np.where(upd, r, best_row)
    d = np.clip(best_d, 0, 1)
    lo = np.array([70, 6, 12], np.float32); hi = np.array([168, 26, 30], np.float32)
    col = lo + (hi - lo) * (1 - d[..., None] ** 1.6)
    edge = np.clip((d - 0.86) / 0.14, 0, 1)[..., None]
    col = col * (1 - edge) + np.array([28, 4, 8], np.float32) * edge
    noise = np.random.default_rng(3).normal(0, 5, (N, N, 1)).astype(np.float32)
    col = np.clip(col + noise, 0, 255).astype(np.uint8)
    Image.fromarray(col, "RGB").save(path)
SCALE_PNG = os.path.join(OUT, "DragonScales.png")
make_scales(SCALE_PNG)
scale_img = bpy.data.images.load(SCALE_PNG)
def scale_mat(name):
    m = mat(name, (255, 255, 255), "plastic")
    nt = m.node_tree
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = scale_img
    nt.links.new(t.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    return m
def scale_uv(me):
    uv = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        n = poly.normal
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            if abs(n.z) > 0.55:
                u, v = (co.y + TEX_SPAN / 2) / TEX_SPAN, (co.x + TEX_SPAN / 2) / TEX_SPAN
            else:
                u, v = (co.y + TEX_SPAN / 2) / TEX_SPAN, (co.z + 2.0) / TEX_SPAN
            uv.data[li].uv = (min(max(u, 0), 1), min(max(v, 0), 1))

# ---------------------------------------------------------------- objects
objs = []
for nm, bm in parts.items():
    if len(bm.verts) == 0:
        continue
    piv = pivots.get(nm)
    if piv is not None and not nm.startswith("Wing_"):
        bmesh.ops.translate(bm, verts=bm.verts, vec=Vector((0, 0, 0)))    # wheels were built at the origin
    if nm.startswith("Wing_"):
        pass                                                               # wings were built around the root
    if piv is None:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(nm); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(nm, me); scene.collection.objects.link(ob)
    if piv is not None:
        ob.location = piv
    rgb, kind = COLORS[nm]
    if nm == "Body":
        scale_uv(me); me.materials.append(scale_mat("BodyMat"))
    else:
        me.materials.append(mat(nm + "Mat", rgb, kind))
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(70 if nm in ("Body", "Glass", "Horns", "Wing_R", "Wing_L") else 40))
    ob.select_set(False)
    objs.append(ob)

# ---------------------------------------------------------------- stretch the whole car longer (kb 2026-12-14: "the car should be longer")
STRETCH = float(arg("--stretch", "1.2"))
if STRETCH != 1.0:
    for o in objs:
        if o.name.startswith("Wheel"):
            o.location.y *= STRETCH                                        # move wheels, keep them round
        elif o.name == "RimGlow":
            for v in o.data.vertices:                                      # rings move with their wheel, stay round
                cy = FY if v.co.y > 0 else RY
                v.co.y = cy * STRETCH + (v.co.y - cy)
        else:
            o.location.y *= STRETCH
            for v in o.data.vertices:
                v.co.y *= STRETCH
    bpy.context.view_layer.update()

# ---------------------------------------------------------------- center + scale to meters
def world_bbox(objs):
    pts = [o.matrix_world @ v.co for o in objs for v in o.data.vertices]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx

bpy.context.view_layer.update()
mn, mx = world_bbox(objs)
c = (mn + mx) / 2
for o in objs:
    if o.location.length > 1e-6:
        o.location = (o.location - c) * STUD
        o.data.transform(Matrix.Scale(STUD, 4))
    else:
        o.data.transform(Matrix.Scale(STUD, 4) @ Matrix.Translation(-c))
bpy.context.view_layer.update()
mn, mx = world_bbox(objs)
size = mx - mn
tris = 0; rep = []
for o in objs:
    o.data.calc_loop_triangles()
    n = len(o.data.loop_triangles); tris += n
    rep.append(f"  {o.name}: tris={n} origin={tuple(round(v, 3) for v in o.location)}")
body_len = (NOSE - TAIL)
rep = [f"car={C['name']}", f"triangles={tris}", f"size_m=({size.x:.3f} W, {size.y:.3f} L, {size.z:.3f} H)",
       f"size_studs=({size.x/STUD:.2f} W, {size.y/STUD:.2f} L, {size.z/STUD:.2f} H)",
       f"ground_z_m={mn.z:.4f}"] + rep
print("\n".join(rep))
open(os.path.join(OUT, f"{CAR}-stats.txt"), "w").write("\n".join(rep) + "\n")
json.dump({"name": C["name"], "length_studs": round(size.y / STUD, 2), "tris": tris,
           "colors": {k: {"rgb": v[0], "kind": v[1]} for k, v in COLORS.items() if k in [o.name for o in objs]}},
          open(os.path.join(OUT, f"{CAR}-colors.json"), "w"), indent=1)

for o in bpy.context.view_layer.objects:
    o.select_set(o in objs)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{CAR}.blend"))
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, f"{CAR}.fbx"), use_selection=True,
                         object_types={"MESH"}, axis_forward="-Z", axis_up="Y",
                         apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                         mesh_smooth_type="FACE", bake_space_transform=False,
                         add_leaf_bones=False, path_mode="COPY", embed_textures=True)
if not RENDER:
    sys.exit(0)

# ---------------------------------------------------------------- preview
gbm = bmesh.new(); bmesh.ops.create_grid(gbm, x_segments=1, y_segments=1, size=30)
gme = bpy.data.meshes.new("Ground"); gbm.to_mesh(gme)
ground = bpy.data.objects.new("Ground", gme); scene.collection.objects.link(ground)
ground.location.z = mn.z
gme.materials.append(mat("Ground", (200, 200, 205), "plastic"))
world = bpy.data.worlds.new("W"); scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.75, 0.8, 0.9, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.8
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
sun.data.energy = 3.5; sun.rotation_euler = (math.radians(50), 0, math.radians(35))
scene.collection.objects.link(sun)
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); cam.data.lens = 50
scene.collection.objects.link(cam); scene.camera = cam
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"; scene.cycles.samples = 24; scene.cycles.use_denoising = True
scene.render.resolution_x, scene.render.resolution_y = 960, 640
scene.view_settings.view_transform = "Standard"

def shoot(name, pos, target=(0, 0, 0)):
    cam.location = pos
    d = Vector(target) - Vector(pos)
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = os.path.join(OUT, name)
    bpy.ops.render.render(write_still=True)

k = max(size.x, size.y) / 3.8
shoot("preview-front-3q.png", (5.2 * k, 6.4 * k, 2.6 * k), (0, 0, -0.1))
if "--more" in args:
    shoot("preview-rear-3q.png", (-5.2 * k, -6.4 * k, 2.8 * k), (0, 0, -0.1))
