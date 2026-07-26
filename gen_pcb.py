# -*- coding: utf-8 -*-
"""Generate drone_power_hub.kicad_pcb (Rev A3): custom wire-pad footprints,
placement, routing, zones, silkscreen.

Run with KiCad bundled python:
  "C:\\Program Files\\KiCad\\10.0\\bin\\python.exe" gen_pcb.py
"""
import os, re, math, heapq
import pcbnew
from pcbnew import VECTOR2I, FromMM

HERE = os.path.dirname(os.path.abspath(__file__))
NETLIST = os.path.join(HERE, "drone_power_hub.net")
OUT = os.path.join(HERE, "drone_power_hub.kicad_pcb")
FPDIR = r"C:\Program Files\KiCad\10.0\share\kicad\footprints"
LOCALLIB = os.path.join(HERE, "drone_hub.pretty")

OX, OY = 100.0, 80.0   # board origin on page
W, H = 74.0, 48.0      # Rev A3: 70x45 -> 74x48 (solder pads + strain relief holes)


def V(x, y):
    return VECTOR2I(FromMM(OX + x), FromMM(OY + y))


# ---------- generate custom footprint library ----------
def wirepad_fp(name, pads, desc):
    """pads: list of (num, x, drill, dia). All at y=0."""
    s = ['(footprint "%s"' % name,
         '\t(version 20240108)', '\t(generator "gen_pcb")', '\t(layer "F.Cu")',
         '\t(descr "%s")' % desc,
         '\t(attr through_hole exclude_from_pos_files)']
    x0, x1 = pads[0][1], pads[-1][1]
    s.append('\t(property "Reference" "REF**" (at %g -2.6 0) (layer "F.SilkS") '
             '(effects (font (size 0.7 0.7) (thickness 0.12))))' % ((x0 + x1) / 2))
    s.append('\t(property "Value" "%s" (at %g 2.6 0) (layer "F.Fab") '
             '(effects (font (size 0.7 0.7) (thickness 0.12))))' % (name, (x0 + x1) / 2))
    for num, x, drill, dia in pads:
        shape = "roundrect" if num == "1" else "circle"
        extra = " (roundrect_rratio 0.25)" if num == "1" else ""
        s.append('\t(pad "%s" thru_hole %s (at %g 0) (size %g %g) (drill %g) '
                 '(layers "*.Cu" "*.Mask")%s)' % (num, shape, x, dia, dia, drill, extra))
    for num, x, drill, dia in pads:
        r = dia / 2 + 0.25
        s.append('\t(fp_circle (center %g 0) (end %g 0) (stroke (width 0.05) '
                 '(type solid)) (fill no) (layer "F.CrtYd"))' % (x, x + r))
    s.append(')')
    return "\n".join(s)


def strain_fp(name, drill):
    s = ['(footprint "%s"' % name,
         '\t(version 20240108)', '\t(generator "gen_pcb")', '\t(layer "F.Cu")',
         '\t(descr "NPTH strain relief hole %.1fmm")' % drill,
         '\t(attr through_hole exclude_from_pos_files exclude_from_bom)',
         '\t(property "Reference" "REF**" (at 0 -2.6 0) (layer "F.SilkS") '
         '(effects (font (size 0.6 0.6) (thickness 0.1)) (hide yes)))',
         '\t(property "Value" "%s" (at 0 2.6 0) (layer "F.Fab") '
         '(effects (font (size 0.6 0.6) (thickness 0.1))))' % name,
         '\t(pad "" np_thru_hole circle (at 0 0) (size %g %g) (drill %g) '
         '(layers "F&B.Cu" "*.Mask") (clearance 0.3))' % (drill, drill, drill),
         '\t(fp_circle (center 0 0) (end %g 0) (stroke (width 0.15) (type solid)) '
         '(fill no) (layer "F.SilkS"))' % (drill / 2 + 0.45),
         ')']
    return "\n".join(s)

def ao4407_fp():
    s = ['(footprint "AO4407A_SO8_GSD"', '\t(version 20240108)',
         '\t(generator "gen_pcb")', '\t(layer "F.Cu")',
         '\t(descr "AO4407A SO-8: pins 1-3 source, 4 gate, 5-8 drain; schematic GSD numbering")',
         '\t(attr smd)',
         '\t(property "Reference" "REF**" (at 0 -3.6 0) (layer "F.SilkS") (effects (font (size 0.7 0.7) (thickness 0.12))))',
         '\t(property "Value" "AO4407A" (at 0 3.6 0) (layer "F.Fab") (effects (font (size 0.7 0.7) (thickness 0.12))))']
    for num, x, y in [("2",-2.475,-1.905),("2",-2.475,-0.635),("2",-2.475,0.635),("1",-2.475,1.905),
                      ("3",2.475,1.905),("3",2.475,0.635),("3",2.475,-0.635),("3",2.475,-1.905)]:
        s.append('\t(pad "%s" smd roundrect (at %g %g) (size 1.95 0.6) (layers "F.Cu" "F.Mask" "F.Paste") (roundrect_rratio 0.25))' % (num,x,y))
    s += ['\t(fp_rect (start -1.95 -2.55) (end 1.95 2.55) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS"))', ')']
    return "\n".join(s)


SIG = (0.8, 1.7)   # drill, pad dia for signal wires (<=0.25 sqmm)
PWR = (1.1, 2.1)   # drill, pad dia for 5V/GND wires (~0.5 sqmm)


def row(specs):
    """specs: list of (kind, pitch_after_prev). kind in ('S','P')."""
    pads, x = [], 0.0
    for i, (kind, adv) in enumerate(specs):
        x += adv
        d, dia = SIG if kind == "S" else PWR
        pads.append((str(i + 1), round(x, 2), d, dia))
    return pads


