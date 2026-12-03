#!/usr/bin/env python3
"""Animated 3D render of the DeadOrPocket Compute Cartridge PCB.

Reads the real board data (Edge.Cuts outline, footprints, edge-connector pads,
mounting holes from deadorpocket_cart.kicad_pcb + passive placements from
cpl_jlcpcb.csv) and renders it with a small numpy z-buffer rasterizer
(perspective-correct texturing, Lambert + Blinn-Phong shading, 2x SSAA).
No KiCad / Blender needed: only numpy + Pillow + ffmpeg (for the GIF palette).

It also prints a courtyard-overlap check of every placed part.

Usage:  python3 hardware/render/render_pcb_gif.py [out.gif] [--frames N] [--size WxH]
"""
import argparse, csv, math, os, re, shutil, subprocess, sys, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
HW = os.path.dirname(HERE)
PCB = os.path.join(HW, "deadorpocket_cart", "deadorpocket_cart.kicad_pcb")
CPL = os.path.join(HW, "cpl_jlcpcb.csv")
THK = 1.0                     # board thickness (mm)
CX, CY = 128.75, 138.0        # board centre in KiCad coords

# ----------------------------------------------------------------- parsing --
def parse_pcb(path):
    txt = open(path).read()
    edges = [tuple(map(float, m)) for m in re.findall(
        r'\(gr_line \(start ([\d.]+) ([\d.]+)\) \(end ([\d.]+) ([\d.]+)\)[^\n]*Edge\.Cuts', txt)]
    fps = []
    for blk in re.split(r'\n  \(footprint ', txt)[1:]:
        name = blk.split('"')[1]
        layer = re.search(r'\(layer "([FB])\.Cu"\)', blk).group(1)
        at = re.search(r'\(at ([\d.\-]+) ([\d.\-]+)(?: ([\d.\-]+))?\)', blk)
        x, y, rot = float(at.group(1)), float(at.group(2)), float(at.group(3) or 0)
        ref = re.search(r'"Reference" "([^"]+)"', blk)
        val = re.search(r'"Value" "([^"]+)"', blk)
        rect = re.search(r'\(fp_rect \(start ([\d.\-]+) ([\d.\-]+)\) \(end ([\d.\-]+) ([\d.\-]+)\)', blk)
        pads = [(float(a), float(b), float(c), float(d)) for a, b, c, d in re.findall(
            r'\(pad "[^"]*" (?:smd|np_thru_hole) \w+ \(at ([\d.\-]+) ([\d.\-]+)\) \(size ([\d.]+) ([\d.]+)\)', blk)]
        fps.append(dict(name=name, side=layer, x=x, y=y, rot=rot,
                        ref=ref.group(1) if ref else "", val=val.group(1) if val else "",
                        rect=tuple(map(float, rect.groups())) if rect else None, pads=pads))
    return edges, fps

def parse_cpl(path):
    out = {}
    for r in csv.DictReader(open(path)):
        out[r["Designator"]] = dict(x=100.0 + float(r["Mid X"].rstrip("mm")),
                                    y=176.0 - float(r["Mid Y"].rstrip("mm")),
                                    side="F" if r["Layer"] == "top" else "B",
                                    rot=float(r["Rotation"]))
    return out

# body sizes (w, h along footprint X/Y before rotation, height mm, colour, material)
BLACK, MOLD, METAL, GOLD = (0.10, 0.10, 0.11), (0.16, 0.16, 0.17), (0.78, 0.79, 0.80), (0.93, 0.74, 0.32)
CER, RES = (0.62, 0.50, 0.33), (0.08, 0.08, 0.09)
# body size per footprint (w, h along footprint X/Y before rotation, height mm, colour, material)
FOOT = [
    ("BGA-484", (23.0, 23.0, 1.75, MOLD, "plastic")),
    ("TSOP-II-54", (22.22, 10.16, 1.15, BLACK, "plastic")),
    ("SOIC-8", (5.23, 5.23, 1.8, BLACK, "plastic")),
    ("SOT-23-5", (2.9, 1.6, 1.1, BLACK, "plastic")), ("SOT-23-6", (2.9, 1.6, 1.1, BLACK, "plastic")),
    ("SOT-23", (2.9, 1.3, 1.0, BLACK, "plastic")),
    ("SOT-5X3", (2.1, 1.6, 0.6, BLACK, "plastic")),
    ("S-PWSON-N6", (1.5, 1.5, 0.6, BLACK, "plastic")), ("VSON-10", (2.0, 3.0, 0.9, BLACK, "plastic")),
    ("RGT0016", (3.0, 3.0, 0.9, BLACK, "plastic")),
    ("Oscillator_SMD_3225", (3.2, 2.5, 1.0, METAL, "metal")),
    ("microSD", (14.5, 15.0, 1.8, METAL, "metal")),
    ("USB_C_Receptacle", (8.94, 7.35, 3.2, METAL, "metal")),
    ("SM03B-SRSS", (7.0, 4.25, 2.9, (0.93, 0.92, 0.88), "plastic")),
    ("SW_SPST_Panasonic", (3.5, 2.9, 1.6, (0.85, 0.85, 0.82), "plastic")),
    ("L_2520", (2.5, 2.0, 1.2, (0.22, 0.22, 0.24), "plastic")),
    ("L_0603", (1.6, 0.8, 0.8, BLACK, "plastic")),
    ("R_Array_Concave_4x0402", (2.0, 1.0, 0.45, RES, "plastic")),
    ("R_0402", (1.0, 0.5, 0.35, RES, "plastic")),
    ("C_0402", (1.0, 0.5, 0.5, CER, "plastic")), ("C_0603", (1.6, 0.8, 0.8, CER, "plastic")),
    ("C_0805", (2.0, 1.25, 1.2, CER, "plastic")),
    ("LED_0603", (1.6, 0.8, 0.6, (0.95, 0.95, 0.9), "plastic")),
]
BOM = os.path.join(HW, "bom_jlcpcb.csv")

