#!/usr/bin/env python3
"""Generate the pictorial placement maps used by ASSEMBLY_GUIDE.html.

The maps are intentionally generated from KiCad's position export instead of
hand-drawn coordinates.  Re-run the KiCad position export first if the PCB
layout changes.
"""

from __future__ import annotations

import csv
import html
from pathlib import Path


ROOT = Path(__file__).resolve().parent
POSITION_FILE = ROOT / "assembly_positions.csv"
OUTPUT_DIR = ROOT / "assembly_assets"

# Orthographic board bounds in render_a3_top.png.
IMAGE_W = 1768
IMAGE_H = 1176
BOARD_LEFT = 305
BOARD_RIGHT = 1461
BOARD_TOP = 213
BOARD_BOTTOM = 962
PCB_X0 = 100.0
PCB_X1 = 174.0
PCB_Y0 = 80.0
PCB_Y1 = 128.0


def load_positions() -> dict[str, dict[str, str | float]]:
    positions: dict[str, dict[str, str | float]] = {}
    with POSITION_FILE.open(newline="", encoding="utf-8-sig") as source:
        for row in csv.DictReader(source):
            positions[row["Ref"]] = {
                "ref": row["Ref"],
                "value": row["Val"],
                "package": row["Package"],
                "x": float(row["PosX"]),
                # KiCad's CSV Y coordinate is negative in this export.
                "y": abs(float(row["PosY"])),
                "rotation": float(row["Rot"]),
                "side": row["Side"],
            }
    return positions


def image_xy(x_mm: float, y_mm: float) -> tuple[float, float]:
    x = BOARD_LEFT + (x_mm - PCB_X0) / (PCB_X1 - PCB_X0) * (
        BOARD_RIGHT - BOARD_LEFT
    )
    y = BOARD_TOP + (y_mm - PCB_Y0) / (PCB_Y1 - PCB_Y0) * (
        BOARD_BOTTOM - BOARD_TOP
    )
    return x, y


def radius_for(package: str) -> int:
    if package.startswith("CP_Radial"):
        return 62
    if package.startswith("SW_DIP"):
        return 70
    if package.startswith("Fuse_"):
        return 58
    if package == "AO4407A_SO8_GSD":
        return 48
    if package.startswith("SOT-223"):
        return 52
    if package == "D_SMA":
        return 42
    if package == "LED_D3.0mm":
        return 34
    if package == "SOT-23":
        return 30
    return 25


def marker(
    item: dict[str, str | float],
    color: str,
    note: str = "",
) -> str:
    x, y = image_xy(float(item["x"]), float(item["y"]))
    r = radius_for(str(item["package"]))
    label = str(item["ref"])
    if note:
        label += f"  {note}"
    box_w = max(66, 15 * len(label) + 20)
    box_x = min(max(x - box_w / 2, 8), IMAGE_W - box_w - 8)
    box_y = max(8, y - r - 44)
    return f"""
  <g class="part-marker">
    <circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{color}"
            fill-opacity="0.13" stroke="{color}" stroke-width="8"/>
    <line x1="{x:.1f}" y1="{box_y + 32:.1f}" x2="{x:.1f}" y2="{y - r:.1f}"
          stroke="{color}" stroke-width="5"/>
    <rect x="{box_x:.1f}" y="{box_y:.1f}" width="{box_w:.1f}" height="34"
          rx="12" fill="#102133" stroke="{color}" stroke-width="3"/>
    <text x="{box_x + box_w / 2:.1f}" y="{box_y + 24:.1f}"
          text-anchor="middle">{html.escape(label)}</text>
  </g>"""


def write_map(
    filename: str,
    title: str,
    refs: list[str],
    colors: dict[str, str] | None = None,
    notes: dict[str, str] | None = None,
) -> None:
    positions = load_positions()
    colors = colors or {}
    notes = notes or {}
    missing = [ref for ref in refs if ref not in positions]
    if missing:
        raise SystemExit(f"Missing position(s) for {filename}: {', '.join(missing)}")
    markers = "\n".join(
        marker(positions[ref], colors.get(ref, "#ff9d00"), notes.get(ref, ""))
        for ref in refs
    )
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg"
     xmlns:xlink="http://www.w3.org/1999/xlink"
     viewBox="0 0 {IMAGE_W} {IMAGE_H}" role="img"
     aria-label="{html.escape(title)}">
  <title>{html.escape(title)}</title>
  <style>
    .part-marker text {{
      fill: white;
      font: 700 22px "Noto Sans JP", "Yu Gothic", sans-serif;
    }}
  </style>
  <image x="0" y="0" width="{IMAGE_W}" height="{IMAGE_H}"
         href="../render_a3_top.png" xlink:href="../render_a3_top.png"/>
  <rect x="304" y="212" width="1158" height="751" rx="8"
        fill="none" stroke="#ffffff" stroke-opacity="0.55" stroke-width="3"/>
  {markers}