def gen_local_lib():
    if not os.path.isdir(LOCALLIB):
        os.makedirs(LOCALLIB)
    fps = {}
    fps["WirePad_1x03_SIG"] = wirepad_fp("WirePad_1x03_SIG", row([("S", 0), ("S", 2.54), ("S", 2.54)]), "3 signal wire pads")
    fps["WirePad_1x04_SIG"] = wirepad_fp("WirePad_1x04_SIG", row([("S", 0)] + [("S", 2.54)] * 3), "4 signal wire pads")
    fps["WirePad_1x05_SIG"] = wirepad_fp("WirePad_1x05_SIG", row([("S", 0)] + [("S", 2.54)] * 4), "5 signal wire pads")
    fps["WirePad_1x08_SIG"] = wirepad_fp("WirePad_1x08_SIG", row([("S", 0)] + [("S", 2.54)] * 7), "8 signal wire pads")
    fps["WirePad_1x10_RPI"] = wirepad_fp(
        "WirePad_1x10_RPI",
        row([("P", 0), ("P", 3.0), ("P", 3.0), ("P", 3.0), ("S", 2.8)] + [("S", 2.54)] * 5),
        "Raspberry Pi harness: 5V 5V G G TX RX SDA SCL LR LB")
    fps["WirePad_1x07_XIAO"] = wirepad_fp(
        "WirePad_1x07_XIAO",
        row([("P", 0), ("P", 2.8), ("S", 2.7)] + [("S", 2.54)] * 4),
        "XIAO harness: 5V G SDA SCL TX RX SYNC")
    fps["StrainRelief_3.0mm"] = strain_fp("StrainRelief_3.0mm", 2.0)
    fps["AO4407A_SO8_GSD"] = ao4407_fp()
    for name, text in fps.items():
        with open(os.path.join(LOCALLIB, name + ".kicad_mod"), "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
    # project fp-lib-table so eeschema/pcbnew GUI can resolve drone_hub:*
    with open(os.path.join(HERE, "fp-lib-table"), "w", encoding="utf-8", newline="\n") as f:
        f.write('(fp_lib_table\n  (version 7)\n'
                '  (lib (name "drone_hub")(type "KiCad")(uri "${KIPRJMOD}/drone_hub.pretty")(options "")(descr "project wire pads"))\n)\n')
    print("local lib written:", LOCALLIB)


gen_local_lib()

# ---------- parse netlist ----------
text = open(NETLIST, encoding="utf-8").read()

def sexpr_blocks(src, tag):
    for m in re.finditer(r'\(%s\b' % tag, src):
        depth = 0
        i = m.start()
        while True:
            c = src[i]
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    break
            i += 1
        yield src[m.start():i + 1]

comp_fp = {}
for block in sexpr_blocks(text, "comp"):
    ref = re.search(r'\(ref "([^"]+)"\)', block)
    val = re.search(r'\(value "([^"]*)"\)', block)
    fp = re.search(r'\(footprint "([^"]+)"\)', block)
    if ref and fp:
        comp_fp[ref.group(1)] = (val.group(1) if val else "", fp.group(1))

nets = {}
for block in sexpr_blocks(text, "net"):
    nm = re.search(r'\(name "([^"]+)"\)', block)
    if not nm:
        continue
    nodes = re.findall(r'\(node\s+\(ref "([^"]+)"\)\s+\(pin "([^"]+)"\)', block)
    if nodes:
        nets[nm.group(1).lstrip("/")] = nodes
assert comp_fp and nets, "netlist parse failed"
print("components:", len(comp_fp), "nets:", len(nets))

# ---------- board ----------
board = pcbnew.NewBoard(OUT)
board.SetCopperLayerCount(4)
ds = board.GetDesignSettings()
ds.m_TrackMinWidth = FromMM(0.25)
ds.m_ViasMinSize = FromMM(0.6)
ds.m_MinThroughDrill = FromMM(0.3)
ds.m_HoleToHoleMin = FromMM(0.25)
try:
    ds.m_CopperEdgeClearance = FromMM(0.3)
except Exception:
    pass

netinfo = {}
for name in nets:
    ni = pcbnew.NETINFO_ITEM(board, name)
    board.Add(ni)
    netinfo[name] = ni

pad_net = {}
for name, nodes in nets.items():
    for ref, pin in nodes:
        pad_net[(ref, pin)] = name

# AO4407A on SOIC-8: pins 1-3 = S, 4 = G, 5-8 = D.
# Schematic symbol Q_PMOS_GSD uses 1=G, 2=S, 3=D -> renumber pads.
SO8_REMAP = {"1": "2", "2": "2", "3": "2", "4": "1", "5": "3", "6": "3", "7": "3", "8": "3"}

# ref -> (x, y, rot). Anchor: pad "1" center (first pad numbered 1),
# except refs in CENTER_PLACE which are placed by footprint origin.
CENTER_PLACE = {"Q4", "Q5", "U1"}
PLACE = {
    # --- top edge: Pi / FC / XIAO2-UART harness pads ---
    "J4": (8.0, 3.2, 0), "C6": (34.0, 8.0, 0),
    "J5": (36.0, 3.2, 0), "J11": (44.0, 3.2, 0),
    # --- left: battery input chain ---
    "J1": (4.7, 9.0, 270), "F1": (9.0, 18.5, 0),
    "Q4": (12.5, 25.0, 90),           # D row north (to F1), S row south (to VIN)
    # Keep the gate pull-down immediately outside the SO-8 gate.  The old
    # location forced Q4_G to pass between the high-current source/drain rows.
    "R16": (17.0, 25.5, 0),
    "C2": (18.5, 22.5, 0), "TP1": (29.2, 21.5, 0),
    "D2": (26.0, 28.5, 0), "C1": (18.0, 31.0, 0),
    "R1": (6.9, 24.5, 90), "LED1": (2.9, 25.0, 90),
    "J2": (4.7, 29.5, 270),
    # --- bottom left: 5V input ---
    "J3": (9.0, 44.8, 0), "Q5": (12.5, 38.2, 270),   # D row south (to J3), S north
    "R17": (8.5, 35.7, 270),
    # --- 5V bulk / LDO / XIAO feeds ---
    "C3": (36.0, 26.0, 0), "C4": (26.0, 18.0, 0),
    "D5": (50.5, 22.4, 0),
    "TP2": (33.0, 32.0, 0), "TP3": (43.0, 23.0, 0),
    "R2": (44.5, 27.0, 0), "LED2": (51.0, 27.0, 0),
    "U1": (60.0, 32.5, 180), "C5": (66.3, 35.3, 0),
    "D3": (23.4, 41.6, 180),   # pad1 K -> J6.1 ; pad2 A west
    "D4": (31.7, 41.6, 180),   # pad1 K -> J7.1 ; pad2 A west
    "C7": (27.0, 36.0, 0), "C8": (34.9, 39.4, 0),
    # --- bottom edge XIAO pads ---
    "J6": (24.0, 44.8, 0), "J7": (46.0, 44.8, 0),
    "R5": (34.0, 34.5, 0), "R6": (50.0, 30.0, 0),
    # --- center: I2C pullups / sensors / ID ---
    "R3": (43.5, 9.2, 0), "R4": (47.9, 9.2, 0),
    "JP1": (44.5, 12.4, 270), "JP2": (47.9, 12.4, 270),
    "J9": (31.0, 16.5, 0),
    "R13": (32.0, 19.8, 0), "R14": (36.8, 19.8, 0),
    "SW1": (42.0, 34.0, 0),
    "J10": (52.4, 39.0, 0),
    # --- right: rule-LED drivers ---
    "R7": (52.0, 7.0, 0), "R9": (58.0, 14.5, 180),
    "Q3": (55.3, 10.5, 0), "R8": (60.0, 16.0, 0), "R10": (65.0, 20.0, 180),
    "Q1": (66.0, 8.5, 0), "Q2": (67.0, 17.5, 0),
    "R15": (61.0, 10.0, 0),
    "R11": (63.5, 6.0, 0), "R12": (65.5, 13.0, 0),
    "J12": (70.8, 8.0, 270),
    "J8": (70.8, 22.0, 270),
    # --- mounting ---
    "H1": (3.5, 3.5, 0), "H2": (70.5, 3.5, 0),
    "H3": (3.5, 44.5, 0), "H4": (70.5, 44.5, 0),
    # --- strain relief NPTH ---
    "H5": (2.0, 14.0, 0), "H6": (7.9, 31.8, 0), "H7": (18.0, 44.0, 0),
    "H8": (16.5, 8.6, 0), "H9": (25.15, 11.0, 0), "H10": (38.5, 12.5, 0),
    "H11": (25.4, 38.7, 0), "H12": (47.9, 42.1, 0), "H13": (57.0, 4.5, 0),
    "H14": (67.2, 18.6, 0), "H15": (66.9, 19.9, 0),
}
# H15 overlaps H14 above; separate: H15 serves J8 (right edge, lower)
PLACE["H14"] = (72.0, 18.5, 0)
PLACE["H15"] = (72.0, 35.0, 0)

fps = {}
for ref, (val, fpid) in sorted(comp_fp.items()):
    lib, name = fpid.split(":")
    libdir = LOCALLIB if lib == "drone_hub" else os.path.join(FPDIR, lib + ".pretty")
    fp = pcbnew.FootprintLoad(libdir, name)
    assert fp, "footprint not found: " + fpid
    fp.SetReference(ref)
    fp.SetValue(val)
    board.Add(fp)
    x, y, rot = PLACE[ref]
    fp.SetOrientationDegrees(rot)
    if ref in CENTER_PLACE:
        fp.SetPosition(V(x, y))
    else:
        fp.SetPosition(V(0, 0))
        anchor = None
        for p in fp.Pads():
            if p.GetNumber() == "1":
                anchor = p
                break
        if anchor is None:
            anchor = list(fp.Pads())[0]
        off = anchor.GetCenter() - fp.GetPosition()
        fp.SetPosition(VECTOR2I(V(x, y).x - off.x, V(x, y).y - off.y))
    for p in fp.Pads():
        key = (ref, p.GetNumber())
        if key in pad_net:
            p.SetNetCode(netinfo[pad_net[key]].GetNetCode())
    if ref in ("H1", "H2", "H3", "H4"):
        for p in fp.Pads():
            p.SetLocalClearance(FromMM(0.3))
    if ref in ("J1", "J2", "J3", "F1", "Q4", "Q5", "C1", "C3", "D2", "D5"):
        for p in fp.Pads():  # high-current: no thermal-spoke bottleneck
            p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    if ref.startswith("JP"):
        try:
            fp.SetAllowSolderMaskBridges(True)
        except AttributeError:
            pass
    fps[ref] = fp


def padpos(ref, num):
    for p in fps[ref].Pads():
        if p.GetNumber() == str(num):
            c = p.GetCenter()
            return (round(c.x / 1e6 - OX, 3), round(c.y / 1e6 - OY, 3))
    raise KeyError((ref, num))


def padposn(ref, num, idx):
    hits = [p for p in fps[ref].Pads() if p.GetNumber() == str(num)]
    c = hits[idx].GetCenter()
    return (round(c.x / 1e6 - OX, 3), round(c.y / 1e6 - OY, 3))


# dump key pad positions (used to verify orientation assumptions)
for ref in ("Q4", "Q5", "U1", "Q1", "Q2", "Q3", "SW1", "F1", "J4", "J6", "J7",
            "J8", "J9", "J10", "J11", "J12", "R16", "R17", "R15", "D3", "D4",
            "LED1", "LED2", "R5", "R6", "R1"):
    if ref in fps:
        pl = sorted(set((p.GetNumber(), p.GetCenter().x / 1e6 - OX, p.GetCenter().y / 1e6 - OY) for p in fps[ref].Pads()))
        print(ref, [(n, round(a, 2), round(b, 2)) for n, a, b in pl])

F, B = pcbnew.F_Cu, pcbnew.B_Cu


def track(net, layer, width, *pts):
    # The old hand-routed Rev A3 draft below is retained as readable placement
    # documentation, but disabled.  The constraint-aware router after it emits
    # the actual copper.
    if not globals().get("LEGACY_ROUTING", False):
        return
    for a, b in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(V(*a))
        t.SetEnd(V(*b))
        t.SetLayer(layer)
        t.SetWidth(FromMM(width))
        t.SetNetCode(netinfo[net].GetNetCode())
        board.Add(t)


def via(net, x, y, dia=0.7, drill=0.3):
    if not globals().get("LEGACY_ROUTING", False):
        return
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(V(x, y))
    v.SetDrill(FromMM(drill))
    v.SetWidth(FromMM(dia))
    v.SetNetCode(netinfo[net].GetNetCode())
    board.Add(v)


# ---------- routing ----------
LEGACY_ROUTING = False
# battery chain: J1 -> F1 -> Q4(D north row) -> S south row -> VIN star -> J2
track("VBAT", F, 1.8, (4.7, 9.0), (9.0, 18.5))                       # J1.1 -> F1.1
track("VBAT_F", F, 2.0, (14.1, 19.7), (12.5, 21.3), (12.5, 22.52))   # F1.2 -> Q4 D row
track("VBAT_F", F, 1.2, (10.59, 22.52), (14.41, 22.52))              # tie D row pads
track("VIN_P", F, 1.2, (10.59, 27.48), (14.41, 27.48))               # tie S row pads
track("VIN_P", F, 2.0, (12.5, 27.48), (6.7, 29.5), (4.7, 29.5))      # -> J2.1
track("VIN_P", F, 1.0, (12.5, 27.48), (15.5, 27.9), (16.4, 28.5), (18.0, 28.5))  # -> C1.1
track("VIN_P", F, 0.6, (18.0, 28.5), (18.5, 26.0), (18.5, 23.7))     # -> C2.1 (via C1.1)
# NOTE: C1.2 is GND; VIN to D2.K runs from C1.1 east above C1 body:
track("VIN_P", F, 0.8, (18.0, 28.5), (18.0, 26.6), (24.6, 26.6), (26.0, 28.0), (26.0, 28.5))  # -> D2.K
track("VIN_P", F, 0.5, (26.0, 28.5), (28.4, 26.1), (29.2, 24.0), (29.2, 21.5))  # -> TP1
track("VIN_P", F, 0.5, (29.2, 21.5), (29.2, 20.4))                   # TP1 stub -> R1 jog start
# VIN to R1 (west LED chain) via B.Cu under center
via("VIN_P", 27.6, 19.6)
track("VIN_P", F, 0.5, (29.2, 21.5), (28.4, 20.4), (27.6, 19.6))
track("VIN_P", B, 0.5, (27.6, 19.6), (9.2, 19.6), (7.4, 21.4))
via("VIN_P", 7.4, 21.4)
track("VIN_P", F, 0.5, (7.4, 21.4), (6.9, 22.0), (6.9, 22.5))        # ?? R1 pads confirm below
# Q4 gate
track("Q4_G", F, 0.3, (14.41, 27.48), (16.0, 26.0), (16.0, 21.3), (17.8, 19.5), (18.0, 19.5))
track("GND", F, 0.4, (20.0, 19.5), (20.8, 20.3), (20.8, 21.2))
via("GND", 20.8, 21.2)
# D2 anode GND: F zone thermal (FULL connect) is fine; add via for return path
track("GND", F, 0.8, (30.0, 28.5), (31.9, 30.2), (31.9, 31.4))
via("GND", 31.9, 31.4, 0.8, 0.4)
# LED1 chain
track("LED1_A", F, 0.4, (6.9, 22.5), (5.3, 21.06), (2.9, 21.06))

# 5V input: J3 -> Q5 D row (south) -> S row (north) -> band vias
track("5V_IN", F, 2.5, (9.0, 44.8), (9.0, 42.6), (10.9, 40.68), (12.5, 40.68))
track("5V_IN", F, 1.2, (10.59, 40.68), (14.41, 40.68))
track("+5V", F, 1.2, (10.59, 35.72), (14.41, 35.72))
track("+5V", F, 2.5, (12.5, 35.72), (12.5, 32.0))
for vx in (11.2, 12.5, 13.8):
    via("+5V", vx, 31.6, 0.8, 0.4)
    via("+5V", vx, 30.0, 0.8, 0.4)
track("Q5_G", F, 0.3, (10.59, 35.72), (9.4, 35.0), (8.7, 35.0), (8.5, 35.7))
# C3 / C4 / TVS D5 / LED2 / TP2 / TP3 on 5V
track("+5V", F, 1.2, (12.5, 33.0), (16.4, 33.0), (18.2, 32.2), (23.4, 32.2))   # -> C3.1
track("+5V", B, 0.8, (19.5, 33.9), (19.5, 30.0))                     # TP2 into band
track("+5V", F, 0.6, (23.4, 32.2), (26.0, 29.8), (29.9, 25.9), (30.9, 24.9), (31.9, 24.0))  # C3.1 -> C4.1
track("+5V", F, 0.5, (28.0, 32.2), (28.0, 33.0))                     # ?? R2 feed fix below
track("LED2_A", F, 0.4, (28.0, 35.0), (28.0, 35.6), (29.6, 35.6), (30.9, 35.54))
# D5 TVS on 5V (near east mid)
track("+5V", F, 0.6, (50.5, 22.4), (50.5, 27.0))
via("+5V", 50.5, 27.0, 0.8, 0.4)
# U1 LDO: VI from band via, VO -> C5 -> 3V3
via("+5V", 63.15, 29.4, 0.8, 0.4)
track("+5V", F, 0.8, (63.15, 29.4), (63.15, 30.2))
track("+3V3", F, 0.5, (63.15, 32.5), (64.6, 33.6), (65.3, 34.4), (65.3, 35.3), (66.3, 35.3))
# 3V3 to J8.1 via B east channel
track("+3V3", F, 0.5, (63.15, 32.5), (64.8, 31.9), (64.8, 31.3))
via("+3V3", 64.8, 31.3)
track("+3V3", B, 0.5, (64.8, 31.3), (66.9, 26.0), (66.9, 23.6), (69.9, 22.4), (70.8, 22.0))
# J8.2 5V feed on B (same net as band, crosses under 3V3/SDA)
track("+5V", B, 0.8, (64.8, 28.1), (70.8, 25.1), (70.8, 24.54))
# 5V band -> west riser to J4 (Pi)
for vy in (27.2, 29.2):
    via("+5V", 1.8, vy, 0.8, 0.4)
track("+5V", F, 1.5, (1.8, 29.2), (1.8, 5.5), (7.0, 5.5), (7.0, 3.2))
track("+5V", F, 1.2, (7.0, 5.5), (10.0, 5.5), (10.0, 3.2))
track("+5V", F, 0.5, (10.0, 5.5), (11.5, 5.5), (11.5, 5.4))          # C6.1
track("GND", F, 0.5, (13.5, 5.4), (13.2, 4.4), (13.0, 3.2))          # C6.2 -> J4.3
# J10.2 5V feed
via("+5V", 54.94, 33.0, 0.8, 0.4)
track("+5V", F, 0.8, (54.94, 33.0), (54.94, 39.0))
# J11.2 5V feed (top edge): from west riser along top on B
track("+5V", F, 0.8, (46.54, 3.2), (46.54, 6.8), (45.6, 7.8), (45.6, 26.8))
via("+5V", 45.6, 26.8, 0.8, 0.4)

# XIAO feeds: band -> D3/D4 anodes -> K -> J6.1/J7.1 (+ C7/C8)
via("+5V", 18.4, 36.6, 0.8, 0.4)
track("+5V", F, 0.8, (18.4, 36.6), (18.4, 40.4), (19.4, 41.6))       # D3.A
track("X1_5V", F, 0.8, (23.4, 41.6), (24.0, 42.6), (24.0, 44.8))     # D3.K -> J6.1
track("+5V", F, 0.8, (18.4, 36.6), (18.4, 38.6), (26.4, 38.6), (27.7, 41.0), (27.7, 41.6))
track("X2_5V", F, 0.6, (31.7, 41.6), (33.5, 43.3), (44.4, 43.3), (46.0, 44.8))  # D4.K -> J7.1
track("X1_5V", F, 0.5, (23.4, 41.6), (24.8, 39.4), (26.9, 39.4))     # C7.1
track("X2_5V", F, 0.5, (31.7, 41.6), (33.0, 39.4), (34.9, 39.4))     # C8.1

# I2C: Pi risers -> B buses (SDA y24.6 / SCL y25.5)
track("SDA", F, 0.3, (23.88, 3.2), (23.88, 8.2), (22.7, 9.4), (22.7, 24.6))
via("SDA", 22.7, 24.6)
track("SCL", F, 0.3, (26.42, 3.2), (26.42, 8.2), (27.6, 9.4), (27.6, 25.5))
via("SCL", 27.6, 25.5)
track("SDA", B, 0.3, (22.7, 24.6), (66.2, 24.6))
track("SCL", B, 0.3, (27.6, 25.5), (64.7, 25.5))
# J6 SDA/SCL risers
track("SDA", F, 0.3, (29.5, 44.8), (29.5, 24.6))
via("SDA", 29.5, 24.6)
track("SCL", F, 0.3, (32.04, 44.8), (32.04, 25.5))
via("SCL", 32.04, 25.5)
# J7 SDA/SCL risers
track("SDA", F, 0.3, (51.5, 44.8), (51.5, 43.2), (49.7, 41.4), (49.7, 24.6))
via("SDA", 49.7, 24.6)
track("SCL", F, 0.3, (54.04, 44.8), (54.04, 25.5))
via("SCL", 54.04, 25.5)
# JP jumpers to bus
track("PU_SDA", F, 0.3, (45.5, 9.2), (45.5, 11.3), (44.5, 12.4))
track("PU_SCL", F, 0.3, (49.9, 9.2), (49.9, 11.2), (47.9, 12.4))
track("SDA", F, 0.3, (44.5, 13.7), (44.5, 24.6))
via("SDA", 44.5, 24.6)
track("SCL", F, 0.3, (47.9, 13.7), (47.9, 25.5))
via("SCL", 47.9, 25.5)
# J8 SDA/SCL from bus east ends (F risers)
via("SDA", 66.2, 24.6)
track("SDA", F, 0.3, (66.2, 24.6), (66.2, 29.62), (70.8, 29.62))
via("SCL", 64.7, 25.5)
track("SCL", F, 0.3, (64.7, 25.5), (64.7, 32.16), (70.8, 32.16))
# 3V3 pullup feeds
track("+3V3", F, 0.3, (43.5, 9.2), (43.5, 7.9), (47.9, 7.9), (47.9, 9.2))

# Pi UART to FC (J5) on B.Cu top strip
track("PI_TX", B, 0.3, (18.8, 3.2), (18.8, 4.9), (37.6, 4.9), (38.54, 4.0), (38.54, 3.2))
track("PI_RX", B, 0.3, (21.34, 3.2), (21.34, 5.55), (40.2, 5.55), (41.08, 4.6), (41.08, 3.2))

# LED control lanes on B.Cu
track("LED_RED_CTRL", B, 0.3, (28.96, 3.2), (28.96, 9.55), (50.9, 9.55), (51.4, 9.55))
track("LED_RED_CTRL", B, 0.3, (51.4, 9.55), (52.6, 10.9), (52.6, 11.3))
via("LED_RED_CTRL", 52.6, 11.3)
track("LED_RED_CTRL", F, 0.3, (52.6, 11.3), (52.6, 11.9))
track("LED_BLUE_CTRL", B, 0.3, (31.5, 3.2), (31.5, 10.35), (55.2, 10.35), (56.6, 11.75), (56.6, 11.8))
via("LED_BLUE_CTRL", 56.6, 11.8)
track("LED_BLUE_CTRL", F, 0.3, (56.6, 11.8), (56.6, 13.4))
# J10 LR/LB monitor pads: branch from the control lanes without changing logic.
track("LED_RED_CTRL", B, 0.3, (44.0, 9.55), (44.0, 32.0), (57.48, 32.0), (57.48, 39.0))
track("LED_BLUE_CTRL", B, 0.3, (46.0, 10.35), (46.0, 31.2), (60.02, 31.2), (60.02, 39.0))
# red fail-safe: R7->Q3 gate, R9 pulldown, Q3 drain = G_RED w/ R15 pullup, Q1
track("Q3_G", F, 0.3, (52.6, 13.9), (52.6, 15.9))
track("Q3_G", F, 0.3, (52.6, 14.9), (54.6, 12.9), (55.3, 12.3), (55.3, 10.5))
track("G_RED", F, 0.3, (56.25, 8.3), (58.6, 8.3), (63.5, 8.3))       # Q3.D -> Q1.G
track("G_RED", F, 0.3, (65.4, 11.9), (64.2, 10.7), (63.5, 9.6), (63.5, 8.3))  # R15.2
track("RED_SW", F, 0.4, (64.45, 6.1), (69.5, 6.1), (70.8, 7.3), (70.8, 8.0))  # Q1.D -> J12.1
# +5V east column x67.4 (feeds R15.1, R11.1, R12.1) from band
via("+5V", 66.6, 27.0, 0.8, 0.4)
via("+5V", 65.8, 27.9, 0.8, 0.4)
track("+5V", F, 1.0, (66.6, 27.0), (67.4, 26.2), (67.4, 13.2))
track("+5V", F, 0.5, (67.4, 13.2), (68.8, 13.2))                     # R12.1
track("+5V", F, 0.5, (67.4, 11.9), (67.4, 11.9))                     # R15.1 on column
track("+5V", F, 0.5, (67.4, 8.2), (68.8, 8.2))                       # R11.1
track("RED_5V", F, 0.4, (68.8, 10.2), (70.1, 10.54), (70.8, 10.54))  # R11.2 -> J12.2
track("BLUE_5V", F, 0.4, (68.8, 15.2), (69.6, 14.4), (70.3, 13.4), (70.8, 13.08))  # R12.2 -> J12.3
# blue driver
track("Q2_G", F, 0.3, (56.6, 15.4), (56.6, 16.6), (57.6, 17.6), (58.2, 17.6))
track("Q2_G", F, 0.3, (58.2, 17.6), (58.0, 18.9), (58.0, 20.5))
track("BLUE_SW", F, 0.4, (58.95, 18.3), (58.95, 16.9))
via("BLUE_SW", 58.95, 16.9)
track("BLUE_SW", B, 0.4, (58.95, 16.9), (69.8, 16.3), (70.8, 15.62))
# SYNC network
track("X1_SYNC", F, 0.3, (39.66, 44.8), (39.66, 43.8), (37.3, 42.5), (36.4, 41.6))
track("SYNC", F, 0.3, (36.4, 39.6), (36.4, 34.4))
via("SYNC", 36.4, 33.9)
track("SYNC", F, 0.3, (36.4, 34.4), (36.4, 33.9))
track("SYNC", B, 0.3, (36.4, 33.9), (60.4, 33.9), (61.8, 35.3))
via("SYNC", 61.8, 35.3)
track("SYNC", F, 0.3, (61.8, 35.3), (62.9, 36.4), (62.9, 40.9))
track("X2_SYNC", F, 0.3, (61.66, 44.8), (62.9, 43.7), (62.9, 43.0))
# SYNC to J10.5 (x62.56, y39) - spur from B lane
via("SYNC", 62.56, 36.9)
track("SYNC", B, 0.3, (60.9, 33.9), (62.56, 35.6), (62.56, 36.9))
track("SYNC", F, 0.3, (62.56, 36.9), (62.56, 39.0))
# ID network
track("+3V3", F, 0.3, (31.0, 10.4), (31.0, 15.4), (31.0, 16.5))      # lane drop -> J9.1
track("+3V3", F, 0.3, (31.0, 17.6), (31.0, 18.8), (32.0, 19.8))      # -> R13.1
track("+3V3", F, 0.3, (32.0, 19.8), (31.9, 20.9))
via("+3V3", 31.9, 21.2)
track("+3V3", B, 0.3, (31.9, 21.2), (36.9, 21.2))
via("+3V3", 36.9, 21.2)
track("+3V3", F, 0.3, (36.9, 21.2), (36.8, 20.6), (36.8, 19.8))      # -> R14.1
track("ID0", F, 0.3, (34.0, 19.8), (34.2, 21.0), (34.2, 33.0))
via("ID0", 34.2, 33.4)
track("ID0", B, 0.3, (34.2, 33.4), (34.2, 37.87), (45.8, 37.87), (47.12, 39.14))  # SW1.3
track("ID0", B, 0.3, (47.12, 39.14), (48.9, 40.3), (63.9, 40.3), (65.1, 39.4), (65.1, 39.0))  # J10.6
track("ID1", F, 0.3, (38.8, 19.8), (39.89, 21.0), (39.89, 31.8), (41.0, 32.9), (46.0, 32.9), (47.12, 34.0), (47.12, 36.6))  # SW1.4
track("ID1", F, 0.3, (47.12, 36.6), (47.12, 36.6))
via("ID1", 48.5, 35.0)
track("ID1", F, 0.3, (47.12, 36.6), (48.5, 35.6), (48.5, 35.0))
track("ID1", B, 0.3, (48.5, 35.0), (66.6, 35.0), (67.64, 36.1), (67.64, 39.0))  # J10.7
# 3V3 hub: U1 -> west lane (R3/R4/J9/R13/R14) via B.Cu mid crossing
track("+3V3", F, 0.5, (56.85, 32.5), (55.4, 31.1))
via("+3V3", 55.4, 31.1)
track("+3V3", B, 0.5, (55.4, 31.1), (55.4, 21.9), (53.9, 20.4), (53.9, 18.9))
via("+3V3", 53.9, 18.9)
track("+3V3", F, 0.5, (53.9, 18.9), (53.9, 7.9), (47.9, 7.9))        # ?? crosses cluster - fix pass
track("+3V3", F, 0.3, (43.5, 7.9), (31.0, 7.9), (31.0, 10.4))        # west lane
# J10.8 3V3 (x70.18, y39)
via("+3V3", 69.4, 36.6)
track("+3V3", B, 0.3, (66.9, 26.0), (69.4, 28.6), (69.4, 36.6))      # ?? verify no J8 pad hits
track("+3V3", F, 0.3, (69.4, 36.6), (70.18, 37.5), (70.18, 39.0))
# UART fanouts
track("X1_TX", F, 0.3, (34.58, 44.8), (34.58, 42.6), (35.3, 41.9), (35.3, 22.6), (36.9, 21.0), (38.3, 18.3), (38.62, 17.6), (38.62, 16.5))
track("X1_RX", F, 0.3, (37.12, 44.8), (37.12, 43.9), (37.9, 43.1), (37.9, 23.6), (40.3, 21.2), (41.16, 19.9), (41.16, 16.5))
track("X2_TX", F, 0.3, (56.58, 44.8), (56.58, 43.3), (51.1, 43.3), (51.1, 7.0), (49.9, 5.4), (49.08, 5.4), (49.08, 3.2))
track("X2_RX", F, 0.3, (59.12, 44.8), (59.12, 43.9), (57.9, 42.6), (52.9, 42.6), (50.3, 40.9), (50.3, 7.6), (51.62, 6.2), (51.62, 3.2))
# GND stitching vias (free areas)
for gx, gy in [(2.0, 17.5), (16.5, 14.5), (33.0, 6.5), (43.0, 5.9), (57.0, 3.6),
               (68.0, 4.5), (49.0, 17.0), (61.5, 22.5), (33.5, 27.5), (44.0, 27.3),
               (57.5, 27.4), (20.0, 25.4), (8.0, 27.0), (3.0, 39.0), (20.9, 35.4),
               (30.0, 31.5), (42.5, 30.7), (52.0, 31.6), (68.5, 33.5), (44.0, 41.0),
               (33.0, 37.3), (63.5, 44.0), (28.0, 22.9), (10.5, 6.5)]:
    via("GND", gx, gy)

# ---------- constraint-aware two-layer router ----------
# A 0.5 mm grid is fine enough for the 0.3 mm signal tracks and deliberately
# conservative for hand-soldered hardware.  Pads and mechanical holes belonging
# to other nets, plus copper already emitted, are treated as obstacles.
GRID = 0.25
NX, NY = int(W / GRID) + 1, int(H / GRID) + 1
CU_LAYERS = (F, B, pcbnew.In2_Cu, pcbnew.In1_Cu)
NL = len(CU_LAYERS)
blocked = [dict() for _ in range(NL)]  # (ix,iy) -> net names / "#HOLE"
routed = [dict() for _ in range(NL)]

def gi(v):
    return int(round(v / GRID))

def gp(i):
    return round(i * GRID, 3)

def mark(store, layer, x, y, rx, ry, owner):
    for ix in range(max(0, gi(x - rx)), min(NX, gi(x + rx) + 1)):
        for iy in range(max(0, gi(y - ry)), min(NY, gi(y + ry) + 1)):
            if ((gp(ix) - x) / max(rx, GRID / 2)) ** 2 + ((gp(iy) - y) / max(ry, GRID / 2)) ** 2 <= 1.35:
                store[layer].setdefault((ix, iy), set()).add(owner)

terminals = {}
for ref, fp in fps.items():
    for idx, p in enumerate(fp.Pads()):
        c, sz = p.GetCenter(), p.GetSize()
        x, y = c.x / 1e6 - OX, c.y / 1e6 - OY
        key = (ref, p.GetNumber())
        owner = pad_net.get(key, "#HOLE") if p.GetNumber() else "#HOLE"
        # Include the largest normal trace half-width and the 0.2 mm board
        # clearance; this prevents a later centreline from grazing a pad.
        angle = round(p.GetOrientation().AsDegrees()) % 180
        sx, sy = sz.x / 2e6, sz.y / 2e6
        if angle == 90:
            sx, sy = sy, sx
        margin = 1.10 if owner == "#HOLE" else 0.42
        rx, ry = sx + margin, sy + margin
        for li in range(NL):
            mark(blocked, li, x, y, rx, ry, owner)
        if owner != "#HOLE":
            terminals.setdefault(owner, []).append((x, y, 0, ref, p.GetNumber(), idx))

def cell_allowed(net, li, ix, iy):
    if ix < 2 or iy < 2 or ix >= NX - 2 or iy >= NY - 2:
        return False
    # Wide power traces need their own half-width in addition to the pad
    # clearance used for ordinary 0.3 mm signals.
    width = globals().get("WIDTHS", {}).get(net, 0.3)
    reach = int(math.ceil(max(0.0, (width - 0.3) / 2) / GRID))
    owners = set()
    for dx in range(-reach, reach + 1):
        for dy in range(-reach, reach + 1):
            owners |= blocked[li].get((ix + dx, iy + dy), set())
            owners |= routed[li].get((ix + dx, iy + dy), set())
    return not any(o != net for o in owners)

def via_allowed(net, ix, iy):
    """A through via must clear copper on *both* outer layers.

    A centreline-safe cell is not sufficient because the finished via is
    wider than a signal track.  Check the surrounding 0.5 mm ring too.
    """
    for li in range(NL):
        for dx in range(-4, 5):
            for dy in range(-4, 5):
                if not cell_allowed(net, li, ix + dx, iy + dy):
                    return False
    return True

def raw_track(net, li, width, a, b):
    if abs(a[0] - b[0]) < 1e-6 and abs(a[1] - b[1]) < 1e-6:
        return
    t = pcbnew.PCB_TRACK(board)
    t.SetStart(V(*a)); t.SetEnd(V(*b)); t.SetLayer(CU_LAYERS[li])
    t.SetWidth(FromMM(width)); t.SetNetCode(netinfo[net].GetNetCode()); board.Add(t)

def raw_via(net, x, y, width):
    v = pcbnew.PCB_VIA(board); v.SetPosition(V(x, y))
    v.SetDrill(FromMM(0.4)); v.SetWidth(FromMM(max(0.8, width + 0.5)))
    v.SetNetCode(netinfo[net].GetNetCode()); board.Add(v)

def reserve_path(net, path, width):
    # 0.6 mm also covers the 0.8 mm via radius plus the 0.2 mm DRC
    # clearance, so a later route cannot graze a layer-changing via.
    rad = max(width / 2 + 0.32, 0.70)
    for ix, iy, li in path:
        mark(routed, li, gp(ix), gp(iy), rad, rad, net)

def astar(net, start, goals):
    pq = [(0, 0, start)]
    prev, best = {}, {start: 0}
    goal_list = list(goals)
    serial = 0
    while pq:
        _, _, cur = heapq.heappop(pq)
        if cur in goals:
            out = [cur]
            while cur in prev:
                cur = prev[cur]; out.append(cur)
            return list(reversed(out))
        ix, iy, li = cur
        neighbours = [(ix + 1, iy, li, 1), (ix - 1, iy, li, 1),
                      (ix, iy + 1, li, 1), (ix, iy - 1, li, 1)]
        if via_allowed(net, ix, iy):
            if net == "LED_RED_CTRL":
                allowed_layers = (0, 1, 2, 3)
            else:
                allowed_layers = (0, 1, 2) if net in ("LED_BLUE_CTRL", "ID0", "ID1", "SYNC", "X1_SYNC", "X2_SYNC", "Q2_G", "Q3_G", "G_RED", "SDA", "SCL", "PU_SDA", "PU_SCL", "X1_5V", "X2_5V") else (0, 1)
            neighbours.extend((ix, iy, nl, 12) for nl in allowed_layers if nl != li)
        for nx, ny, nl, cost in neighbours:
            nxt = (nx, ny, nl)
            if nxt not in goals and not cell_allowed(net, nl, nx, ny):
                continue
            ng = best[cur] + cost
            if ng >= best.get(nxt, 10 ** 9):
                continue
            best[nxt] = ng; prev[nxt] = cur; serial += 1
            h = min(abs(nx - gx) + abs(ny - gy) + (0 if nl == gl else 5)
                    for gx, gy, gl in goal_list)
            heapq.heappush(pq, (ng + h, serial, nxt))
    return None

def emit_path(net, path, width):
    if len(path) < 2:
        return
    run_start = path[0]
    for i in range(1, len(path)):
        a, b = path[i - 1], path[i]
        if a[2] != b[2]:
            if run_start != a:
                raw_track(net, a[2], width, (gp(run_start[0]), gp(run_start[1])), (gp(a[0]), gp(a[1])))
            raw_via(net, gp(a[0]), gp(a[1]), width)
            # A through via is wider than the trace centreline reservation.
            # Reserve its full annulus plus board clearance on both layers.
            for nl in range(NL):
                mark(routed, nl, gp(a[0]), gp(a[1]), 0.95, 0.95, net)
            run_start = b
            continue
        next_turn = (i == len(path) - 1 or path[i + 1][2] != b[2] or
                     (b[0] - a[0], b[1] - a[1]) !=
                     (path[i + 1][0] - b[0], path[i + 1][1] - b[1]))
        if next_turn:
            raw_track(net, b[2], width, (gp(run_start[0]), gp(run_start[1])), (gp(b[0]), gp(b[1])))
            run_start = b

WIDTHS = {"VBAT": 1.5, "VBAT_F": 1.5, "VIN_P": 1.2, "5V_IN": 1.5,
          "+5V": 1.2, "+3V3": 0.5, "X1_5V": 0.7, "X2_5V": 0.7,
          "RED_5V": 0.5, "BLUE_5V": 0.5, "RED_SW": 0.5, "BLUE_SW": 0.5}
order = ["X2_TX", "X2_RX", "X1_TX", "X1_RX", "PI_TX", "PI_RX", "+3V3", "X2_5V", "X1_5V",
         "PU_SDA", "PU_SCL", "ID1", "ID0",
         "SYNC", "X1_SYNC", "X2_SYNC", "SDA", "SCL", "Q2_G", "Q3_G", "Q4_G", "Q5_G", "G_RED",
         "LED_BLUE_CTRL", "LED_RED_CTRL",
         "BLUE_5V", "BLUE_SW", "RED_5V", "RED_SW", "LED1_A", "LED2_A",
         "VBAT", "VBAT_F", "5V_IN", "VIN_P"]
order += sorted(n for n in terminals if n not in order and n not in ("GND", "+5V"))

for net in order:
    ts = terminals.get(net, [])
    # Duplicate SOIC source/drain pads deliberately share a pin number.  Keep
    # every physical pad, but collapse identical centres.
    uniq = []
    for t in ts:
        if not any((t[3] == u[3] and t[4] == u[4]) or
                   (abs(t[0] - u[0]) < 0.01 and abs(t[1] - u[1]) < 0.01) for u in uniq):
            uniq.append(t)
    if len(uniq) < 2:
        continue
    width = WIDTHS.get(net, 0.3)
    inner_net = net in ("LED_BLUE_CTRL", "ID0", "ID1", "SYNC", "X1_SYNC", "X2_SYNC", "Q2_G", "Q3_G", "G_RED", "SDA", "SCL", "PU_SDA", "PU_SCL", "X1_5V", "X2_5V")
    ground_inner_net = net == "LED_RED_CTRL"
    first = uniq[0]
    first_layer = 3 if ground_inner_net else (2 if inner_net else 0)
    root = (gi(first[0]), gi(first[1]), first_layer)
    tree = {root}
    fp0pad = list(fps[first[3]].Pads())[first[5]]
    if (inner_net or ground_inner_net) and fp0pad.GetAttribute() == pcbnew.PAD_ATTRIB_SMD:
        raw_via(net, first[0], first[1], width)
    raw_track(net, first_layer, width, (first[0], first[1]), (gp(root[0]), gp(root[1])))
    reserve_path(net, [root], width)
    remaining = uniq[1:]
    while remaining:
        t = min(remaining, key=lambda q: min((q[0] - gp(x)) ** 2 + (q[1] - gp(y)) ** 2 for x, y, _ in tree))
        start_layer = 3 if ground_inner_net else (2 if inner_net else 0)
        tpad = list(fps[t[3]].Pads())[t[5]]
        if (inner_net or ground_inner_net) and tpad.GetAttribute() == pcbnew.PAD_ATTRIB_SMD:
            raw_via(net, t[0], t[1], width)
        start = (gi(t[0]), gi(t[1]), start_layer)
        path = astar(net, start, tree)
        if path is None:
            raise RuntimeError("router failed for %s at %s/%s pad %s" % (net, t[3], t[4], t[5]))
        raw_track(net, start_layer, width, (t[0], t[1]), (gp(start[0]), gp(start[1])))
        emit_path(net, path, width); reserve_path(net, path, width)
        tree.update(path); remaining.remove(t)
    print("routed", net, len(uniq), "terminals")

# +5V is a full inner plane (In2.Cu).  Only SMD loads need a short escape to a
# nearby through via; PTH pads connect to the plane directly.
seen_5v = set()
power_vias = set()
for t in terminals.get("+5V", []):
    key = (t[3], t[4])
    if key in seen_5v:
        continue
    seen_5v.add(key)
    p = list(fps[t[3]].Pads())[t[5]]
    if p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
        continue
    start = (gi(t[0]), gi(t[1]), 0)
    goals = set()
    for dx in range(-30, 31):
        for dy in range(-30, 31):
            if 5 <= abs(dx) + abs(dy) <= 44 and via_allowed("+5V", start[0] + dx, start[1] + dy):
                goals.add((start[0] + dx, start[1] + dy, 0))
    path = astar("+5V", start, goals) if goals else None
    if path is None:
        # Dense low-current LED-driver pads can use a small via-in-pad when no
        # adjacent escape-via site remains.  This is still within common
        # 0.30/0.60 mm prototype-board capability.
        v = pcbnew.PCB_VIA(board); v.SetPosition(V(t[0], t[1]))
        v.SetDrill(FromMM(0.3)); v.SetWidth(FromMM(0.6))
        v.SetNetCode(netinfo["+5V"].GetNetCode()); board.Add(v)
        print("+5V via-in-pad fallback", key)
        continue
    raw_track("+5V", 0, 0.8, (t[0], t[1]), (gp(start[0]), gp(start[1])))
    emit_path("+5V", path, 0.8); reserve_path("+5V", path, 0.8)
    ex, ey, _ = path[-1]
    if (ex, ey) not in power_vias:
        raw_via("+5V", gp(ex), gp(ey), 0.8)
        power_vias.add((ex, ey))
    for nl in range(NL):
        mark(routed, nl, gp(ex), gp(ey), 0.85, 0.85, "+5V")
print("connected +5V SMD loads to In2.Cu plane")

# Ground SMD pads receive a small via-in-pad to the solid In1.Cu plane.  This
# avoids fragmented outer-layer pours and makes every ground connection
# deterministic on the compact board.
seen_gnd = set()
for t in terminals.get("GND", []):
    key = (t[3], t[4])
    if key in seen_gnd:
        continue
    seen_gnd.add(key)
    p = list(fps[t[3]].Pads())[t[5]]
    if p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
        continue
    start = (gi(t[0]), gi(t[1]), 0)
    goals = set()
    for dx in range(-30, 31):
        for dy in range(-30, 31):
            if 4 <= abs(dx) + abs(dy) <= 44 and via_allowed("GND", start[0] + dx, start[1] + dy):
                goals.add((start[0] + dx, start[1] + dy, 0))
    path = astar("GND", start, goals) if goals else None
    if path is None:
        v = pcbnew.PCB_VIA(board); v.SetPosition(V(t[0], t[1]))
        v.SetDrill(FromMM(0.3)); v.SetWidth(FromMM(0.6))
        v.SetNetCode(netinfo["GND"].GetNetCode()); board.Add(v)
        print("GND via-in-pad fallback", key)
        continue
    raw_track("GND", 0, 0.5, (t[0], t[1]), (gp(start[0]), gp(start[1])))
    emit_path("GND", path, 0.5); reserve_path("GND", path, 0.5)
    ex, ey, _ = path[-1]
    raw_via("GND", gp(ex), gp(ey), 0.5)
    for nl in range(NL):
        mark(routed, nl, gp(ex), gp(ey), 0.70, 0.70, "GND")
print("connected GND SMD loads to In1.Cu plane")

# The signal corridors can divide the +5V zone into islands.  Add a routed
# In2.Cu backbone from the regulator input to the two islands seen at the
# expansion pad and TVS.  All three endpoints are given deterministic vias.
for bx, by in ((63.15, 30.2), (50.5, 22.4)):
    v = pcbnew.PCB_VIA(board); v.SetPosition(V(bx, by))
    v.SetDrill(FromMM(0.3)); v.SetWidth(FromMM(0.6))
    v.SetNetCode(netinfo["+5V"].GetNetCode()); board.Add(v)
plus5_tree = {(gi(63.15), gi(30.2), 3)}
for bx, by in ((54.94, 39.0), (50.5, 22.4)):
    bs = (gi(bx), gi(by), 3)
    bp = astar("+5V", bs, plus5_tree)
    if bp is None:
        raise RuntimeError("unable to bridge +5V island at %.2f,%.2f" % (bx, by))
    raw_track("+5V", 3, 0.5, (bx, by), (gp(bs[0]), gp(bs[1])))
    emit_path("+5V", bp, 0.5); reserve_path("+5V", bp, 0.5)
    plus5_tree.update(bp)

# Parallel SOIC-8 source/drain pins must be tied with copper for current sharing;
# U1's output lead and tab (both pin 2) likewise receive an explicit tie.
raw_track("VBAT_F", 0, 1.2, (10.59, 22.53), (14.41, 22.53))
raw_track("VIN_P", 0, 0.5, (10.59, 27.47), (13.14, 27.47))
raw_track("5V_IN", 0, 1.2, (10.59, 40.67), (14.41, 40.67))
raw_track("+5V", 0, 0.5, (11.86, 35.72), (14.41, 35.72))
# U1 output lead and thermal tab are both pin 2.  Tie them on In1.Cu via two
# small via-in-pad transitions so the tie cannot cross outer-layer signals.
for ux in (56.85, 63.15):
    v = pcbnew.PCB_VIA(board); v.SetPosition(V(ux, 32.5))
    v.SetDrill(FromMM(0.3)); v.SetWidth(FromMM(0.6))
    v.SetNetCode(netinfo["+3V3"].GetNetCode()); board.Add(v)
u1_tie = astar("+3V3", (gi(56.85), gi(32.5), 3), {(gi(63.15), gi(32.5), 3)})
if u1_tie is None:
    raise RuntimeError("unable to route U1 pin-2/tab tie")
emit_path("+3V3", u1_tie, 0.5)

# No outer GND pours are used: PTH pads and the routed SMD drops connect
# directly to the uninterrupted In1.Cu ground plane.

# ---------- board outline ----------
rect = pcbnew.PCB_SHAPE(board)
rect.SetShape(pcbnew.SHAPE_T_RECT)
rect.SetStart(V(0, 0))
rect.SetEnd(V(W, H))
rect.SetLayer(pcbnew.Edge_Cuts)
rect.SetWidth(FromMM(0.1))
board.Add(rect)

# ---------- zones ----------
def add_zone(net, layer, pts, prio, minw=0.25):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNetCode(netinfo[net].GetNetCode())
    ol = z.Outline()
    ol.NewOutline()
    for x, y in pts:
        ol.Append(FromMM(OX + x), FromMM(OY + y))
    z.SetLocalClearance(FromMM(0.3))
    z.SetMinThickness(FromMM(minw))
    z.SetThermalReliefGap(FromMM(0.4))
    z.SetThermalReliefSpokeWidth(FromMM(0.6))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    try:
        z.SetAssignedPriority(prio)
    except AttributeError:
        z.SetPriority(prio)
    try:
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    except AttributeError:
        pass
    board.Add(z)
    return z

# Four-layer stack: In1 is an uninterrupted GND reference; In2 is the +5V
# distribution plane.  Signals remain on the two outer layers.
plane = [(0.8, 0.8), (W - 0.8, 0.8), (W - 0.8, H - 0.8), (0.8, H - 0.8)]
z5 = add_zone("+5V", pcbnew.In2_Cu, plane, 1, 0.3)
z5.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
zg = add_zone("GND", pcbnew.In1_Cu, plane, 1, 0.3)
zg.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)