def load_bodies():
    body = {}
    for r in csv.DictReader(open(BOM)):
        if r["LCSC Part #"] == "DNP":
            continue
        for key, val in FOOT:
            if key in r["Footprint"]:
                for ref in r["Designator"].split(","):
                    body[ref.strip()] = val
                break
    return body

BODY = load_bodies()
LABELS = {"U1": ["5CEBA5F23C8N", "CYCLONE V"], "U2": ["IS42S16320F-6TL", "64MB SDRAM"],
          "U3": ["IS42S16320F-6TL", "64MB SDRAM"], "U4": ["W25Q64JV"], "J1": ["microSD"],
          "U12": ["BQ24075"], "U10": ["63802"]}

# ----------------------------------------------------------- mesh building --
class Mesh:
    def __init__(self):
        self.v, self.c, self.mat, self.uv, self.tex = [], [], [], [], []
    def tri(self, a, b, c, col, mat="plastic", uv=None, tex=-1):
        self.v.append((a, b, c)); self.c.append(col); self.mat.append(mat)
        self.uv.append(uv if uv is not None else ((0, 0), (0, 0), (0, 0))); self.tex.append(tex)
    def quad(self, a, b, c, d, col, mat="plastic", uv=None, tex=-1):
        if uv is None:
            self.tri(a, b, c, col, mat); self.tri(a, c, d, col, mat)
        else:
            self.tri(a, b, c, col, mat, (uv[0], uv[1], uv[2]), tex)
            self.tri(a, c, d, col, mat, (uv[0], uv[2], uv[3]), tex)
    def box(self, cx, cy, z0, w, h, hz, rot, col, mat="plastic", top_tex=-1):
        r = math.radians(rot); cr, sr = math.cos(r), math.sin(r)
        def P(dx, dy, z):
            return (cx + dx * cr - dy * sr, cy + dx * sr + dy * cr, z)
        x0, x1, y0, y1, z1 = -w / 2, w / 2, -h / 2, h / 2, z0 + hz
        lo = [P(x0, y0, z0), P(x1, y0, z0), P(x1, y1, z0), P(x0, y1, z0)]
        hi = [P(x0, y0, z1), P(x1, y0, z1), P(x1, y1, z1), P(x0, y1, z1)]
        up = z1 > z0 or hz > 0
        top, bot = (hi, lo) if hz > 0 else (lo, hi)
        if top_tex >= 0:
            self.quad(*(hi if hz > 0 else hi[::-1]), (1, 1, 1), mat,
                      uv=((0, 1), (1, 1), (1, 0), (0, 0)) if hz > 0 else ((1, 0), (0, 0), (0, 1), (1, 1)), tex=top_tex)
        else:
            self.quad(*(hi if hz > 0 else hi[::-1]), col, mat)
        for i in range(4):
            j = (i + 1) % 4
            q = (lo[i], lo[j], hi[j], hi[i]) if hz > 0 else (hi[i], hi[j], lo[j], lo[i])
            self.quad(*q, tuple(k * 0.92 for k in col), mat)

def to3(x, y):          # KiCad (mm, y down) -> world (mm, y up), centred
    return x - CX, -(y - CY)

# --------------------------------------------------------------- textures --
_FONT_PATH = None
def font(sz, bold=True):
    """Bold sans TrueType font; falls back to fontconfig so text is never the tiny bitmap default."""
    global _FONT_PATH
    if _FONT_PATH is None:
        cands = ["/usr/share/fonts/TTF/DejaVuSans-Bold.ttf", "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/liberation/LiberationSans-Bold.ttf",
                 "/usr/share/fonts/TTF/Hack-Bold.ttf"]
        _FONT_PATH = next((c for c in cands if os.path.exists(c)), "")
        if not _FONT_PATH and shutil.which("fc-match"):
            _FONT_PATH = subprocess.run(["fc-match", "-f", "%{file}", "sans:bold"], capture_output=True, text=True).stdout.strip()
    return ImageFont.truetype(_FONT_PATH, sz) if _FONT_PATH else ImageFont.load_default()

