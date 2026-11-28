"""Build the ISRO 2->4 launch pads scene in Blender (bpy) and render stills or the full animation.
Usage: python3 build.py stills|anim  (reads plan.json, voice/durs.json, voice/words.json, India-view Natural Earth geojson)"""
import bpy, json, math, sys, os, random
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__))
MODE = sys.argv[1] if len(sys.argv) > 1 else 'stills'
FPS = 24; W, H = 1080, 1920
plan = json.load(open(f'{HERE}/plan.json')); durs = json.load(open(f'{HERE}/voice/durs.json'))
words = json.load(open(f'{HERE}/voice/words.json'))
INTRO, GAP, TAIL = 3.0, 2.2, 3.5

# ---- timeline: when each line starts (seconds) ----
starts = []; t = INTRO
for d in durs: starts.append(t); t += d + GAP
END = t - GAP + TAIL
json.dump({'starts': starts, 'end': END, 'fps': FPS}, open(f'{HERE}/timeline.json', 'w'))

def word_time(i, key):
    for w in words[i] or []:
        if key in w['w']: return starts[i] + w['t']
    return starts[i] + durs[i] * 0.5
F = lambda s: int(round(s * FPS)) + 1

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'BLENDER_EEVEE'
sc.render.resolution_x, sc.render.resolution_y = W, H
sc.render.fps = FPS; sc.frame_start = 1; sc.frame_end = F(END)
sc.eevee.taa_render_samples = 8
sc.render.resolution_percentage = int(os.environ.get("PCT", "100"))
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Punchy'