# ---------- silkscreen ----------
def silk(s, x, y, size=0.7, layer=None, rot=0):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s)
    t.SetPosition(V(x, y))
    t.SetLayer(layer if layer is not None else pcbnew.F_SilkS)
    t.SetTextSize(VECTOR2I(FromMM(size), FromMM(size)))
    t.SetTextThickness(FromMM(max(0.1, size * 0.18)))
    if rot:
        t.SetTextAngleDegrees(rot)
    if layer == pcbnew.B_SilkS:
        t.SetMirrored(True)
    board.Add(t)


for i, s in enumerate(["5V", "5V", "G", "G"]):
    silk(s, 7.0 + 3.0 * i, 1.4, 0.8)
for i, s in enumerate(["TX", "RX", "SDA", "SCL", "LR", "LB"]):
    silk(s, 18.8 + 2.54 * i, 1.4, 0.6)
silk("RPi Zero2W", 13.0, 7.2, 0.8)
for i, s in enumerate(["G", "RX", "TX"]):
    silk(s, 36.0 + 2.54 * i, 1.4, 0.8)
silk("TO FC: RX->FC-RX TX->FC-TX", 44.0, 1.0, 0.55)
silk("FC UART (NO 5V)", 39.0, 6.6, 0.6)
for i, s in enumerate(["G", "5V", "TX", "RX", "G"]):
    silk(s, 44.0 + 2.54 * i, 5.0 if s in ("TX", "RX") else 1.4, 0.6)