</svg>
"""
    (OUTPUT_DIR / filename).write_text(svg, encoding="utf-8")


def main() -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)

    mlcc = ["C2", "C4", "C5", "C6", "C7", "C8"]
    write_map(
        "step_01_mlcc.svg",
        "STEP 1: 10uF 0805 ceramic capacitors",
        mlcc,
        notes={ref: "10u" for ref in mlcc},
    )

    resistor_groups = {
        "R11": ("#f72585", "0R"),
        "R12": ("#f72585", "0R"),
        "R7": ("#ff7b00", "100R"),
        "R8": ("#ff7b00", "100R"),
        "R5": ("#ffd60a", "220R"),
        "R6": ("#ffd60a", "220R"),
        "R1": ("#2ec4b6", "1k"),
        "R3": ("#38b000", "4k7"),
        "R4": ("#38b000", "4k7"),
        "R13": ("#4361ee", "10k"),
        "R14": ("#4361ee", "10k"),
        "R15": ("#4361ee", "10k"),
        "R9": ("#9b5de5", "100k"),
        "R10": ("#9b5de5", "100k"),
        "R16": ("#9b5de5", "100k"),
        "R17": ("#9b5de5", "100k"),
    }
    write_map(
        "step_02_resistors.svg",
        "STEP 2: 0805 resistors by value",
        list(resistor_groups),
        colors={ref: data[0] for ref, data in resistor_groups.items()},
        notes={ref: data[1] for ref, data in resistor_groups.items()},
    )

    write_map(
        "step_03_sot23.svg",
        "STEP 3: AO3400A SOT-23 MOSFETs",
        ["Q1", "Q2", "Q3"],
        colors={ref: "#00b4d8" for ref in ("Q1", "Q2", "Q3")},
        notes={ref: "AO3400A" for ref in ("Q1", "Q2", "Q3")},
    )

    write_map(
        "step_04_power_ics.svg",
        "STEP 4: AO4407A and AZ1117 power devices",
        ["Q4", "Q5", "U1"],
        colors={"Q4": "#ff006e", "Q5": "#ff006e", "U1": "#3a86ff"},
        notes={"Q4": "dot ↗", "Q5": "dot ↙", "U1": "pin1 ↘"},
    )

    write_map(
        "step_05_diodes.svg",
        "STEP 5: SMA diodes and their cathode bands",
        ["D2", "D3", "D4", "D5"],
        colors={ref: "#ffbe0b" for ref in ("D2", "D3", "D4", "D5")},
        notes={
            "D2": "←",
            "D3": "→",
            "D4": "→",
            "D5": "←",
        },
    )

    write_map(
        "step_06_through_hole.svg",
        "STEP 6: Through-hole components",
        ["F1", "LED1", "C1", "C3", "SW1"],
        colors={
            "F1": "#fb8500",
            "LED1": "#ef233c",
            "C1": "#219ebc",
            "C3": "#219ebc",
            "SW1": "#8338ec",
        },
        notes={
            "F1": "5A",
            "LED1": "−□ / +○",
            "C1": "+←",
            "C3": "+←",
            "SW1": "1↖",
        },
    )

    all_refs = [
        "C1",
        "C2",
        "C3",
        "C4",
        "C5",
        "C6",
        "C7",
        "C8",
        "D2",
        "D3",
        "D4",
        "D5",
        "F1",
        "LED1",
        "Q1",
        "Q2",
        "Q3",
        "Q4",
        "Q5",
        "R1",
        "R3",
        "R4",
        "R5",
        "R6",
        "R7",
        "R8",
        "R9",
        "R10",
        "R11",
        "R12",
        "R13",
        "R14",
        "R15",
        "R16",
        "R17",
        "SW1",
        "U1",
    ]
    write_map(
        "all_parts.svg",
        "Rev A3 complete placement reference",
        all_refs,
        colors={ref: "#00e5ff" for ref in all_refs},
    )
    print(f"Wrote assembly maps to {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