def mat(name, col, emit=0.0, rough=0.5, metal=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if emit:
        b.inputs['Emission Color'].default_value = (*col, 1); b.inputs['Emission Strength'].default_value = emit
    return m
def obj_mat(o, m): o.data.materials.append(m); return o
def add(fn, loc, **kw):
    fn(location=loc, **kw); return bpy.context.active_object

# ---- world: background keyed per shot ----
world = bpy.data.worlds.new('W'); sc.world = world; world.use_nodes = True
bg = world.node_tree.nodes['Background']
def key_world(frame, col, strength):
    bg.inputs['Color'].default_value = (*col, 1); bg.inputs['Strength'].default_value = strength
    bg.inputs['Color'].keyframe_insert('default_value', frame=frame)
    bg.inputs['Strength'].keyframe_insert('default_value', frame=frame)

WHITE = mat('white', (0.85, 0.86, 0.9), rough=0.35); ORANGE = mat('orange', (0.95, 0.42, 0.08), rough=0.4)
GREY = mat('grey', (0.25, 0.26, 0.3), metal=0.6, rough=0.4); FLAME = mat('flame', (1.0, 0.45, 0.08), emit=40)
LAMP = mat('lamp', (1.0, 0.85, 0.5), emit=25)

# ================= SET A: 4 rockets on pads at night (origin 0,0,0) =================
def rocket(x, y, scale=1.0):
    root = bpy.data.objects.new('rocket', None); bpy.context.collection.objects.link(root); root.location = (x, y, 0)
    parts = []
    body = add(bpy.ops.mesh.primitive_cylinder_add, (0, 0, 2.6 * scale), radius=0.32 * scale, depth=5 * scale, vertices=32); obj_mat(body, WHITE); parts.append(body)
    nose = add(bpy.ops.mesh.primitive_cone_add, (0, 0, 5.6 * scale), radius1=0.32 * scale, depth=1.0 * scale, vertices=32); obj_mat(nose, ORANGE); parts.append(nose)
    for a in range(2):
        bst = add(bpy.ops.mesh.primitive_cylinder_add, ((-1) ** a * 0.5 * scale, 0, 1.6 * scale), radius=0.16 * scale, depth=3 * scale, vertices=24); obj_mat(bst, GREY); parts.append(bst)
        bn = add(bpy.ops.mesh.primitive_cone_add, ((-1) ** a * 0.5 * scale, 0, 3.4 * scale), radius1=0.16 * scale, depth=0.6 * scale, vertices=24); obj_mat(bn, ORANGE); parts.append(bn)
    fl = add(bpy.ops.mesh.primitive_cone_add, (0, 0, -0.8 * scale), radius1=0.45 * scale, radius2=0.05, depth=2.0 * scale, vertices=24)
    fl.rotation_euler = (math.pi, 0, 0); obj_mat(fl, FLAME); parts.append(fl)
    for p in parts: p.parent = root
    fl.scale = (0.01, 0.01, 0.01)
    return root, fl

FLOODS = []
def pad(x, y):
    pl = add(bpy.ops.mesh.primitive_cylinder_add, (x, y, -0.15), radius=1.6, depth=0.3, vertices=48); obj_mat(pl, GREY)
    tw = add(bpy.ops.mesh.primitive_cube_add, (x + 1.1, y, 3.2), size=1); tw.scale = (0.35, 0.35, 6.6); obj_mat(tw, GREY)
    lt = add(bpy.ops.mesh.primitive_uv_sphere_add, (x + 1.1, y, 6.6), radius=0.12); obj_mat(lt, LAMP)
    sl = bpy.data.lights.new('flood', 'SPOT'); sl.energy = 2500; sl.spot_size = 1.2; sl.color = (1, 0.9, 0.75)
    so_ = bpy.data.objects.new('flood', sl); bpy.context.collection.objects.link(so_); so_.location = (x + 3, y - 6, 9)
    so_.rotation_euler = (Vector((x, y, 2.5)) - so_.location).to_track_quat('-Z', 'Y').to_euler()
    FLOODS.append(sl)

ground = add(bpy.ops.mesh.primitive_plane_add, (0, 0, -0.3), size=300); obj_mat(ground, mat('night_ground', (0.03, 0.04, 0.06), rough=0.9))
rockets = []
for i, x in enumerate([-9, -3, 3, 9]):
    pad(x, 0)
    r, fl = rocket(x, 0)
    rockets.append((r, fl))
# launch one by one: rocket i ignites and climbs
launch_t = [1.0, starts[0] + 0.8, word_time(0, 'चार') + 0.3, starts[0] + durs[0] + 0.8]
for (r, fl), t0 in zip(rockets, launch_t):
    fl.scale = (0.01, 0.01, 0.01); fl.keyframe_insert('scale', frame=F(t0) - 1)
    fl.scale = (1, 1, 1.4); fl.keyframe_insert('scale', frame=F(t0) + 4)
    r.location.z = 0; r.keyframe_insert('location', index=2, frame=F(t0) + 6)
    r.location.z = 45; r.keyframe_insert('location', index=2, frame=F(t0) + 6 + 4 * FPS)
    fc = r.animation_data.action.fcurves[0] if hasattr(r.animation_data.action, 'fcurves') else None
for t0, (r, _) in zip(launch_t, rockets):
    pl = bpy.data.lights.new('ign', 'POINT'); pl.energy = 0; pl.color = (1, 0.55, 0.2)
    lo = bpy.data.objects.new('ign', pl); bpy.context.collection.objects.link(lo); lo.parent = r; lo.location = (0, 0, -1)
    pl.keyframe_insert('energy', frame=F(t0) - 1); pl.energy = 4000; pl.keyframe_insert('energy', frame=F(t0) + 4)
moon_l = bpy.data.lights.new('moonlight', 'SUN'); moon_l.energy = 0.6; moon_l.color = (0.6, 0.7, 1)
ml = bpy.data.objects.new('moonlight', moon_l); bpy.context.collection.objects.link(ml); ml.rotation_euler = (0.9, 0.2, 0.6)
# stars
STAR = mat('star', (1, 1, 1), emit=12)
random.seed(4)
for i in range(160):
    s = add(bpy.ops.mesh.primitive_ico_sphere_add, (random.uniform(-90, 90), 80, random.uniform(5, 90)), radius=random.uniform(0.08, 0.22), subdivisions=1); obj_mat(s, STAR)

# ================= SET B: India map (origin 1000,0,0) =================
import numpy as np
BX = 1000
g = json.load(open('/tmp/claude-0/ne/ind.geojson'))
ind = [f for f in g['features'] if f['properties'].get('ADM0_A3') == 'IND'][0]
LON0, LAT0, K = 80.0, 22.0, 1.0  # 1 unit per degree
def proj(lon, lat): return (BX + (lon - LON0) * K * math.cos(math.radians(LAT0)), (lat - LAT0) * K)
polys = ind['geometry']['coordinates']
TERR = mat('terrain', (0.12, 0.42, 0.16), rough=0.8)
_nt = TERR.node_tree; _n = _nt.nodes.new('ShaderNodeTexNoise'); _n.inputs['Scale'].default_value = 1.5
_r = _nt.nodes.new('ShaderNodeValToRGB'); _r.color_ramp.elements[0].color = (0.08, 0.30, 0.10, 1); _r.color_ramp.elements[1].color = (0.30, 0.55, 0.18, 1)
_nt.links.new(_n.outputs['Fac'], _r.inputs['Fac']); _nt.links.new(_r.outputs['Color'], _nt.nodes['Principled BSDF'].inputs['Base Color'])
import bmesh
for poly in polys:
    ring = poly[0]
    if len(ring) < 8: continue
    pts = [proj(*p) for p in ring[:-1]]
    bm = bmesh.new(); vs = [bm.verts.new((x, y, 0.6)) for x, y in pts]
    try: f = bm.faces.new(vs)
    except Exception: bm.free(); continue
    bmesh.ops.triangulate(bm, faces=[f], quad_method='BEAUTY', ngon_method='EAR_CLIP')
    me = bpy.data.meshes.new('india'); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new('india', me); bpy.context.collection.objects.link(o); obj_mat(o, TERR)
    sol = o.modifiers.new('sol', 'SOLIDIFY'); sol.thickness = 0.6; sol.offset = -1
sea = add(bpy.ops.mesh.primitive_plane_add, (BX, 0, -0.05), size=200); obj_mat(sea, mat('sea', (0.02, 0.09, 0.22), rough=0.25))
sun_b = bpy.data.lights.new('mapsun', 'SUN'); sun_b.energy = 3.5
sb = bpy.data.objects.new('mapsun', sun_b); bpy.context.collection.objects.link(sb); sb.rotation_euler = (0.6, 0.3, 0.8)
PADPIN = mat('pin', (1.0, 0.55, 0.1), emit=8); NEWPIN = mat('newpin', (0.2, 0.9, 1.0), emit=10)
def pin(lon, lat, m, t_pop, dx=0.0):
    x, y = proj(lon, lat)
    p = add(bpy.ops.mesh.primitive_cone_add, (x + dx, y, 1.6), radius1=0.28, depth=1.1, vertices=24); p.rotation_euler = (math.pi, 0, 0); obj_mat(p, m)
    p.scale = (0.001,) * 3; p.keyframe_insert('scale', frame=F(t_pop) - 1)
    p.scale = (1.3,) * 3; p.keyframe_insert('scale', frame=F(t_pop) + 5); p.scale = (1,) * 3; p.keyframe_insert('scale', frame=F(t_pop) + 9)
    return p
SHAR = (80.23, 13.72); KSP = (78.05, 8.40)
pin(*SHAR, PADPIN, starts[1] - 0.6, -0.45); pin(*SHAR, PADPIN, starts[1] - 0.3, 0.0)
pin(*SHAR, NEWPIN, word_time(1, 'तीसरा'), 0.45)
pin(*KSP, NEWPIN, word_time(1, 'चौथा'))

# ================= SET C: coastline at sunset (origin 2000,0,0) =================
CX = 2000
sand = add(bpy.ops.mesh.primitive_plane_add, (CX, -20, 0), size=60); obj_mat(sand, mat('sand', (0.55, 0.42, 0.25), rough=0.9))
ocean = add(bpy.ops.mesh.primitive_plane_add, (CX, 60, -0.1), size=200); obj_mat(ocean, mat('ocean', (0.05, 0.12, 0.2), rough=0.08, metal=0.2))
sunball = add(bpy.ops.mesh.primitive_uv_sphere_add, (CX + 10, 140, 6), radius=7); obj_mat(sunball, mat('sunball', (1.0, 0.45, 0.12), emit=30))
ss = bpy.data.lights.new('sunset', 'SUN'); ss.energy = 4; ss.color = (1, 0.55, 0.3)
so = bpy.data.objects.new('sunset', ss); bpy.context.collection.objects.link(so); so.rotation_euler = (1.45, 0, 3.0)
for dx in (-5, 5):
    pad(CX + dx, -6)
sr, sfl = rocket(CX - 5, -6, scale=0.7)
bld = add(bpy.ops.mesh.primitive_cube_add, (CX + 12, -14, 1.5), size=1); bld.scale = (6, 4, 3); obj_mat(bld, WHITE)

# ================= SET D: Gaganyaan over Earth (origin 3000,0,0) =================
DX = 3000
earth = add(bpy.ops.mesh.primitive_uv_sphere_add, (DX, 0, -62), radius=60, segments=96, ring_count=64)
em = bpy.data.materials.new('earth'); em.use_nodes = True; nt = em.node_tree
b = nt.nodes['Principled BSDF']; noise = nt.nodes.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = 3.5
ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].position = 0.52; ramp.color_ramp.elements[0].color = (0.02, 0.1, 0.35, 1)
ramp.color_ramp.elements[1].position = 0.56; ramp.color_ramp.elements[1].color = (0.15, 0.4, 0.12, 1)
nt.links.new(noise.outputs['Fac'], ramp.inputs['Fac']); nt.links.new(ramp.outputs['Color'], b.inputs['Base Color'])
earth.data.materials.append(em)
cap = add(bpy.ops.mesh.primitive_cone_add, (DX, 0, 4), radius1=0.45, radius2=1.2, depth=1.6, vertices=48); obj_mat(cap, mat('capsule', (0.35, 0.36, 0.38), metal=0.7, rough=0.35))
cap.rotation_euler = (0.3, 0.2, 0); cap.keyframe_insert('rotation_euler', frame=F(starts[3])); cap.rotation_euler = (0.3, 0.2, 0.9); cap.keyframe_insert('rotation_euler', frame=F(starts[4]))
svc = add(bpy.ops.mesh.primitive_cylinder_add, (DX, 0, 2.6), radius=1.2, depth=1.4, vertices=48); obj_mat(svc, mat('svc', (0.55, 0.56, 0.6), metal=0.4, rough=0.4)); svc.parent = cap; svc.location = (0, 0, 1.5)
ds = bpy.data.lights.new('spacesun', 'SUN'); ds.energy = 3
dso = bpy.data.objects.new('spacesun', ds); bpy.context.collection.objects.link(dso); dso.rotation_euler = (0.8, -0.6, 0.4)
for i in range(120):
    s = add(bpy.ops.mesh.primitive_ico_sphere_add, (DX + random.uniform(-80, 80), 90, random.uniform(-10, 80)), radius=random.uniform(0.08, 0.2), subdivisions=1); obj_mat(s, STAR)