def board_texture(fps, cpl, side, px_per_mm=14):
    """Solder mask + silkscreen + exposed copper for one board face."""
    W, H = int(57.5 * px_per_mm), int(76.0 * px_per_mm)
    mask = (24, 92, 54)
    img = Image.new("RGB", (W, H), mask)
    d = ImageDraw.Draw(img)
    S = lambda x, y: ((x - 100.0) * px_per_mm, (y - 100.0) * px_per_mm)
    if side == "B":                                    # bottom texture is mirrored in X
        S = lambda x, y: ((157.5 - x) * px_per_mm, (y - 100.0) * px_per_mm)
    silk, cu = (236, 236, 228), (196, 160, 82)
    # faint inner-layer routing hint / ground pour texture
    rng = np.random.default_rng(7 if side == "F" else 11)
    for _ in range(140):
        x, y = rng.uniform(103, 155), rng.uniform(102, 160)
        L = rng.uniform(3, 14)
        if rng.random() < .5: d.line([S(x, y), S(x + L, y)], fill=(30, 104, 62), width=4)
        else: d.line([S(x, y), S(x, y + L)], fill=(30, 104, 62), width=4)
    for f in fps:
        if f["side"] != side or f["rect"] is None: continue
        x0, y0, x1, y1 = f["rect"]
        r = math.radians(f["rot"]); cr, sr = math.cos(r), math.sin(r)
        pts = [(f["x"] + a * cr - b * sr, f["y"] + a * sr + b * cr) for a, b in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        d.polygon([S(*p) for p in pts], outline=silk, width=3)
        ref_off = 1.2 + max(abs(y0), abs(y1)) if f["ref"] != "U1" else 12.6
        tx, ty = S(f["x"], f["y"] - ref_off)
        d.text((tx, ty), f["ref"], fill=silk, font=font(18), anchor="mm")
    # BGA land pattern ghost
    if side == "F":
        for i in range(22):
            for j in range(22):
                x, y = S(128.75 - 10.5 + i, 128.0 - 10.5 + j)
                d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(38, 112, 70))
    # Tag-Connect pads / bottom-side features
    for f in fps:
        if f["side"] == side and f["ref"] == "J3":
            for k in range(5):
                for row in (-0.635, 0.635):
                    x, y = S(f["x"] - 2.54 + k * 1.27, f["y"] + row)
                    d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=cu)
            for dx in (-3.8, 3.8):
                x, y = S(f["x"] + dx, f["y"]); d.ellipse([x - 7, y - 7, x + 7, y + 7], fill=(10, 30, 20))
    # passive land pads under CPL parts
    for ref, p in cpl.items():
        if p["side"] == side and ref in BODY and not ref.startswith(("U", "J", "Y", "SW")):
            w, h = BODY[ref][0], BODY[ref][1]
            for sgn in (-1, 1):
                x, y = S(p["x"] + sgn * w * 0.45, p["y"])
                d.rectangle([x - w * 3, y - h * 7.5, x + w * 3, y + h * 7.5], fill=cu)
    # edge fingers
    for f in fps:
        if f["ref"] == "J_EDGE" and f["side"] == side:
            for (px, py, sx, sy) in f["pads"]:
                (x0_, y0_), (x1_, y1_) = S(f["x"] + px - sx / 2, f["y"] + py - sy / 2), S(f["x"] + px + sx / 2, f["y"] + py + sy / 2)
                d.rectangle([min(x0_, x1_), y0_, max(x0_, x1_), y1_], fill=(230, 186, 92))
    # mounting holes (annular ring)
    for f in fps:
        if f["name"].startswith("MountingHole"):
            x, y = S(f["x"], f["y"])
            d.ellipse([x - 26, y - 26, x + 26, y + 26], fill=cu)
            d.ellipse([x - 17, y - 17, x + 17, y + 17], fill=(14, 14, 14))
    if side == "F":
        d.text(S(128.75, 159.0), "DeadOrPocket  COMPUTE CARTRIDGE  REV B", fill=silk, font=font(24), anchor="mm")
        d.text(S(128.75, 162.5), "6L 1.0mm ENIG  ·  LiPo POWER PATH", fill=silk, font=font(17), anchor="mm")
        for i, lab in enumerate(["PLL", "SDR", "CPU", "BUS"]):
            d.text(S(116 + i * 4, 104.6 - 2.0), "", fill=silk)
    else:
        d.text(S(128.75, 155.0), "SEGA MODEL 2 / 2A-CRX  HYBRID openFPGA", fill=silk, font=font(20), anchor="mm")
        d.text(S(128.75, 159.0), "JLC06101H-3313  ·  5V SLOT 180mA LIMIT", fill=silk, font=font(16), anchor="mm")
    # cut out the outline (outside the board -> black so it never shows, mesh clips anyway)
    return np.asarray(img, dtype=np.float32) / 255.0

