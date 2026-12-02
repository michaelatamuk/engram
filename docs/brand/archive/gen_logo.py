"""Generate the Engram / Ammon identity as SVG.

Geometry: logarithmic (equiangular) spiral, growth 3.0x per whorl,
drawn as a filled band = outer spiral + reversed inner spiral.
"""
import math
import pathlib

OUT = pathlib.Path(__file__).parent

INK = "#1A1A1A"
PAPER = "#F2EDE4"
AMBER = "#E0A33E"

GROWTH = 3.0
B = math.log(GROWTH) / (2 * math.pi)


def shell_path(cx, cy, rmax, turns, ratio, phase, steps=900):
    th_max = turns * 2 * math.pi
    outer, inner = [], []
    for i in range(steps + 1):
        th = th_max * i / steps
        r = rmax * math.exp(B * (th - th_max))
        a = th + phase
        outer.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        inner.append((cx + r * ratio * math.cos(a), cy + r * ratio * math.sin(a)))
    pts = outer + inner[::-1]
    return "M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y in pts) + " Z"


def septa(cx, cy, rmax, turns, ratio, phase, count=7):
    th_max = turns * 2 * math.pi
    th_from = th_max - 2 * math.pi
    out = []
    for j in range(count):
        th = th_from + (th_max - th_from) * (j + 0.6) / count
        r = rmax * math.exp(B * (th - th_max))
        a = th + phase
        r0, r1 = r * (ratio + 0.04), r * 0.97
        out.append(
            f"M {cx + r0 * math.cos(a):.1f},{cy + r0 * math.sin(a):.1f} "
            f"L {cx + r1 * math.cos(a):.1f},{cy + r1 * math.sin(a):.1f}"
        )
    return " ".join(out)


# ---------------------------------------------------------------- mark
def mark():
    cx, cy, rmax = 256, 256, 186
    shell = shell_path(cx, cy, rmax, 2.45, 0.55, 0.0)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">
  <defs>
    <radialGradient id="core" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#FFD98A" stop-opacity="0.95"/>
      <stop offset="35%" stop-color="{AMBER}" stop-opacity="0.75"/>
      <stop offset="100%" stop-color="{AMBER}" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <rect width="512" height="512" rx="112" fill="{PAPER}"/>
  <path d="{shell}" fill="{INK}" stroke="{INK}" stroke-width="10"
        stroke-linejoin="round"/>
  <circle cx="{cx}" cy="{cy}" r="58" fill="url(#core)"/>
  <circle cx="{cx}" cy="{cy}" r="17" fill="{AMBER}"/>
</svg>
"""


# ------------------------------------------------------------- mascot
def mascot():
    scx, scy, srmax = 606, 430, 286
    th_max = 2.45 * 2 * math.pi
    phase = 2.30 - th_max          # aperture points down-left
    shell = shell_path(scx, scy, srmax, 2.45, 0.55, phase)
    sep = septa(scx, scy, srmax, 2.45, 0.55, phase, count=8)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024" width="1024" height="1024">
  <defs>
    <radialGradient id="core" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#FFDFA0" stop-opacity="1"/>
      <stop offset="40%" stop-color="{AMBER}" stop-opacity="0.80"/>
      <stop offset="100%" stop-color="{AMBER}" stop-opacity="0"/>
    </radialGradient>
  </defs>

  <rect width="1024" height="1024" fill="{PAPER}"/>
  <ellipse cx="512" cy="902" rx="300" ry="26" fill="{INK}" opacity="0.07"/>

  <!-- shell -->
  <path d="{shell}" fill="{PAPER}" stroke="{INK}" stroke-width="11"
        stroke-linejoin="round"/>
  <path d="{sep}" fill="none" stroke="{INK}" stroke-width="7"
        stroke-linecap="round" opacity="0.55"/>
  <circle cx="{scx}" cy="{scy}" r="86" fill="url(#core)"/>
  <circle cx="{scx}" cy="{scy}" r="20" fill="{AMBER}"/>

  <!-- body, emerging from the aperture -->
  <path d="M 300,760
           C 285,640 355,560 455,566
           C 545,572 585,640 578,720
           C 570,806 500,852 420,846
           C 350,841 310,810 300,760 Z"
        fill="{PAPER}" stroke="{INK}" stroke-width="11" stroke-linejoin="round"/>

  <!-- tentacles: black casing + cream fill = outlined tube -->
  <g fill="none" stroke-linecap="round">
    <path d="M 372,700 C 300,690 236,616 214,548" stroke="{INK}" stroke-width="46"/>
    <path d="M 372,700 C 300,690 236,616 214,548" stroke="{PAPER}" stroke-width="26"/>
    <path d="M 352,796 C 276,812 214,790 168,752" stroke="{INK}" stroke-width="40"/>
    <path d="M 352,796 C 276,812 214,790 168,752" stroke="{PAPER}" stroke-width="22"/>
  </g>

  <!-- note card in the raised tentacle -->
  <g transform="translate(150 470) rotate(-14)">
    <rect x="0" y="0" width="150" height="104" rx="10"
          fill="{PAPER}" stroke="{INK}" stroke-width="9"/>
    <line x1="22" y1="34" x2="120" y2="34" stroke="{AMBER}" stroke-width="9" stroke-linecap="round"/>
    <line x1="22" y1="60" x2="128" y2="60" stroke="{INK}" stroke-width="6" stroke-linecap="round" opacity="0.45"/>
    <line x1="22" y1="80" x2="96" y2="80" stroke="{INK}" stroke-width="6" stroke-linecap="round" opacity="0.45"/>
  </g>

  <!-- eye -->
  <circle cx="470" cy="668" r="34" fill="{INK}"/>
  <circle cx="482" cy="656" r="10" fill="{PAPER}"/>
</svg>
"""


(OUT / "mark-spiral.svg").write_text(mark(), encoding="utf-8")
(OUT / "mascot-ammon.svg").write_text(mascot(), encoding="utf-8")
print("wrote:", OUT / "mark-spiral.svg")
print("wrote:", OUT / "mascot-ammon.svg")