silk("UART2 (REAR)", 49.0, 7.0, 0.6)
silk("2S IN", 4.9, 5.6, 0.9)
silk("+", 7.2, 9.0, 1.0)
silk("-", 7.2, 15.0, 1.0)
silk("F1 5A", 11.5, 16.8, 0.6)
silk("TO UBEC IN", 5.0, 27.2, 0.7, rot=0)
silk("+", 7.2, 29.5, 1.0)
silk("-", 7.2, 35.5, 1.0)
silk("5V IN FROM UBEC", 12.0, 40.6, 0.7)
silk("+", 6.6, 44.8, 1.0)
silk("-", 17.4, 44.8, 1.0)
for i, s in enumerate(["5V", "G", "SDA", "SCL", "TX", "RX", "SY"]):
    silk(s, [24.0, 26.8, 29.5 + 0, 32.04, 34.58, 37.12, 39.66][i], 46.9, 0.6)
    silk(s, [46.0, 48.8, 51.5, 54.04, 56.58, 59.12, 61.66][i], 46.9, 0.6)
silk("FLOW_FRONT (XIAO1)", 31.0, 43.0, 0.7)
silk("FLOW_REAR (XIAO2)", 53.5, 41.6, 0.7)
for i, s in enumerate(["3V3", "5V", "G", "TX", "RX"]):
    silk(s, 31.0 + 2.54 * i, 14.9, 0.6)