def chip_texture(lines, w_mm, h_mm, base, px_per_mm=28):
    W, H = max(8, int(w_mm * px_per_mm)), max(8, int(h_mm * px_per_mm))
    img = Image.new("RGB", (W, H), tuple(int(c * 255) for c in base))
    d = ImageDraw.Draw(img)
    fs = int(min(H / (len(lines) + 1.2), W / (max(len(l) for l in lines) * 0.62)))
    for i, l in enumerate(lines):
        d.text((W / 2, H / 2 + (i - (len(lines) - 1) / 2) * fs * 1.15), l, fill=(175, 175, 172), font=font(fs), anchor="mm")
    d.ellipse([W * 0.05, H * 0.07, W * 0.05 + fs * 0.5, H * 0.07 + fs * 0.5], fill=(70, 70, 70))
    return np.asarray(img, dtype=np.float32) / 255.0

# ------------------------------------------------------------ build scene --
def build_scene():
    edges, fps = parse_pcb(PCB)
    cpl = parse_cpl(CPL)
    m, tex = Mesh(), []
    tex.append(board_texture(fps, cpl, "F")); tex.append(board_texture(fps, cpl, "B"))
    uvF = lambda x, y: ((x - 100.0) / 57.5, (y - 100.0) / 76.0)
    uvB = lambda x, y: ((157.5 - x) / 57.5, (y - 100.0) / 76.0)
    # board faces: main body + edge-connector tongue (from Edge.Cuts)
    xs = sorted({e[0] for e in edges} | {e[2] for e in edges})
    ys = sorted({e[1] for e in edges} | {e[3] for e in edges})
    rects = [(xs[0], ys[0], xs[-1], ys[1]), (xs[1], ys[1], xs[-2], ys[-1])]   # main, tongue
    edge_col = (0.80, 0.72, 0.50)
    for (x0, y0, x1, y1) in rects:
        corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        top = [(*to3(x, y), THK) for x, y in corners]
        m.quad(top[0], top[3], top[2], top[1], (1, 1, 1), "mask", uv=[uvF(*corners[i]) for i in (0, 3, 2, 1)], tex=0)
        bot = [(*to3(x, y), 0.0) for x, y in corners]
        m.quad(*bot, (1, 1, 1), "mask", uv=[uvB(*c) for c in corners], tex=1)
    # outline side walls (FR4 edge), with 30-degree bevel on the finger edge
    for (x0, y0, x1, y1) in edges:
        a, b = to3(x0, y0), to3(x1, y1)
        bevel = abs(y0 - 176.0) < 1e-6 and abs(y1 - 176.0) < 1e-6
        if bevel:
            ins = 0.35
            m.quad((a[0], a[1] + ins, THK), (b[0], b[1] + ins, THK), (b[0], b[1], THK / 2), (a[0], a[1], THK / 2), (0.85, 0.70, 0.40), "gold")
            m.quad((a[0], a[1], THK / 2), (b[0], b[1], THK / 2), (b[0], b[1] + ins, 0), (a[0], a[1] + ins, 0), edge_col)
        else:
            q = [(a[0], a[1], 0), (b[0], b[1], 0), (b[0], b[1], THK), (a[0], a[1], THK)]
            m.quad(*q, edge_col)
            m.quad(*q[::-1], edge_col)
    # components
    placed = {ref: p for ref, p in cpl.items() if ref in BODY}
    for ref, p in placed.items():
        w, h, hz, col, mat = BODY[ref]
        x, y = to3(p["x"], p["y"])
        z0, sgn = (THK, 1) if p["side"] == "F" else (0.0, -1)
        tt = -1
        if ref in LABELS:
            tex.append(chip_texture(LABELS[ref], w, h, col)); tt = len(tex) - 1
        if ref == "U1":     # substrate + lid
            m.box(x, y, z0 + sgn * 0.35, w, h, sgn * 0.55, -p["rot"], (0.20, 0.32, 0.22), "plastic")
            m.box(x, y, z0 + sgn * 0.9, w - 2.5, h - 2.5, sgn * 0.85, -p["rot"], col, mat, top_tex=tt)
            for i in range(22):                         # visible outer ball ring
                for j in (0, 21):
                    for (bi, bj) in ((i, j), (j, i)):
                        m.box(x - 10.5 + bi, y - 10.5 + bj, z0, 0.5, 0.5, sgn * 0.35, 0, (0.75, 0.75, 0.75), "metal")
            continue
        m.box(x, y, z0, w, h, sgn * hz, -p["rot"], col, mat, top_tex=tt)
        if ref in ("U2", "U3"):                         # TSOP-II gull-wing leads
            for k in range(27):
                lx = x - 10.4 + k * 0.8
                for s in (-1, 1):
                    m.box(lx, y + s * 5.5, z0, 0.32, 1.1, sgn * 0.25, 0, (0.82, 0.82, 0.84), "metal")
        if ref in ("U4", "U5", "U7", "U11"):
            n = 4 if ref == "U4" else 3
            pitch = 1.27 if ref == "U4" else 0.95
            for k in range(n):
                for s in (-1, 1):
                    off = (k - (n - 1) / 2) * pitch
                    if ref == "U4":   # rotated 90 -> leads along world X
                        m.box(x + s * (w / 2 + 0.4), y + off, z0, 0.9, 0.4, sgn * 0.3, 0, (0.82, 0.82, 0.84), "metal")
                    else:
                        m.box(x + off, y + s * (h / 2 + 0.3), z0, 0.4, 0.7, sgn * 0.3, 0, (0.82, 0.82, 0.84), "metal")
        if ref == "SW1":
            m.box(x, y, z0 + hz, 1.4, 1.2, 0.5, 0, (0.2, 0.2, 0.2), "plastic")
        if ref == "J2":     # USB-C opening facing the right board edge
            m.box(x + w / 2 - 0.2, y, z0 + 0.4, 0.3, 6.2, 2.4, 0, (0.05, 0.05, 0.05), "plastic")
    return m, tex, placed, fps, cpl

