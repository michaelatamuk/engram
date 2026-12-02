"""Bea — the Engram bee — and the hex cell mark.

Family rules (see brand notes):
  * shares the JiuwenSwarm bee DNA: yellow fill, black outline, big eye,
    round-tipped antennae, translucent wings
  * differs by role: profile view, seated, no glasses, holding one comb cell
"""
import math
import pathlib

OUT = pathlib.Path(__file__).parent

INK = "#1A1A1A"
CREAM = "#F7F5EF"
AMBER = "#E0A33E"
YELLOW_HI = "#FFD75E"
YELLOW_LO = "#F0A61C"


def hexa(cx, cy, r, rot=-90):
    pts = []
    for i in range(6):
        a = math.radians(60 * i + rot)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return "M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y in pts) + " Z"


def defs(gid):
    return f"""
  <defs>
    <radialGradient id="body{gid}" cx="38%" cy="30%" r="78%">
      <stop offset="0%" stop-color="#FFE58F"/>
      <stop offset="45%" stop-color="{YELLOW_HI}"/>
      <stop offset="100%" stop-color="{YELLOW_LO}"/>
    </radialGradient>
    <radialGradient id="core{gid}" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#FFE3A6" stop-opacity="1"/>
      <stop offset="45%" stop-color="{AMBER}" stop-opacity="0.85"/>
      <stop offset="100%" stop-color="{AMBER}" stop-opacity="0"/>
    </radialGradient>
    <clipPath id="abd{gid}">
      <ellipse cx="646" cy="662" rx="212" ry="176" transform="rotate(-18 646 662)"/>
    </clipPath>
  </defs>"""


def bea():
    g = "B"
    body = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024" width="1024" height="1024">
{defs(g)}
  <rect width="1024" height="1024" fill="{CREAM}"/>
  <ellipse cx="600" cy="898" rx="286" ry="28" fill="{INK}" opacity="0.09"/>

  <!-- far wing, behind the body -->
  <g stroke="{INK}" stroke-width="10">
    <ellipse cx="806" cy="432" rx="132" ry="52" transform="rotate(-18 806 432)"
             fill="#EDEAFF" fill-opacity="0.55"/>
    <ellipse cx="706" cy="366" rx="172" ry="66" transform="rotate(-27 706 366)"
             fill="#EDEAFF" fill-opacity="0.72"/>
  </g>

  <!-- legs, tucked, behind the abdomen -->
  <g stroke="{INK}" stroke-width="24" stroke-linecap="round" fill="none">
    <path d="M 552 792 C 536 838 538 862 552 886"/>
    <path d="M 668 806 C 662 848 668 866 684 888"/>
  </g>

  <!-- abdomen -->
  <ellipse cx="646" cy="662" rx="212" ry="176" transform="rotate(-18 646 662)"
           fill="url(#body{g})" stroke="{INK}" stroke-width="13"/>
  <g clip-path="url(#abd{g})" stroke="{INK}" stroke-width="52" stroke-linecap="butt">
    <line x1="453" y1="409" x2="639" y2="979"/>
    <line x1="653" y1="345" x2="839" y2="915"/>
    <line x1="753" y1="281" x2="939" y2="851"/>
  </g>
  <ellipse cx="646" cy="662" rx="212" ry="176" transform="rotate(-18 646 662)"
           fill="none" stroke="{INK}" stroke-width="13"/>
  <ellipse cx="560" cy="600" rx="70" ry="42" transform="rotate(-18 560 600)"
           fill="#FFFFFF" opacity="0.28"/>

  <!-- head -->
  <circle cx="406" cy="506" r="137" fill="url(#body{g})"
          stroke="{INK}" stroke-width="13"/>
  <ellipse cx="472" cy="452" rx="46" ry="30" transform="rotate(-24 472 452)"
           fill="#FFFFFF" opacity="0.34"/>

  <!-- antennae -->
  <g stroke="{INK}" stroke-width="12" fill="none" stroke-linecap="round">
    <path d="M 372 390 C 352 322 318 284 292 268"/>
    <path d="M 424 372 C 424 316 404 280 388 258"/>
  </g>
  <circle cx="292" cy="268" r="17" fill="{INK}"/>
  <circle cx="388" cy="258" r="14" fill="{INK}"/>

  <!-- eye (profile) -->
  <ellipse cx="352" cy="488" rx="45" ry="51" fill="#FFFFFF" stroke="{INK}" stroke-width="9"/>
  <circle cx="342" cy="496" r="25" fill="{INK}"/>
  <circle cx="333" cy="484" r="9" fill="#FFFFFF"/>

  <!-- smile -->
  <path d="M 322 578 Q 358 604 396 584" fill="none" stroke="{INK}"
        stroke-width="11" stroke-linecap="round"/>

  <!-- forelegs holding the cell -->
  <g stroke="{INK}" stroke-width="24" stroke-linecap="round" fill="none">
    <path d="M 486 638 C 432 654 386 670 356 684"/>
  </g>

  <!-- the one comb cell -->
  <circle cx="268" cy="700" r="124" fill="url(#core{g})"/>
  <path d="{hexa(268, 700, 98)}" fill="{CREAM}" stroke="{INK}"
        stroke-width="13" stroke-linejoin="round"/>
  <path d="{hexa(268, 700, 47)}" fill="{AMBER}" opacity="0.92"/>
  <g stroke="{INK}" stroke-width="22" stroke-linecap="round" fill="none">
    <path d="M 356 684 C 334 692 326 710 344 726"/>
  </g>
</svg>
"""
    return body


def mark():
    g = "M"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">
{defs(g)}
  <rect width="512" height="512" rx="112" fill="{CREAM}"/>
  <path d="{hexa(256, 256, 168)}" fill="{CREAM}" stroke="{INK}"
        stroke-width="26" stroke-linejoin="round"/>
  <circle cx="256" cy="256" r="118" fill="url(#core{g})"/>
  <path d="{hexa(256, 256, 84)}" fill="{AMBER}"/>
</svg>
"""


(OUT / "bea.svg").write_text(bea(), encoding="utf-8")
(OUT / "mark-hex.svg").write_text(mark(), encoding="utf-8")
print("wrote bea.svg, mark-hex.svg")