# ================= SET E: Moon + rover (origin 4000,0,0) =================
EX = 4000
moon = add(bpy.ops.mesh.primitive_uv_sphere_add, (EX, 0, -40), radius=40, segments=96, ring_count=64)
mm = bpy.data.materials.new('moon'); mm.use_nodes = True; nt = mm.node_tree; b = nt.nodes['Principled BSDF']
vor = nt.nodes.new('ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value = 18
bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.6
nt.links.new(vor.outputs['Distance'], bump.inputs['Height']); nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
b.inputs['Base Color'].default_value = (0.42, 0.42, 0.44, 1); b.inputs['Roughness'].default_value = 0.95
moon.data.materials.append(mm)
rover = bpy.data.objects.new('rover', None); bpy.context.collection.objects.link(rover); rover.location = (EX, 0, 0.0)
rb = add(bpy.ops.mesh.primitive_cube_add, (0, 0, 0.75), size=1); rb.scale = (1.6, 1.1, 0.4); obj_mat(rb, mat('gold', (0.9, 0.65, 0.15), metal=0.8, rough=0.3)); rb.parent = rover
pan = add(bpy.ops.mesh.primitive_cube_add, (0, 0, 1.05), size=1); pan.scale = (1.8, 1.2, 0.05); obj_mat(pan, mat('panel', (0.05, 0.1, 0.35), metal=0.6, rough=0.2)); pan.parent = rover
for wx in (-0.6, 0, 0.6):
    for wy in (-0.65, 0.65):
        wh = add(bpy.ops.mesh.primitive_cylinder_add, (wx, wy, 0.3), radius=0.28, depth=0.18, vertices=24); wh.rotation_euler = (math.pi / 2, 0, 0); obj_mat(wh, GREY); wh.parent = rover
rover.location.x = EX - 1; rover.keyframe_insert('location', frame=F(starts[4]))
rover.location.x = EX + 1.5; rover.keyframe_insert('location', frame=F(starts[5]) + 30)
ms = bpy.data.lights.new('moonsun', 'SUN'); ms.energy = 4.5
mso = bpy.data.objects.new('moonsun', ms); bpy.context.collection.objects.link(mso); mso.rotation_euler = (1.1, 0.3, -0.7)
erise = add(bpy.ops.mesh.primitive_uv_sphere_add, (EX - 25, 120, 22), radius=6, segments=48, ring_count=32); erise.data.materials.append(em)

# keep each set's sun only on its own set: lights are global, so key their energy per shot
lights = {'A': [moon_l] + FLOODS, 'B': [sun_b], 'C': [ss], 'D': [ds], 'E': [ms]}
base = {l.name: l.energy for ls in lights.values() for l in ls}

# ================= cameras, cuts and titles =================
FOV = math.radians(50)
def cam(name, loc, target):
    c = bpy.data.cameras.new(name); c.sensor_fit = 'VERTICAL'; c.angle = FOV; c.clip_end = 2000
    o = bpy.data.objects.new(name, c); bpy.context.collection.objects.link(o); o.location = loc
    d = Vector(target) - Vector(loc); o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return o
TITLE = mat('title', (1, 1, 1), emit=6); ACCENT = mat('accent', (1.0, 0.6, 0.1), emit=8)
def title(camo, text, py, size_px, m=TITLE):
    """3D text parented to camera; py = pixel row of text centre; kept inside x 130-950, y 300-1240."""
    d = 3.0; h = 2 * d * math.tan(FOV / 2); w = h * W / H
    bpy.ops.object.text_add(); t = bpy.context.active_object; t.data.body = text
    t.data.align_x = 'CENTER'; t.data.align_y = 'CENTER'; t.data.extrude = 0.02; t.data.bevel_depth = 0.004
    fnt = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    if os.path.exists(fnt): t.data.font = bpy.data.fonts.load(fnt)
    obj_mat(t, m); t.parent = camo
    t.data.size = size_px / H * h
    bpy.context.view_layer.update()
    max_w = (950 - 130) / W * w
    if t.dimensions.x > max_w: t.data.size *= max_w / t.dimensions.x
    cx_px = (130 + 950) / 2
    t.location = ((cx_px / W - 0.5) * w, (0.5 - py / H) * h, -d)
    return t
def show(o, f0, f1):
    for ch in [o] + list(o.children):
        ch.hide_render = True; ch.keyframe_insert('hide_render', frame=1)
        ch.hide_render = False; ch.keyframe_insert('hide_render', frame=f0)
        ch.hide_render = True; ch.keyframe_insert('hide_render', frame=f1)

shots = [  # (cut time, camera, world colour, strength, light set)
    (0.0, cam('A1', (0, -40, 7), (0, 0, 6)), (0.005, 0.01, 0.03), 1, 'A'),
    (word_time(0, 'चार'), cam('A2', (12, -24, 4), (2, 0, 8)), (0.005, 0.01, 0.03), 1, 'A'),
    (starts[1] - 0.8, cam('B1', (BX + 0, -26, 40), (BX, 0, 0)), (0.01, 0.02, 0.05), 1, 'B'),
    (word_time(1, 'चौथा'), cam('B2', (BX - 1.0, -26, 16), (BX - 0.5, -10, 0)), (0.01, 0.02, 0.05), 1, 'B'),
    (starts[2] - 0.6, cam('C1', (CX - 24, -40, 5), (CX, -6, 4)), (0.9, 0.35, 0.12), 0.7, 'C'),
    (word_time(2, 'SSLV'), cam('C2', (CX - 10, -16, 2), (CX - 5, -6, 4)), (0.9, 0.35, 0.12), 0.7, 'C'),
    (starts[3] - 0.6, cam('D1', (DX + 14, -22, 13), (DX, 0, 7)), (0.0, 0.0, 0.0), 1, 'D'),
    (word_time(3, 'गगनयान'), cam('D2', (DX + 6, -11, 7), (DX, 0, 6.5)), (0.0, 0.0, 0.0), 1, 'D'),
    (starts[4] - 0.6, cam('E1', (EX + 8, -10, 4), (EX, 0, 1)), (0.0, 0.0, 0.0), 1, 'E'),
    (word_time(4, 'चाँद'), cam('E2', (EX + 2.5, -4, 1.8), (EX, 0, 0.8)), (0.0, 0.0, 0.0), 1, 'E'),
    (starts[5] - 0.6, cam('F1', (0, -46, 18), (0, 20, 30)), (0.005, 0.01, 0.03), 1, 'A'),
]
for i, (tc, co, col, st, ls) in enumerate(shots):
    f0 = F(tc); f1 = F(shots[i + 1][0]) if i + 1 < len(shots) else F(END) + 1
    m = sc.timeline_markers.new(co.name, frame=f0); m.camera = co
    key_world(f0, col, st)
    for k, L in lights.items():
        for l in L:
            l.energy = base[l.name] if k == ls else 0; l.keyframe_insert('energy', frame=f0)
    # slow push-in on every camera
    co.keyframe_insert('location', frame=f0); v = co.location.copy(); fwd = co.matrix_world.to_quaternion() @ Vector((0, 0, -1))
    co.location = v + fwd * (0.06 * (v - Vector(shots[i][1].location)).length + 1.2); co.keyframe_insert('location', frame=f1); co.location = v
for fc_owner in [bg] + [l for L in lights.values() for l in L]:
    pass
for a in bpy.data.actions:
    for fc in getattr(a, 'fcurves', []):
        if fc.data_path in ('energy',) or 'default_value' in fc.data_path or fc.data_path == 'hide_render':
            for kp in fc.keyframe_points: kp.interpolation = 'CONSTANT'

titles = [  # (text, camera names, accent line)
    ('2 → 4 LAUNCH PADS', ['A1', 'A2'], 'BY 2029'),
    ('NEW PADS', ['B1', 'B2'], 'SRIHARIKOTA + KULASEKARAPATTINAM'),
    ('KULASEKARAPATTINAM', ['C1', 'C2'], 'NEW SPACEPORT · SSLV'),
    ('THIRD PAD', ['D1', 'D2'], 'HEAVY ROCKETS · GAGANYAAN'),
    ('NEXT STOP: MOON', ['E1', 'E2'], 'MORE LAUNCHES'),
    ('FOLLOW 3D GYAAN', ['F1'], 'LIKE · SHARE · SUBSCRIBE'),
]
for txt, cams, sub in titles:
    for cn in cams:
        co = bpy.data.objects[cn]
        title(co, txt, 420, 96); title(co, sub, 540, 48, ACCENT)

# ---- bloom via compositor glare ----
try:
    sc.use_nodes = True
    tree = sc.node_tree
    rl = tree.nodes.get('Render Layers') or tree.nodes.new('CompositorNodeRLayers')
    comp = tree.nodes.get('Composite') or tree.nodes.new('CompositorNodeComposite')
    gl = tree.nodes.new('CompositorNodeGlare'); gl.glare_type = 'BLOOM'
    tree.links.new(rl.outputs['Image'], gl.inputs['Image']); tree.links.new(gl.outputs['Image'], comp.inputs['Image'])
except Exception as e:
    try:
        ng = bpy.data.node_groups.new('comp', 'CompositorNodeTree'); sc.compositing_node_group = ng
        rl = ng.nodes.new('CompositorNodeRLayers'); gl = ng.nodes.new('CompositorNodeGlare')
        try: gl.glare_type = 'BLOOM'
        except Exception: gl.inputs['Type'].default_value = 'Bloom'
        out = ng.nodes.new('NodeGroupOutput'); ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        ng.links.new(rl.outputs['Image'], gl.inputs['Image']); ng.links.new(gl.outputs['Image'], out.inputs[0])
        print('bloom: compositor group')
    except Exception as e2:
        print('bloom setup failed:', e, e2)

sc.render.image_settings.file_format = 'PNG'
os.makedirs(f'{HERE}/frames', exist_ok=True); os.makedirs(f'{HERE}/stills', exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=f'{HERE}/isro_pads.blend')
if MODE == 'stills':
    for name, tsec in [('1_rockets', word_time(0, 'चार') + 0.9), ('2_india_map', word_time(1, 'चौथा') + 0.8), ('3_gaganyaan', word_time(3, 'गगनयान') + 0.6)]:
        sc.frame_set(F(tsec)); sc.render.filepath = f'{HERE}/stills/{name}.png'
        bpy.ops.render.render(write_still=True)
elif MODE == 'anim':
    s0 = int(sys.argv[2]) if len(sys.argv) > 2 else sc.frame_start; s1 = int(sys.argv[3]) if len(sys.argv) > 3 else sc.frame_end
    sc.frame_start, sc.frame_end = s0, s1
    sc.render.filepath = f'{HERE}/frames/f_'
    bpy.ops.render.render(animation=True)
print('frames', sc.frame_end, 'end', END)