# ------------------------------------------------------------- validation --
def courtyard_check(placed, fps=()):
    boxes = []
    for f in fps:                                        # NPTH mounting holes block both sides
        if f["name"].startswith("MountingHole"):
            for side in ("F", "B"):
                boxes.append(("HOLE@%g,%g" % (f["x"], f["y"]), side, f["x"] - 1.25, f["y"] - 1.25, f["x"] + 1.25, f["y"] + 1.25))
    for ref, p in placed.items():
        w, h = BODY[ref][0], BODY[ref][1]
        if ref in ("U2", "U3"): h = 10.16 + 1.6          # include leads
        if int(round(p["rot"])) % 180 == 90: w, h = h, w
        boxes.append((ref, p["side"], p["x"] - w / 2, p["y"] - h / 2, p["x"] + w / 2, p["y"] + h / 2))
    hits = []
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i], boxes[j]
            if a[1] != b[1]: continue
            ox = min(a[4], b[4]) - max(a[2], b[2]); oy = min(a[5], b[5]) - max(a[3], b[3])
            if ox > 0 and oy > 0: hits.append((a[0], b[0], a[1], ox, oy))
    for ref, side, x0, y0, x1, y1 in boxes:              # must stay inside the main board outline
        if ref == "J2": continue                         # USB-C intentionally overhangs the edge
        if x0 < 100.0 or x1 > 157.5 or y0 < 100.0 or y1 > 164.0 and not (102.75 <= x0 and x1 <= 154.75 and y1 <= 176.0):
            hits.append((ref, "OUTLINE", side, 0, 0))
    return hits

# ---------------------------------------------------------- rasterizer ----
def look_at(eye, tgt, up=(0, 0, 1)):
    f = np.array(tgt, float) - eye; f /= np.linalg.norm(f)
    r = np.cross(f, up); r /= np.linalg.norm(r)
    u = np.cross(r, f)
    return np.stack([r, u, -f]), np.array(eye, float)

def rot_x(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])

def rot_z(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])

def render(m, tex, W, H, model_R, eye, fov=30.0, bg=None, target=(0, 0, 0)):
    V = np.asarray(m.v, float)                         # (T,3,3)
    V = V @ model_R.T
    C = np.asarray(m.c, float); UV = np.asarray(m.uv, float); TX = np.asarray(m.tex)
    N = np.cross(V[:, 1] - V[:, 0], V[:, 2] - V[:, 0])
    N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12
    Rv, e = look_at(eye, target)
    P = (V - e) @ Rv.T                                  # camera space, looking -z
    cen = V.mean(1)
    viewdir = e - cen; viewdir /= np.linalg.norm(viewdir, axis=1, keepdims=True)
    front = (N * viewdir).sum(1) > 0
    f = 1 / math.tan(math.radians(fov) / 2)
    zc = -P[..., 2]
    sx = (P[..., 0] * f / zc) * (H / 2) + W / 2
    sy = -(P[..., 1] * f / zc) * (H / 2) + H / 2
    # lighting
    L1 = np.array([0.35, -0.45, 0.82]); L1 /= np.linalg.norm(L1)
    L2 = np.array([-0.6, 0.5, 0.35]); L2 /= np.linalg.norm(L2)
    mats = np.array(m.mat)
    lam = 0.30 + 0.62 * np.clip(N @ L1, 0, 1) + 0.22 * np.clip(N @ L2, 0, 1)
    Hh = L1[None] + viewdir; Hh /= np.linalg.norm(Hh, axis=1, keepdims=True)
    nh = np.clip((N * Hh).sum(1), 0, 1)
    spec = np.where(np.isin(mats, ["metal", "gold"]), 0.9 * nh ** 24,
                    np.where(mats == "mask", 0.35 * nh ** 40, 0.12 * nh ** 16))
    img = bg.copy() if bg is not None else np.zeros((H, W, 3), np.float32)
    zbuf = np.full((H, W), np.inf, np.float32)
    order = np.where(front)[0]
    for t in order:
        x, y, z = sx[t], sy[t], zc[t]
        x0, x1 = max(int(math.floor(x.min())), 0), min(int(math.ceil(x.max())), W - 1)
        y0, y1 = max(int(math.floor(y.min())), 0), min(int(math.ceil(y.max())), H - 1)
        if x0 > x1 or y0 > y1: continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        d = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
        if abs(d) < 1e-9: continue
        w0 = ((y[1] - y[2]) * (gx - x[2]) + (x[2] - x[1]) * (gy - y[2])) / d
        w1 = ((y[2] - y[0]) * (gx - x[2]) + (x[0] - x[2]) * (gy - y[2])) / d
        w2 = 1 - w0 - w1
        inside = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
        if not inside.any(): continue
        iz = w0 / z[0] + w1 / z[1] + w2 / z[2]
        depth = 1 / iz
        sub = zbuf[y0:y1 + 1, x0:x1 + 1]
        ok = inside & (depth < sub)
        if not ok.any(): continue
        sub[ok] = depth[ok]
        if TX[t] >= 0:
            T = tex[TX[t]]
            uv = UV[t]
            u = (w0 * uv[0, 0] / z[0] + w1 * uv[1, 0] / z[1] + w2 * uv[2, 0] / z[2]) / iz
            v = (w0 * uv[0, 1] / z[0] + w1 * uv[1, 1] / z[1] + w2 * uv[2, 1] / z[2]) / iz
            ti = np.clip((v[ok] * (T.shape[0] - 1)).astype(int), 0, T.shape[0] - 1)
            tj = np.clip((u[ok] * (T.shape[1] - 1)).astype(int), 0, T.shape[1] - 1)
            col = T[ti, tj] * C[t]
        else:
            col = np.broadcast_to(C[t], (ok.sum(), 3))
        img[y0:y1 + 1, x0:x1 + 1][ok] = np.clip(col * lam[t] + spec[t], 0, 1)
    return img