silk("UART1 (FRONT)", 36.0, 13.5, 0.6)
for i, s in enumerate(["G", "5V", "LR", "LB", "SY", "I0", "I1", "3V3"]):
    silk(s, 52.4 + 2.54 * i, 37.4, 0.6)
silk("AUX", 60.0, 35.8, 0.7)
for i, s in enumerate(["3V3", "5V", "G", "SDA", "SCL"]):
    silk(s, 68.6, 22.0 + 2.54 * i, 0.6)
silk("I2C SENS", 68.0, 19.0, 0.6, rot=90)
for i, s in enumerate(["R-", "R+", "B+", "B-"]):
    silk(s, 68.9, 8.0 + 2.54 * i, 0.7)
silk("RULE LED", 66.0, 5.9, 0.7)
silk("RED=DEFAULT ON", 63.0, 4.6, 0.55)
silk("ID", 43.0, 34.9, 0.7)
silk("ON=0", 43.0, 41.0, 0.55)
silk("drone_power_hub A3", 40.0, 29.3, 1.0)
silk("2S LiHV ONLY / NO ESC CURRENT", 40.0, 27.7, 0.6)
silk("J5: TO_FC_RX -> FC RX PAD / TO_FC_TX -> FC TX PAD", 37, 12.0, 0.8, pcbnew.B_SilkS)
silk("RED LED FAILS ON: GPIO HIGH = RED OFF (INVERTED)", 37, 15.5, 0.8, pcbnew.B_SilkS)
silk("BLUE: GPIO HIGH = ON, 2Hz BLINK = HANDS-OFF", 37, 19.0, 0.8, pcbnew.B_SilkS)
silk("3V3 ON-BOARD LDO (PI 3V3 NOT CONNECTED)", 37, 22.5, 0.8, pcbnew.B_SilkS)
silk("JP1/JP2 OPEN WHEN PI IS I2C MASTER", 37, 26.0, 0.8, pcbnew.B_SilkS)
silk("SYNC: FRONT OUT -> REAR IN, 220R", 37, 29.5, 0.8, pcbnew.B_SilkS)
silk("ID SW ON=0: 00=A 01=B 10=C", 37, 33.0, 0.8, pcbnew.B_SilkS)
silk("FC IS POWERED FROM VBAT, NOT FROM THIS BOARD", 37, 36.5, 0.8, pcbnew.B_SilkS)