def background(W, H):
    yy = np.linspace(0, 1, H)[:, None, None]
    xx = np.linspace(-1, 1, W)[None, :, None]
    top, bot = np.array([0.16, 0.17, 0.20]), np.array([0.05, 0.05, 0.06])
    g = top * (1 - yy) + bot * yy
    vign = 1 - 0.25 * (xx ** 2)
    return (g * vign).astype(np.float32) * np.ones((H, W, 3), np.float32)

def ease(t):
    return 0.5 - 0.5 * math.cos(math.pi * min(max(t, 0), 1))


# --------------------------------------------------------- assembly scene --
# Shell / battery stack, world coords (mm): PCB bottom face z=0, top z=THK. Shell x = +-30.25,
# shell y from -39 (finger end) to +40; the Pocket top lip is at y=0 (rear bulge above it).
SHELL_W, SH_Y0, SH_LIP, SH_Y1 = 60.5, -39.0, 0.0, 40.0
WALL, FRONT_T, REAR_LO_T, REAR_HI_T = 1.6, 3.9, 3.9, 14.6 - 3.9   # cf. deadorpocket_cart_shell.scad
SHELL_COL = (0.26, 0.26, 0.29)

def solid(m, x0, x1, y0, y1, z0, z1, col, mat="plastic", top_tex=-1, bot_tex=-1):
    a, b, c, d = (x0, y0), (x1, y0), (x1, y1), (x0, y1)
    if top_tex >= 0:
        m.quad((*a, z1), (*b, z1), (*c, z1), (*d, z1), (1, 1, 1), mat, uv=((0, 1), (1, 1), (1, 0), (0, 0)), tex=top_tex)
    else:
        m.quad((*a, z1), (*b, z1), (*c, z1), (*d, z1), col, mat)
    if bot_tex >= 0:
        m.quad((*d, z0), (*c, z0), (*b, z0), (*a, z0), (1, 1, 1), mat, uv=((0, 0), (1, 0), (1, 1), (0, 1)), tex=bot_tex)
    else:
        m.quad((*d, z0), (*c, z0), (*b, z0), (*a, z0), col, mat)
    sc = tuple(k * 0.88 for k in col)
    m.quad((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), sc, mat)
    m.quad((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1), sc, mat)
    m.quad((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1), sc, mat)
    m.quad((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1), sc, mat)

def label_texture(lines, w_mm, h_mm, bg, fg, px=16, sizes=None):
    W, H = int(w_mm * px), int(h_mm * px)
    img = Image.new("RGB", (W, H), tuple(int(c * 255) for c in bg))
    d = ImageDraw.Draw(img)
    sizes = sizes or [int(H / (len(lines) + 2))] * len(lines)
    y = H / 2 - sum(sizes) * 0.62
    for l, sz in zip(lines, sizes):
        d.text((W / 2, y + sz * 0.6), l, fill=fg, font=font(sz), anchor="mm"); y += sz * 1.25
    return np.asarray(img, dtype=np.float32) / 255.0

def wall_ring(m, z0, z1, y0, y1, gaps_left=(), gaps_right=(), top_gaps=()):
    hx = SHELL_W / 2
    def split(lo, hi, gaps):
        segs, cur = [], lo
        for g0, g1 in sorted(gaps):
            if g0 > cur: segs.append((cur, g0))
            cur = max(cur, g1)
        if cur < hi: segs.append((cur, hi))
        return segs
    for a, b in split(y0, y1, gaps_left):  solid(m, -hx, -hx + WALL, a, b, z0, z1, SHELL_COL)
    for a, b in split(y0, y1, gaps_right): solid(m, hx - WALL, hx, a, b, z0, z1, SHELL_COL)
    if y1 >= SH_Y1 - 1e-6:
        for a, b in split(-hx + WALL, hx - WALL, top_gaps): solid(m, a, b, SH_Y1 - WALL, SH_Y1, z0, z1, SHELL_COL)

def build_front_shell(tex):
    m = Mesh()
    tex.append(label_texture(["DeadOrPocket", "SEGA MODEL 2 / 2A-CRX", "COMPUTE CARTRIDGE"], SHELL_W - 8, 34,
                             (0.10, 0.10, 0.12), (235, 80, 64), sizes=[110, 48, 40]))
    lab = len(tex) - 1
    z0, z1 = -FRONT_T, 0.0
    solid(m, -SHELL_W / 2, SHELL_W / 2, SH_Y0, SH_Y1, z0, z0 + WALL, SHELL_COL)
    # label inset on the outside (facing -z)
    solid(m, -SHELL_W / 2 + 4, SHELL_W / 2 - 4, 2.0, 36.0, z0 - 0.05, z0, SHELL_COL, bot_tex=lab)
    wall_ring(m, z0 + WALL, z1, SH_Y0 + 12, SH_Y1, gaps_left=[(16.5, 30.5)], gaps_right=[(2.0, 11.6)])
    for sx in (-1, 1):   # solid corner blocks beside the finger opening
        solid(m, sx * 30.25 if sx < 0 else 26.75, -26.75 if sx < 0 else 30.25, SH_Y0, SH_Y0 + 12, z0 + WALL, z1, SHELL_COL)
    return m

def build_rear_shell(tex):
    m = Mesh()
    tex.append(label_texture(["DeadOrPocket", "Rev B  ·  1S LiPo 500 mAh inside"], SHELL_W - 8, 30,
                             (0.10, 0.10, 0.12), (235, 80, 64), sizes=[110, 40]))
    lab = len(tex) - 1
    zb = THK
    lo_top, hi_top = zb + REAR_LO_T, zb + REAR_HI_T
    hx = SHELL_W / 2
    solid(m, -hx, hx, SH_Y0, SH_LIP - 1.0, lo_top - WALL, lo_top, SHELL_COL)
    solid(m, -hx, hx, SH_LIP - 1.0, SH_Y1, hi_top - WALL, hi_top, SHELL_COL, top_tex=-1)
    solid(m, -hx + 4, hx - 4, 4.0, 36.0, hi_top, hi_top + 0.05, SHELL_COL, top_tex=lab)
    solid(m, -hx, hx, SH_LIP - 1.0, SH_LIP + 0.6, lo_top - WALL, hi_top - WALL, SHELL_COL)      # riser above the lip
    wall_ring(m, zb, lo_top - WALL, SH_Y0 + 12, SH_LIP - 1.0)
    vents = [(-14.25 + i * 5.0, -12.25 + i * 5.0) for i in range(6)]
    wall_ring(m, zb, hi_top - WALL, SH_LIP - 1.0, SH_Y1, gaps_right=[(2.0, 11.6)], gaps_left=[(16.5, 30.5)], top_gaps=vents)
    for sx in (-1, 1):
        solid(m, -hx if sx < 0 else 26.75, -26.75 if sx < 0 else hx, SH_Y0, SH_Y0 + 12, zb, lo_top - WALL, SHELL_COL)
    return m

def kx(x): return x - CX
def ky(y): return -(y - CY)

def build_battery(tex):
    m = Mesh()
    tex.append(label_texture(["LiPo 1S 3.7V", "500 mAh  1.85 Wh", "503035 + PCM + 10k NTC"], 35, 30,
                             (0.20, 0.36, 0.62), (240, 240, 240), sizes=[70, 56, 40]))
    lab = len(tex) - 1
    z0 = THK + 1.75 + 0.5 + 0.5 + 0.25          # BGA lid + gap pad + spreader + Kapton
    solid(m, kx(112), kx(147), ky(131), ky(101), z0, z0 + 5.0, (0.20, 0.36, 0.62), "mask", top_tex=lab)
    solid(m, kx(147), kx(148.5), ky(131), ky(101), z0 + 1.5, z0 + 3.5, (0.15, 0.15, 0.15))  # PCM board edge
    for k, col in enumerate([(0.85, 0.1, 0.1), (0.9, 0.9, 0.9), (0.05, 0.05, 0.05)]):     # BAT+ / NTC / GND
        yy = ky(115.0 + k * 1.0)
        solid(m, kx(148.5), kx(155.0), yy - 0.3, yy + 0.3, z0 + 2.3, z0 + 2.9, col)
        solid(m, kx(154.7), kx(155.3), yy - 0.3, yy + 0.3, THK + 2.9, z0 + 2.9, col)
    return m

def build_thermal():
    m = Mesh()
    lid = THK + 1.75
    solid(m, kx(118.5), kx(139.0), ky(138.0), ky(118.0), lid, lid + 0.5, (0.55, 0.62, 0.72))     # gap pad
    solid(m, kx(113.5), kx(148.0), ky(137.0), ky(102.0), lid + 0.5, lid + 1.0, (0.82, 0.83, 0.86), "metal")  # Al spreader
    solid(m, kx(113.5), kx(148.0), ky(137.0), ky(102.0), lid + 1.0, lid + 1.15, (0.80, 0.55, 0.15))  # Kapton
    return m