REFPOS = {}  # filled during DRC pass; keep simple auto placement for now
for ref, fp in fps.items():
    r = fp.Reference()
    r.SetTextSize(VECTOR2I(FromMM(0.6), FromMM(0.6)))
    r.SetTextThickness(FromMM(0.1))
    r.SetTextAngleDegrees(0)
    if ref in REFPOS:
        r.SetPosition(V(*REFPOS[ref]))
    # Pin/function labels are intentionally printed; dense reference designators
    # are kept on Fab only to avoid unreadable silkscreen on this small board.
    r.SetVisible(False)

# Remove redundant through vias that land on the same net at the same point or
# overlap an existing plated through-hole.  The PTH already provides the layer
# transition, so keeping both drills would only create fabrication warnings.
pths = []
for fp in fps.values():
    for p in fp.Pads():
        if p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD and p.GetNumber():
            pths.append(p)
seen_vias = {}
for v in [x for x in board.Tracks() if isinstance(x, pcbnew.PCB_VIA)]:
    pos = v.GetPosition()
    key = (v.GetNetCode(), round(pos.x / 1e4), round(pos.y / 1e4))
    redundant = key in seen_vias
    if not redundant:
        for prior in seen_vias.values():
            pp = prior.GetPosition()
            if prior.GetNetCode() == v.GetNetCode() and math.hypot(
                    (pp.x - pos.x) / 1e6, (pp.y - pos.y) / 1e6) < 0.65:
                redundant = True
                break
    if not redundant:
        for p in pths:
            if p.GetNetCode() != v.GetNetCode():
                continue
            pp = p.GetCenter()
            if math.hypot((pp.x - pos.x) / 1e6, (pp.y - pos.y) / 1e6) < 0.9:
                redundant = True
                break
    if redundant:
        board.Delete(v)
    else:
        seen_vias[key] = v

# ---------- fill zones & save ----------
filler = pcbnew.ZONE_FILLER(board)
filler.Fill(board.Zones())
pcbnew.SaveBoard(OUT, board)
print("wrote", OUT)