def merge(parts):
    """parts: [(Mesh, dz)] -> one Mesh with vertices offset in z."""
    out = Mesh()
    for mm, dz in parts:
        for (a, b, c), col, mat, uv, tx in zip(mm.v, mm.c, mm.mat, mm.uv, mm.tex):
            out.v.append(tuple((p[0], p[1], p[2] + dz) for p in (a, b, c)))
            out.c.append(col); out.mat.append(mat); out.uv.append(uv); out.tex.append(tx)
    return out

def assembly_frames(W, H, ss, frames, tmp):
    pcb, tex, placed, fps, cpl = build_scene()
    front, rear, bat, therm = build_front_shell(tex), build_rear_shell(tex), build_battery(tex), build_thermal()
    bg = background(W * ss, H * ss)
    for k in range(frames):
        t = k / frames
        e = 1 - ease((t - 0.30) / 0.30) + ease((t - 0.86) / 0.14)      # exploded -> closed -> exploded (loop)
        scene = merge([(front, -30 * e), (pcb, 0), (therm, 11 * e), (bat, 22 * e), (rear, 40 * e)])
        yaw = 2 * math.pi * t + math.radians(-35)
        elev = math.radians(24 + 6 * math.sin(2 * math.pi * t))
        dist = 165 + 135 * e
        tgt_z = 5 * e
        eye = np.array([0, -dist * math.cos(elev), dist * math.sin(elev) + tgt_z])
        R = rot_z(yaw)
        img = render(scene, tex, W * ss, H * ss, R, eye, fov=30, bg=bg, target=(0, 0, tgt_z))
        Image.fromarray((img * 255).astype(np.uint8)).resize((W, H), Image.LANCZOS).save(os.path.join(tmp, f"f{k:04d}.png"))
        print(f"\rframe {k + 1}/{frames}", end="", flush=True)
    print()

# ------------------------------------------------------------------ main --
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="?", default=os.path.join(HW, "..", "docs", "cartridge_pcb_3d.gif"))
    ap.add_argument("--frames", type=int, default=96)
    ap.add_argument("--size", default="720x540")
    ap.add_argument("--ss", type=int, default=2)
    ap.add_argument("--assembly", action="store_true", help="exploded PCB + battery + shell animation")
    a = ap.parse_args()
    if a.assembly and a.out.endswith("cartridge_pcb_3d.gif"):
        a.out = os.path.join(HW, "..", "docs", "cartridge_assembly_3d.gif")
    W, H = map(int, a.size.split("x"))
    m, tex, placed, fps, cpl = build_scene()
    print(f"scene: {len(m.v)} triangles, {len(placed)} placed parts, {len(tex)} textures")
    hits = courtyard_check(placed, fps)
    print("courtyard overlaps (same side):" if hits else "courtyard overlaps: none")
    for r1, r2, s, ox, oy in hits:
        print(f"  {r1:>4} x {r2:<4} ({'top' if s == 'F' else 'bottom'}): {ox:.2f} x {oy:.2f} mm")
    SW, SH = W * a.ss, H * a.ss
    bg = background(SW, SH)
    tmp = tempfile.mkdtemp(prefix="pcbgif_")
    if a.assembly:
        assembly_frames(W, H, a.ss, a.frames, tmp)
    for k in range(0 if a.assembly else a.frames):
        t = k / a.frames
        yaw = 2 * math.pi * t + math.radians(-30)
        # flip to show the bottom side (microSD, config flash, Tag-Connect) mid-way
        flip = math.pi * (ease((t - 0.35) / 0.15) - ease((t - 0.80) / 0.15) + 1) - math.pi
        R = rot_z(yaw) @ rot_x(flip)
        elev = math.radians(32 + 8 * math.sin(2 * math.pi * t))
        dist = 150
        eye = np.array([0, -dist * math.cos(elev), dist * math.sin(elev)])
        img = render(m, tex, SW, SH, R, eye, fov=27, bg=bg)
        im = Image.fromarray((img * 255).astype(np.uint8)).resize((W, H), Image.LANCZOS)
        im.save(os.path.join(tmp, f"f{k:04d}.png"))
        print(f"\rframe {k + 1}/{a.frames}", end="", flush=True)
    print()
    out = os.path.abspath(a.out)
    still = os.path.splitext(out)[0] + "_still.png"
    shutil.copy(os.path.join(tmp, "f0000.png"), still)
    fps_ = 24
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps_), "-i", os.path.join(tmp, "f%04d.png"),
                    "-vf", "split[a][b];[a]palettegen=max_colors=192:stats_mode=diff[p];[b][p]paletteuse=dither=sierra2_4a",
                    "-loop", "0", out], check=True)
    shutil.rmtree(tmp)
    print(f"wrote {out} ({os.path.getsize(out) / 1e6:.2f} MB) and {still}")

if __name__ == "__main__":
    main()
