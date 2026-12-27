"""Multi-theme 3D animated SVG studio renderer for mahdi2372 profile."""

from __future__ import annotations

import html
import random
import xml.etree.ElementTree as ET
from pathlib import Path


def iso(cx: float, cy: float, x: float, y: float, z: float) -> tuple[float, float]:
    return round(cx + (x - y) * 0.8660254, 2), round(cy + (x + y) * 0.5 - z, 2)


def pts(plist: list[tuple[float, float]]) -> str:
    return " ".join(f"{x},{y}" for x, y in plist)


def iso_box(cx: float, cy: float, x0: float, x1: float, y0: float, y1: float, z0: float, z1: float):
    top = [iso(cx, cy, x0, y0, z1), iso(cx, cy, x1, y0, z1),
           iso(cx, cy, x1, y1, z1), iso(cx, cy, x0, y1, z1)]
    left = [iso(cx, cy, x0, y1, z1), iso(cx, cy, x1, y1, z1),
            iso(cx, cy, x1, y1, z0), iso(cx, cy, x0, y1, z0)]
    right = [iso(cx, cy, x1, y0, z1), iso(cx, cy, x1, y1, z1),
             iso(cx, cy, x1, y1, z0), iso(cx, cy, x1, y0, z0)]
    b0 = iso(cx, cy, x0, y0, z0)
    bx = iso(cx, cy, x1, y0, z0)
    by = iso(cx, cy, x0, y1, z0)
    bz = iso(cx, cy, x0, y0, z1)
    return top, left, right, [(b0, bx), (b0, by), (b0, bz)]


def render_backdrop(theme: dict, w: int, h: int, seed_salt: int = 0, include_meteors: bool = False) -> str:
    """Render theme-specific ambient backdrop (universe starfield/nebula, synthwave, eclipse, scanlines, etc.)."""
    mode = theme["backdrop"]
    out = []

    if mode == "universe":
        rng = random.Random(2372 + seed_salt)
        # Drifting deep-space nebulae
        out.append(
            f'<ellipse cx="{int(w*0.76)}" cy="{int(h*0.42)}" rx="{int(w*0.28)}" ry="{int(h*0.55)}" '
            f'fill="{theme["accent2"]}" fill-opacity="0.14">'
            f'<animate attributeName="cx" values="{int(w*0.76)};{int(w*0.71)};{int(w*0.76)}" keyTimes="0;0.5;1" dur="14s" repeatCount="indefinite"/>'
            f'</ellipse>'
        )
        out.append(
            f'<ellipse cx="{int(w*0.22)}" cy="{int(h*0.78)}" rx="{int(w*0.32)}" ry="{int(h*0.52)}" '
            f'fill="{theme["accent"]}" fill-opacity="0.11">'
            f'<animate attributeName="cy" values="{int(h*0.78)};{int(h*0.64)};{int(h*0.78)}" keyTimes="0;0.5;1" dur="16s" repeatCount="indefinite"/>'
            f'</ellipse>'
        )
        # Deterministic multi-layer twinkling starfield
        n_stars = max(24, int((w * h) / 4800))
        star_colors = ["#FFFFFF", "#BAE6FD", "#E9D5FF", "#FDE68A", "#94A3B8"]
        for i in range(n_stars):
            sx = round(rng.uniform(16, w - 16), 1)
            sy = round(rng.uniform(12, h - 12), 1)
            sr = round(rng.choice([0.7, 0.9, 1.1, 1.4, 1.8]), 2)
            col = rng.choice(star_colors)
            op = round(rng.uniform(0.3, 0.95), 2)
            if i % 3 == 0:
                dur = round(rng.uniform(2.6, 5.4), 1)
                beg = round(rng.uniform(0, 4.0), 1)
                lo = round(op * 0.25, 2)
                out.append(
                    f'<circle cx="{sx}" cy="{sy}" r="{sr}" fill="{col}" opacity="{op}">'
                    f'<animate attributeName="opacity" values="{lo};{op};{lo}" keyTimes="0;0.5;1" dur="{dur}s" begin="{beg}s" repeatCount="indefinite"/>'
                    f'</circle>'
                )
            else:
                out.append(f'<circle cx="{sx}" cy="{sy}" r="{sr}" fill="{col}" opacity="{op}"/>')
        # 4-point sparkle stars
        for j in range(max(2, int(h / 70))):
            kx = round(rng.uniform(40, w - 40), 1)
            ky = round(rng.uniform(22, h - 22), 1)
            ks = rng.choice([3.5, 4.5, 5.5])
            kc = rng.choice([theme["highlight"], theme["accent"], "#FFFFFF"])
            dur = round(rng.uniform(3.2, 6.0), 1)
            out.append(
                f'<path d="M{kx} {ky-ks} L{kx+1.2} {ky-1.2} L{kx+ks} {ky} L{kx+1.2} {ky+1.2} '
                f'L{kx} {ky+ks} L{kx-1.2} {ky+1.2} L{kx-ks} {ky} L{kx-1.2} {ky-1.2} Z" fill="{kc}" opacity="0.8">'
                f'<animate attributeName="opacity" values="0.2;0.95;0.2" keyTimes="0;0.5;1" dur="{dur}s" begin="{j*1.1:.1f}s" repeatCount="indefinite"/>'
                f'</path>'
            )
        # Shooting meteors on hero
        if include_meteors:
            out.append(
                f'<g opacity="0">'
                f'<line x1="0" y1="0" x2="68" y2="22" stroke="#FFFFFF" stroke-width="1.6" stroke-linecap="round"/>'
                f'<circle cx="68" cy="22" r="2.2" fill="{theme["highlight"]}"/>'
                f'<animateTransform attributeName="transform" type="translate" values="120,18;460,128;460,128" keyTimes="0;0.22;1" dur="7.5s" repeatCount="indefinite"/>'
                f'<animate attributeName="opacity" values="0;0.9;0;0" keyTimes="0;0.08;0.22;1" dur="7.5s" repeatCount="indefinite"/>'
                f'</g>'
            )
            out.append(
                f'<g opacity="0">'
                f'<line x1="0" y1="0" x2="54" y2="18" stroke="{theme["accent"]}" stroke-width="1.4" stroke-linecap="round"/>'
                f'<circle cx="54" cy="18" r="2" fill="#FFFFFF"/>'
                f'<animateTransform attributeName="transform" type="translate" values="490,12;790,108;790,108" keyTimes="0;0.18;1" dur="9.2s" begin="3.4s" repeatCount="indefinite"/>'
                f'<animate attributeName="opacity" values="0;0.85;0;0" keyTimes="0;0.07;0.18;1" dur="9.2s" begin="3.4s" repeatCount="indefinite"/>'
                f'</g>'
            )

    elif mode == "synthwave":
        # Perspective neon floor grid + glow
        for x_end in range(0, w + 160, 64):
            out.append(f'<line x1="{w//2}" y1="{int(h*0.32)}" x2="{x_end - 80}" y2="{h}" stroke="{theme["accent2"]}" stroke-opacity="0.14" stroke-width="1"/>')
        for frac in (0.55, 0.68, 0.80, 0.91):
            y = int(h * frac)
            out.append(f'<line x1="0" y1="{y}" x2="{w}" y2="{y}" stroke="{theme["accent"]}" stroke-opacity="0.12" stroke-width="1"/>')
        out.append(f'<ellipse cx="{int(w*0.78)}" cy="{int(h*0.45)}" rx="210" ry="130" fill="{theme["accent2"]}" fill-opacity="0.14"/>')

    elif mode == "ember":
        rng = random.Random(909 + seed_salt)
        out.append(f'<circle cx="{int(w*0.78)}" cy="{int(h*0.5)}" r="{int(h*0.85)}" fill="{theme["accent"]}" fill-opacity="0.12"/>')
        for i in range(18):
            ex = round(rng.uniform(30, w - 30), 1)
            ey = round(rng.uniform(20, h - 20), 1)
            dur = round(rng.uniform(3.0, 6.0), 1)
            out.append(
                f'<circle cx="{ex}" cy="{ey}" r="1.4" fill="{theme["highlight"]}" opacity="0.5">'
                f'<animate attributeName="cy" values="{ey};{ey-18};{ey}" keyTimes="0;0.5;1" dur="{dur}s" repeatCount="indefinite"/>'
                f'<animate attributeName="opacity" values="0.1;0.75;0.1" keyTimes="0;0.5;1" dur="{dur}s" repeatCount="indefinite"/>'
                f'</circle>'
            )

    elif mode == "scanlines":
        for y in range(6, h, 8):
            out.append(f'<line x1="0" y1="{y}" x2="{w}" y2="{y}" stroke="{theme["accent"]}" stroke-opacity="0.045" stroke-width="1"/>')
        out.append(
            f'<rect x="0" y="0" width="{w}" height="18" fill="{theme["accent"]}" fill-opacity="0.07">'
            f'<animate attributeName="y" values="-18;{h+18}" dur="5.5s" repeatCount="indefinite"/>'
            f'</rect>'
        )

    else:
        # Clean radial soft ambient glow (frost / grid)
        out.append(f'<circle cx="{int(w*0.82)}" cy="{int(h*0.32)}" r="{int(h*0.8)}" fill="{theme["accent"]}" fill-opacity="0.10"/>')
        out.append(f'<circle cx="{int(w*0.18)}" cy="{int(h*0.85)}" r="{int(h*0.7)}" fill="{theme["accent2"]}" fill-opacity="0.08"/>')

    return "\n    ".join(out)


def render_hero_centerpiece(theme: dict) -> str:
    motif = theme["hero_motif"]
    cx, cy = 726, 140

    if motif == "planet":
        # Mini 3D Solar System right inside Hero! (Glowing Sun + 4 Orbiting Planets + Ringed Saturn)
        mini_planets = [
            ("Mercury", 34, 10, 2.8, "#CBD5E1", "4.2s", "-1.1s"),
            ("Earth", 54, 15, 4.4, "#38BDF8", "7.4s", "-3.2s"),
            ("Mars", 74, 21, 3.6, "#FB7185", "10.8s", "-5.8s"),
        ]
        back_arcs = []
        front_arcs = []
        bodies = []
        for pname, rx, ry, pr, pcol, dur, beg in mini_planets:
            back_arcs.append(f'<path d="M -{rx} 0 A {rx} {ry} 0 0 1 {rx} 0" stroke="{pcol}" stroke-opacity="0.24" stroke-width="1"/>')
            front_arcs.append(f'<path d="M {rx} 0 A {rx} {ry} 0 0 1 -{rx} 0" stroke="{pcol}" stroke-opacity="0.48" stroke-width="1.1"/>')
            bodies.append(
                f'<circle r="{pr}" fill="{pcol}" filter="url(#glowSoft)">'
                f'<animateMotion path="M {rx} 0 A {rx} {ry} 0 0 1 -{rx} 0 A {rx} {ry} 0 0 1 {rx} 0 Z" dur="{dur}" begin="{beg}" repeatCount="indefinite"/>'
                f'<animate attributeName="opacity" values="1;1;0.45;0.45;1" keyTimes="0;0.48;0.52;0.98;1" dur="{dur}" begin="{beg}" repeatCount="indefinite"/>'
                f'</circle>'
            )
        # Outer Ringed Saturn orbit
        sat_rx, sat_ry = 98, 28
        back_arcs.append(f'<path d="M -{sat_rx} 0 A {sat_rx} {sat_ry} 0 0 1 {sat_rx} 0" stroke="{theme["highlight"]}" stroke-opacity="0.25" stroke-width="1.1"/>')
        front_arcs.append(f'<path d="M {sat_rx} 0 A {sat_rx} {sat_ry} 0 0 1 -{sat_rx} 0" stroke="{theme["highlight"]}" stroke-opacity="0.52" stroke-width="1.2"/>')
        sat_body = (
            f'<g>'
            f'<animateMotion path="M {sat_rx} 0 A {sat_rx} {sat_ry} 0 0 1 -{sat_rx} 0 A {sat_rx} {sat_ry} 0 0 1 {sat_rx} 0 Z" dur="15.5s" begin="-6.0s" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="1;1;0.55;0.55;1" keyTimes="0;0.48;0.52;0.98;1" dur="15.5s" begin="-6.0s" repeatCount="indefinite"/>'
            f'<ellipse rx="12" ry="3.3" transform="rotate(-18)" stroke="{theme["highlight"]}" stroke-width="1.4" fill="none"/>'
            f'<circle r="5.8" fill="{theme["highlight"]}" stroke="#F59E0B" stroke-width="0.8"/>'
            f'</g>'
        )
        return f'''
  <g transform="translate({cx} {cy})">
    <circle r="76" fill="url(#planetAura)"/>
    <g transform="rotate(-14)">
      {"".join(back_arcs)}
      <circle r="22" fill="url(#sunGrad)" filter="url(#glowSoft)">
        <animate attributeName="r" values="21;23;21" keyTimes="0;0.5;1" dur="3.8s" repeatCount="indefinite"/>
      </circle>
      <circle r="15" fill="#FFFBEB" opacity="0.9"/>
      {"".join(front_arcs)}
      {"".join(bodies)}
      {sat_body}
    </g>
  </g>'''

    if motif == "prism":
        # Synthwave Sunset Orb + Holographic 3D Floating Prism
        return f'''
  <g transform="translate({cx} {cy})">
    <circle r="68" fill="url(#planetAura)"/>
    <circle r="56" fill="url(#coreTop)" opacity="0.25"/>
    <line x1="-54" y1="8" x2="54" y2="8" stroke="{theme['bg1']}" stroke-width="3"/>
    <line x1="-49" y1="20" x2="49" y2="20" stroke="{theme['bg1']}" stroke-width="4"/>
    <line x1="-40" y1="32" x2="40" y2="32" stroke="{theme['bg1']}" stroke-width="5"/>
  </g>
  <g>
    <animateTransform attributeName="transform" type="translate" values="0,-6;0,6;0,-6" keyTimes="0;0.5;1" dur="4.8s" repeatCount="indefinite" calcMode="spline" keySplines="0.45 0 0.55 1;0.45 0 0.55 1"/>
    <polygon points="{cx},{cy-62} {cx-54},{cy+26} {cx},{cy+44}" fill="{theme['accent2']}" fill-opacity="0.42" stroke="{theme['accent2']}" stroke-width="1.5"/>
    <polygon points="{cx},{cy-62} {cx+54},{cy+26} {cx},{cy+44}" fill="{theme['accent']}" fill-opacity="0.32" stroke="{theme['accent']}" stroke-width="1.5"/>
    <polygon points="{cx-54},{cy+26} {cx},{cy+44} {cx+54},{cy+26} {cx},{cy+10}" fill="{theme['highlight']}" fill-opacity="0.22" stroke="{theme['highlight']}" stroke-width="1.2"/>
  </g>'''

    if motif == "eclipse":
        # Total Solar Eclipse Corona + Molten Orbit
        return f'''
  <g transform="translate({cx} {cy})">
    <circle r="72" fill="{theme['accent']}" fill-opacity="0.18" filter="url(#glowSoft)">
      <animate attributeName="r" values="68;78;68" keyTimes="0;0.5;1" dur="4.2s" repeatCount="indefinite"/>
    </circle>
    <circle r="53" fill="none" stroke="{theme['highlight']}" stroke-width="2.5" filter="url(#glowSoft)"/>
    <circle r="50" fill="{theme['bg0']}" stroke="{theme['accent2']}" stroke-width="1.5"/>
    <g>
      <animateTransform attributeName="transform" type="rotate" from="0" to="360" dur="16s" repeatCount="indefinite"/>
      <circle cx="78" cy="0" r="4" fill="{theme['highlight']}" filter="url(#glowSoft)"/>
      <circle cx="-78" cy="0" r="3" fill="{theme['accent']}" filter="url(#glowSoft)"/>
    </g>
    <ellipse rx="96" ry="26" transform="rotate(-18)" stroke="{theme['accent']}" stroke-opacity="0.55" stroke-width="1.3"/>
  </g>'''

    # Default: 3D Isometric Glass Cube + Inner Glowing Core
    otop, oleft, oright, oback = iso_box(cx, cy, -40, 40, -40, 40, -40, 40)
    itop, ileft, iright, _ = iso_box(cx, cy, -18, 18, -18, 18, -18, 18)
    btop, bleft, bright, _ = iso_box(cx, cy, -52, 52, -52, 52, -61, -56)
    back_wire = "\n    ".join(
        f'<line x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}" stroke="{theme["accent"]}" stroke-opacity="0.28" stroke-width="1" stroke-dasharray="3 3"/>'
        for a, b in oback
    )
    return f'''
  <g opacity="0.92">
    <polygon points="{pts(btop)}" fill="{theme['card']}" stroke="{theme['border']}" stroke-width="1.2"/>
    <polygon points="{pts(bleft)}" fill="{theme['bg0']}" stroke="{theme['border']}" stroke-width="1"/>
    <polygon points="{pts(bright)}" fill="{theme['bg0']}" stroke="{theme['border']}" stroke-width="1"/>
    <ellipse cx="{cx}" cy="196" rx="32" ry="12" fill="#000000" opacity="{0.16 if theme.get('is_light') else 0.65}">
      <animate attributeName="rx" values="30;38;30" keyTimes="0;0.5;1" dur="5.2s" repeatCount="indefinite" calcMode="spline" keySplines="0.45 0 0.55 1;0.45 0 0.55 1"/>
    </ellipse>
  </g>
  <g transform="translate({cx} 136) rotate(-18)">
    <path d="M -102 0 A 102 33 0 0 1 102 0" stroke="{theme['accent']}" stroke-opacity="0.34" stroke-width="1.5" stroke-dasharray="4 4"/>
  </g>
  <g>
    <animateTransform attributeName="transform" type="translate" values="0,-7;0,6;0,-7" keyTimes="0;0.5;1" dur="5.2s" repeatCount="indefinite" calcMode="spline" keySplines="0.45 0 0.55 1;0.45 0 0.55 1"/>
    {back_wire}
    <g filter="url(#glowSoft)">
      <animateTransform attributeName="transform" type="translate" values="0,3;0,-4;0,3" keyTimes="0;0.5;1" dur="3.8s" repeatCount="indefinite" calcMode="spline" keySplines="0.45 0 0.55 1;0.45 0 0.55 1"/>
      <polygon points="{pts(ileft)}" fill="{theme['bevel2']}" stroke="{theme['accent2']}" stroke-width="0.9"/>
      <polygon points="{pts(iright)}" fill="{theme['bevel1']}" stroke="{theme['accent']}" stroke-width="0.9"/>
      <polygon points="{pts(itop)}" fill="url(#coreTop)" stroke="{theme['highlight']}" stroke-width="1"/>
    </g>
    <polygon points="{pts(oleft)}" fill="{theme['accent2']}" fill-opacity="0.24" stroke="{theme['accent2']}" stroke-opacity="0.7" stroke-width="1.3"/>
    <polygon points="{pts(oright)}" fill="{theme['accent']}" fill-opacity="0.18" stroke="{theme['accent']}" stroke-opacity="0.68" stroke-width="1.3"/>
    <polygon points="{pts(otop)}" fill="{theme['highlight']}" fill-opacity="0.22" stroke="{theme['highlight']}" stroke-opacity="0.88" stroke-width="1.4"/>
  </g>
  <g transform="translate({cx} 136) rotate(-18)">
    <path d="M 102 0 A 102 33 0 0 1 -102 0" stroke="{theme['accent']}" stroke-opacity="0.78" stroke-width="1.6"/>
    <circle r="4" fill="{theme['highlight']}" filter="url(#glowSoft)">
      <animateMotion path="M -102 0 A 102 33 0 0 1 102 0 A 102 33 0 0 1 -102 0 Z" dur="6.8s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0.3;0.3;1;1;0.3" keyTimes="0;0.47;0.52;0.97;1" dur="6.8s" repeatCount="indefinite"/>
    </circle>
  </g>'''


def render_hero(theme: dict) -> str:
    esc = html.escape
    cx, cy = 726, 140
    backdrop = render_backdrop(theme, 880, 276, seed_salt=1, include_meteors=True)
    centerpiece = render_hero_centerpiece(theme)
    return f'''<svg width="880" height="276" viewBox="0 0 880 276" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="hero-title hero-desc">
  <title id="hero-title">MD Mahdi Islam — {esc(theme['label'])} 3D Profile</title>
  <desc id="hero-desc">Animated {esc(theme['label'])} developer profile header for MD Mahdi Islam.</desc>
  <defs>
    <clipPath id="heroClip"><rect x="1" y="1" width="878" height="274" rx="18"/></clipPath>
    <clipPath id="planetClip"><circle cx="{cx}" cy="{cy}" r="47.5"/></clipPath>
    <linearGradient id="bgGrad" x1="0" y1="0" x2="880" y2="276" gradientUnits="userSpaceOnUse">
      <stop stop-color="{theme['bg0']}"/>
      <stop offset="0.52" stop-color="{theme['bg1']}"/>
      <stop offset="1" stop-color="{theme['bg2']}"/>
    </linearGradient>
    <linearGradient id="titleGrad" x1="42" y1="68" x2="480" y2="115" gradientUnits="userSpaceOnUse">
      <stop stop-color="{theme.get('title_start', '#FFFFFF')}"/>
      <stop offset="0.55" stop-color="{theme['text_main']}"/>
      <stop offset="1" stop-color="{theme['highlight']}"/>
    </linearGradient>
    <radialGradient id="sunGrad" cx="0.4" cy="0.4" r="0.65">
      <stop stop-color="#FFFBEB"/>
      <stop offset="0.45" stop-color="#FDE047"/>
      <stop offset="0.82" stop-color="#F97316"/>
      <stop offset="1" stop-color="#DC2626"/>
    </radialGradient>
    <linearGradient id="topRibbon" x1="0" y1="0" x2="880" y2="0" gradientUnits="userSpaceOnUse">
      <stop stop-color="{theme['accent']}"/>
      <stop offset="0.5" stop-color="{theme['accent2']}"/>
      <stop offset="1" stop-color="{theme['highlight']}"/>
    </linearGradient>
    <linearGradient id="shimmer" x1="-220" y1="0" x2="0" y2="0" gradientUnits="userSpaceOnUse">
      <stop stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="0.5" stop-color="#FFFFFF" stop-opacity="0.82"/>
      <stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/>
      <animate attributeName="x1" values="-220;900" dur="4.6s" repeatCount="indefinite"/>
      <animate attributeName="x2" values="0;1120" dur="4.6s" repeatCount="indefinite"/>
    </linearGradient>
    <linearGradient id="coreTop" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop stop-color="{theme['highlight']}"/>
      <stop offset="1" stop-color="{theme['accent']}"/>
    </linearGradient>
    <radialGradient id="planetBody" cx="0.34" cy="0.28" r="0.74">
      <stop stop-color="{theme['highlight']}"/>
      <stop offset="0.35" stop-color="{theme['accent']}"/>
      <stop offset="0.72" stop-color="{theme['accent2']}"/>
      <stop offset="1" stop-color="{theme['bg0']}"/>
    </radialGradient>
    <radialGradient id="planetAura" cx="0.5" cy="0.5" r="0.5">
      <stop stop-color="{theme['accent2']}" stop-opacity="0.32"/>
      <stop offset="1" stop-color="{theme['accent2']}" stop-opacity="0"/>
    </radialGradient>
    <pattern id="bgGrid" width="32" height="32" patternUnits="userSpaceOnUse">
      <path d="M32 0H0V32" stroke="{theme['accent']}" stroke-opacity="0.045"/>
    </pattern>
    <filter id="glowSoft" x="-50%" y="-50%" width="200%" height="200%">
      <feGaussianBlur stdDeviation="4.5" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  </defs>

  <g clip-path="url(#heroClip)">
    <rect width="880" height="276" fill="url(#bgGrad)"/>
    <rect width="880" height="276" fill="url(#bgGrid)"/>
    {backdrop}
    <rect x="0" y="0" width="880" height="3" fill="url(#topRibbon)"/>
    <rect x="0" y="0" width="880" height="3" fill="url(#shimmer)"/>
  </g>
  <rect x="1" y="1" width="878" height="274" rx="18" stroke="{theme['border']}" stroke-width="1.5"/>

  <g font-family="Inter, Segoe UI, -apple-system, BlinkMacSystemFont, Arial, sans-serif">
    <circle cx="51" cy="48" r="5" fill="{theme['highlight']}"/>
    <circle cx="51" cy="48" r="5" fill="none" stroke="{theme['highlight']}" stroke-width="1.5">
      <animate attributeName="r" values="5;14" dur="2.4s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0.85;0" dur="2.4s" repeatCount="indefinite"/>
    </circle>
    <text x="68" y="53" fill="{theme['text_sub']}" font-size="13.5" font-weight="700" letter-spacing="2">DHAKA, BANGLADESH&#160;&#160;•&#160;&#160;OPEN TO COLLABORATION</text>

    <text x="44" y="110" fill="url(#titleGrad)" font-size="44" font-weight="800" letter-spacing="-1">MD MAHDI ISLAM</text>
    <text x="44" y="147" fill="{theme['text_sub']}" font-size="20" font-weight="500">Full-Spectrum Developer &amp; Digital Designer</text>

    <g font-size="13.5" font-weight="600" text-anchor="middle">
      <g>
        <rect x="44" y="173" width="124" height="35" rx="9" fill="{theme['card']}" fill-opacity="0.9" stroke="{theme['accent']}" stroke-opacity="0.65"/>
        <line x1="56" y1="173.5" x2="156" y2="173.5" stroke="{theme['highlight']}" stroke-opacity="0.55" stroke-width="1"/>
        <text x="106" y="195.5" fill="{theme['text_main']}">Systems &amp; CLI</text>
      </g>
      <g>
        <rect x="180" y="173" width="126" height="35" rx="9" fill="{theme['card']}" fill-opacity="0.9" stroke="{theme['accent2']}" stroke-opacity="0.65"/>
        <line x1="192" y1="173.5" x2="294" y2="173.5" stroke="#FFFFFF" stroke-opacity="0.5" stroke-width="1"/>
        <text x="243" y="195.5" fill="{theme['text_main']}">Web &amp; 3D UI</text>
      </g>
      <g>
        <rect x="318" y="173" width="132" height="35" rx="9" fill="{theme['card']}" fill-opacity="0.9" stroke="{theme['accent3']}" stroke-opacity="0.65"/>
        <line x1="330" y1="173.5" x2="438" y2="173.5" stroke="{theme['accent']}" stroke-opacity="0.55" stroke-width="1"/>
        <text x="384" y="195.5" fill="{theme['text_main']}">Android &amp; Win</text>
      </g>
      <g>
        <rect x="462" y="173" width="136" height="35" rx="9" fill="{theme['card']}" fill-opacity="0.9" stroke="{theme['highlight']}" stroke-opacity="0.65"/>
        <line x1="474" y1="173.5" x2="586" y2="173.5" stroke="{theme['highlight']}" stroke-opacity="0.6" stroke-width="1"/>
        <text x="530" y="195.5" fill="{theme['text_main']}">Defensive Sec</text>
      </g>
    </g>

    <text x="44" y="239" fill="{theme['text_muted']}" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="12">{esc(theme['edition'])}&#160;&#160;//&#160;&#160;THEME: {esc(theme['label'])}</text>
  </g>

  {centerpiece}
</svg>
'''


def render_stickers(theme: dict) -> str:
    esc = html.escape
    backdrop = render_backdrop(theme, 880, 128, seed_salt=2)
    cols = [theme["accent"], theme["accent2"], theme["accent3"], theme["highlight"]]
    bevels = [theme["bevel1"], theme["bevel2"], theme["bevel3"], theme["bevel4"]]
    return f'''<svg width="880" height="128" viewBox="0 0 880 128" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="st-title st-desc">
  <title id="st-title">{esc(theme['label'])} Focus Stickers</title>
  <desc id="st-desc">Four animated 3D glass stickers highlighting 3D UI, Systems Engineering, Defensive Security, and CI/CD Automation.</desc>
  <defs>
    <clipPath id="stClip"><rect x="1" y="1" width="878" height="126" rx="16"/></clipPath>
    <clipPath id="c1"><rect x="21" y="38" width="202" height="72" rx="13"/></clipPath>
    <clipPath id="c2"><rect x="233" y="38" width="202" height="72" rx="13"/></clipPath>
    <clipPath id="c3"><rect x="445" y="38" width="202" height="72" rx="13"/></clipPath>
    <clipPath id="c4"><rect x="657" y="38" width="202" height="72" rx="13"/></clipPath>
    <linearGradient id="stBg" x1="0" y1="0" x2="880" y2="128" gradientUnits="userSpaceOnUse">
      <stop stop-color="{theme['bg0']}"/>
      <stop offset="0.5" stop-color="{theme['bg1']}"/>
      <stop offset="1" stop-color="{theme['bg2']}"/>
    </linearGradient>
    <pattern id="stGrid" width="32" height="32" patternUnits="userSpaceOnUse">
      <path d="M32 0H0V32" stroke="{theme['accent']}" stroke-opacity="0.045"/>
    </pattern>
    <linearGradient id="foil1" x1="-120" y1="0" x2="0" y2="72" gradientUnits="userSpaceOnUse">
      <stop stop-color="#FFFFFF" stop-opacity="0"/><stop offset="0.5" stop-color="{cols[0]}" stop-opacity="0.2"/><stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/>
      <animate attributeName="x1" values="-140;940" dur="5.5s" repeatCount="indefinite"/>
      <animate attributeName="x2" values="-20;1060" dur="5.5s" repeatCount="indefinite"/>
    </linearGradient>
    <linearGradient id="foil2" x1="-120" y1="0" x2="0" y2="72" gradientUnits="userSpaceOnUse">
      <stop stop-color="#FFFFFF" stop-opacity="0"/><stop offset="0.5" stop-color="{cols[1]}" stop-opacity="0.2"/><stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/>
      <animate attributeName="x1" values="-140;940" dur="5.5s" begin="0.8s" repeatCount="indefinite"/>
      <animate attributeName="x2" values="-20;1060" dur="5.5s" begin="0.8s" repeatCount="indefinite"/>
    </linearGradient>
    <linearGradient id="foil3" x1="-120" y1="0" x2="0" y2="72" gradientUnits="userSpaceOnUse">
      <stop stop-color="#FFFFFF" stop-opacity="0"/><stop offset="0.5" stop-color="{cols[2]}" stop-opacity="0.2"/><stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/>
      <animate attributeName="x1" values="-140;940" dur="5.5s" begin="1.6s" repeatCount="indefinite"/>
      <animate attributeName="x2" values="-20;1060" dur="5.5s" begin="1.6s" repeatCount="indefinite"/>
    </linearGradient>
    <linearGradient id="foil4" x1="-120" y1="0" x2="0" y2="72" gradientUnits="userSpaceOnUse">
      <stop stop-color="#FFFFFF" stop-opacity="0"/><stop offset="0.5" stop-color="{cols[3]}" stop-opacity="0.22"/><stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/>
      <animate attributeName="x1" values="-140;940" dur="5.5s" begin="2.4s" repeatCount="indefinite"/>
      <animate attributeName="x2" values="-20;1060" dur="5.5s" begin="2.4s" repeatCount="indefinite"/>
    </linearGradient>
  </defs>

  <g clip-path="url(#stClip)">
    <rect width="880" height="128" fill="url(#stBg)"/>
    <rect width="880" height="128" fill="url(#stGrid)"/>
    {backdrop}
  </g>
  <rect x="1" y="1" width="878" height="126" rx="16" stroke="{theme['border']}" stroke-width="1.5"/>

  <text x="23" y="25" fill="{theme['text_sub']}" font-family="Inter, Segoe UI, Arial, sans-serif" font-size="11.5" font-weight="800" letter-spacing="2.4">HOLOGRAPHIC FOCUS STICKERS</text>
  <text x="857" y="25" text-anchor="end" fill="{theme['text_muted']}" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11">{esc(theme['label'])}</text>

  <g font-family="Inter, Segoe UI, Arial, sans-serif">
    <g>
      <animateTransform attributeName="transform" type="translate" values="0,-1.8;0,1.8;0,-1.8" keyTimes="0;0.5;1" dur="4.8s" repeatCount="indefinite" calcMode="spline" keySplines="0.45 0 0.55 1;0.45 0 0.55 1"/>
      <rect x="24" y="42" width="202" height="72" rx="13" fill="{bevels[0]}" stroke="{cols[0]}" stroke-opacity="0.32"/>
      <rect x="21" y="38" width="202" height="72" rx="13" fill="{theme['card']}" stroke="{cols[0]}" stroke-opacity="0.78" stroke-width="1.3"/>
      <g clip-path="url(#c1)"><rect x="21" y="38" width="202" height="72" fill="url(#foil1)"/></g>
      <line x1="34" y1="39" x2="210" y2="39" stroke="{cols[0]}" stroke-opacity="0.78" stroke-width="1.2"/>
      <rect x="33" y="53" width="38" height="38" rx="10" fill="{bevels[0]}" stroke="{cols[0]}" stroke-opacity="0.65"/>
      <polygon points="52,61 63,67 52,73 41,67" fill="{theme['highlight']}"/>
      <polygon points="41,67 52,73 52,85 41,79" fill="{cols[0]}"/>
      <polygon points="63,67 52,73 52,85 63,79" fill="{bevels[0]}"/>
      <text x="81" y="68" fill="{theme['text_main']}" font-size="13.5" font-weight="800">3D &amp; MOTION UI</text>
      <text x="81" y="86" fill="{theme['text_muted']}" font-size="11.2">Isometric · Three.js</text>
      <circle cx="209" cy="51" r="3" fill="{cols[0]}"/>
    </g>

    <g>
      <animateTransform attributeName="transform" type="translate" values="0,-1.8;0,1.8;0,-1.8" keyTimes="0;0.5;1" dur="4.8s" begin="0.4s" repeatCount="indefinite" calcMode="spline" keySplines="0.45 0 0.55 1;0.45 0 0.55 1"/>
      <rect x="236" y="42" width="202" height="72" rx="13" fill="{bevels[1]}" stroke="{cols[1]}" stroke-opacity="0.32"/>
      <rect x="233" y="38" width="202" height="72" rx="13" fill="{theme['card']}" stroke="{cols[1]}" stroke-opacity="0.78" stroke-width="1.3"/>
      <g clip-path="url(#c2)"><rect x="233" y="38" width="202" height="72" fill="url(#foil2)"/></g>
      <line x1="246" y1="39" x2="422" y2="39" stroke="{cols[1]}" stroke-opacity="0.78" stroke-width="1.2"/>
      <rect x="245" y="53" width="38" height="38" rx="10" fill="{bevels[1]}" stroke="{cols[1]}" stroke-opacity="0.65"/>
      <path d="M256 66 L263 72 L256 78 M265 78 H273" stroke="{theme['text_main']}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
      <text x="293" y="68" fill="{theme['text_main']}" font-size="13.5" font-weight="800">SYSTEMS BUILD</text>
      <text x="293" y="86" fill="{theme['text_muted']}" font-size="11.2">Windows · Android · CLI</text>
      <circle cx="421" cy="51" r="3" fill="{cols[1]}"/>
    </g>

    <g>
      <animateTransform attributeName="transform" type="translate" values="0,-1.8;0,1.8;0,-1.8" keyTimes="0;0.5;1" dur="4.8s" begin="0.8s" repeatCount="indefinite" calcMode="spline" keySplines="0.45 0 0.55 1;0.45 0 0.55 1"/>
      <rect x="448" y="42" width="202" height="72" rx="13" fill="{bevels[2]}" stroke="{cols[2]}" stroke-opacity="0.32"/>
      <rect x="445" y="38" width="202" height="72" rx="13" fill="{theme['card']}" stroke="{cols[2]}" stroke-opacity="0.78" stroke-width="1.3"/>
      <g clip-path="url(#c3)"><rect x="445" y="38" width="202" height="72" fill="url(#foil3)"/></g>
      <line x1="458" y1="39" x2="634" y2="39" stroke="{cols[2]}" stroke-opacity="0.78" stroke-width="1.2"/>
      <rect x="457" y="53" width="38" height="38" rx="10" fill="{bevels[2]}" stroke="{cols[2]}" stroke-opacity="0.65"/>
      <path d="M476 61 L486 65 V72 C486 78 481 82 476 84 C471 82 466 78 466 72 V65 Z" fill="none" stroke="{cols[2]}" stroke-width="1.8" stroke-linejoin="round"/>
      <path d="M472 72 L475 75 L481 69" stroke="{theme['highlight']}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
      <text x="505" y="68" fill="{theme['text_main']}" font-size="13.5" font-weight="800">DEFENSIVE SEC</text>
      <text x="505" y="86" fill="{theme['text_muted']}" font-size="11.2">Forensics · Posture · PE</text>
      <circle cx="633" cy="51" r="3" fill="{cols[2]}"/>
    </g>

    <g>
      <animateTransform attributeName="transform" type="translate" values="0,-1.8;0,1.8;0,-1.8" keyTimes="0;0.5;1" dur="4.8s" begin="1.2s" repeatCount="indefinite" calcMode="spline" keySplines="0.45 0 0.55 1;0.45 0 0.55 1"/>
      <rect x="660" y="42" width="202" height="72" rx="13" fill="{bevels[3]}" stroke="{cols[3]}" stroke-opacity="0.34"/>
      <rect x="657" y="38" width="202" height="72" rx="13" fill="{theme['card']}" stroke="{cols[3]}" stroke-opacity="0.78" stroke-width="1.3"/>
      <g clip-path="url(#c4)"><rect x="657" y="38" width="202" height="72" fill="url(#foil4)"/></g>
      <line x1="670" y1="39" x2="846" y2="39" stroke="{cols[3]}" stroke-opacity="0.82" stroke-width="1.2"/>
      <rect x="669" y="53" width="38" height="38" rx="10" fill="{bevels[3]}" stroke="{cols[3]}" stroke-opacity="0.65"/>
      <path d="M688 61 L691 69 L699 72 L691 75 L688 83 L685 75 L677 72 L685 69 Z" fill="{cols[3]}"/>
      <text x="717" y="68" fill="{theme['text_main']}" font-size="13.5" font-weight="800">CI/CD SHIPPER</text>
      <text x="717" y="86" fill="{theme['text_muted']}" font-size="11.2">Signed · SHA-256 Builds</text>
      <circle cx="845" cy="51" r="3" fill="{cols[3]}"/>
    </g>
  </g>
</svg>
'''


def render_layers_3d(theme: dict) -> str:
    esc = html.escape
    cx, cy = 192, 152
    backdrop = render_backdrop(theme, 880, 268, seed_salt=3)
    layers = [
        {"z0": -38, "z1": -29, "stroke": theme["highlight"], "top": theme["highlight"], "left": theme["bevel4"], "right": theme["bg0"],
         "title": "01 · Systems &amp; Defensive Sec", "sub": "Windows Internals · PE Inspection · Forensics",
         "card_y": 202, "dur": "5.6s", "vals": "0,2;0,-2;0,2", "delay": "0.9s"},
        {"z0": -17, "z1": -8, "stroke": theme["accent3"], "top": theme["accent3"], "left": theme["bevel3"], "right": theme["bg0"],
         "title": "02 · Android &amp; Windows Apps", "sub": "Kotlin / Java · Jetpack Compose · C# / Rust",
         "card_y": 154, "dur": "5.6s", "vals": "0,3;0,-3;0,3", "delay": "0.6s"},
        {"z0": 4, "z1": 13, "stroke": theme["accent2"], "top": theme["accent2"], "left": theme["bevel2"], "right": theme["bg0"],
         "title": "03 · Automation &amp; CI/CD", "sub": "CLI Utilities · GitHub Actions · Checksums",
         "card_y": 106, "dur": "5.6s", "vals": "0,3;0,-3;0,3", "delay": "0.3s"},
        {"z0": 25, "z1": 34, "stroke": theme["accent"], "top": theme["accent"], "left": theme["bevel1"], "right": theme["bg0"],
         "title": "04 · Web, Motion &amp; 3D UI", "sub": "React · TypeScript · Three.js · Design Systems",
         "card_y": 58, "dur": "5.6s", "vals": "0,4;0,-4;0,4", "delay": "0s"},
    ]

    slabs_svg, cards_svg, connectors_svg = [], [], []
    for ly in layers:
        t, l, r, _ = iso_box(cx, cy, -54, 54, -54, 54, ly["z0"], ly["z1"])
        z_mid = (ly["z0"] + ly["z1"]) / 2.0
        rx, ry = iso(cx, cy, 54, -54, z_mid)
        card_cy = ly["card_y"] + 20

        slabs_svg.append(f'''
  <g>
    <animateTransform attributeName="transform" type="translate" values="{ly['vals']}" keyTimes="0;0.5;1" dur="{ly['dur']}" begin="{ly['delay']}" repeatCount="indefinite" calcMode="spline" keySplines="0.45 0 0.55 1;0.45 0 0.55 1"/>
    <polygon points="{pts(l)}" fill="{ly['left']}" fill-opacity="0.72" stroke="{ly['stroke']}" stroke-opacity="0.8" stroke-width="1.2"/>
    <polygon points="{pts(r)}" fill="{ly['right']}" fill-opacity="0.84" stroke="{ly['stroke']}" stroke-opacity="0.65" stroke-width="1.2"/>
    <polygon points="{pts(t)}" fill="{ly['top']}" fill-opacity="0.28" stroke="{ly['stroke']}" stroke-opacity="0.95" stroke-width="1.4"/>
  </g>''')

        cpath = f"M {round(rx+4,1)} {round(ry,1)} L 320 {round(ry,1)} L 338 {card_cy} L 356 {card_cy}"
        connectors_svg.append(f'''
  <path d="{cpath}" stroke="{ly['stroke']}" stroke-opacity="0.42" stroke-width="1.4" stroke-dasharray="3 3"/>
  <circle r="2.8" fill="{ly['stroke']}" filter="url(#lyGlow)">
    <animateMotion path="{cpath}" dur="3.4s" begin="{ly['delay']}" repeatCount="indefinite"/>
  </circle>''')

        cards_svg.append(f'''
  <g transform="translate(360 {ly['card_y']})">
    <rect width="486" height="40" rx="10" fill="{theme['card']}" fill-opacity="0.92" stroke="{ly['stroke']}" stroke-opacity="0.48" stroke-width="1.2">
      <animate attributeName="stroke-opacity" values="0.35;0.92;0.35" keyTimes="0;0.5;1" dur="4.8s" begin="{ly['delay']}" repeatCount="indefinite"/>
    </rect>
    <circle cx="18" cy="20" r="4.5" fill="{ly['stroke']}"/>
    <text x="34" y="18" fill="{theme['text_main']}" font-size="14" font-weight="700">{ly['title']}</text>
    <text x="34" y="33" fill="{theme['text_muted']}" font-size="12">{ly['sub']}</text>
  </g>''')

    return f'''<svg width="880" height="268" viewBox="0 0 880 268" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="ly-title ly-desc">
  <title id="ly-title">{esc(theme['label'])} 3D Isometric Focus Architecture</title>
  <desc id="ly-desc">Four floating 3D isometric engineering layers connected to domain focus cards.</desc>
  <defs>
    <clipPath id="lyClip"><rect x="1" y="1" width="878" height="266" rx="16"/></clipPath>
    <linearGradient id="lyBg" x1="0" y1="0" x2="880" y2="268" gradientUnits="userSpaceOnUse">
      <stop stop-color="{theme['bg0']}"/>
      <stop offset="0.55" stop-color="{theme['bg1']}"/>
      <stop offset="1" stop-color="{theme['bg2']}"/>
    </linearGradient>
    <pattern id="lyGrid" width="32" height="32" patternUnits="userSpaceOnUse">
      <path d="M32 0H0V32" stroke="{theme['accent']}" stroke-opacity="0.045"/>
    </pattern>
    <filter id="lyGlow" x="-60%" y="-60%" width="220%" height="220%">
      <feGaussianBlur stdDeviation="3" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  </defs>

  <g clip-path="url(#lyClip)">
    <rect width="880" height="268" fill="url(#lyBg)"/>
    <rect width="880" height="268" fill="url(#lyGrid)"/>
    {backdrop}
  </g>
  <rect x="1" y="1" width="878" height="266" rx="16" stroke="{theme['border']}" stroke-width="1.5"/>

  <text x="32" y="36" fill="{theme['text_sub']}" font-family="Inter, Segoe UI, Arial, sans-serif" font-size="14" font-weight="800" letter-spacing="2.5">ARCHITECTURE &amp; FOCUS LAYERS</text>

  <line x1="192" y1="74" x2="192" y2="236" stroke="{theme['accent']}" stroke-opacity="0.3" stroke-width="2" stroke-dasharray="4 4">
    <animate attributeName="stroke-dashoffset" values="16;0" dur="1.6s" repeatCount="indefinite"/>
  </line>

  {"".join(slabs_svg)}
  {"".join(connectors_svg)}
  <g font-family="Inter, Segoe UI, Arial, sans-serif">
    {"".join(cards_svg)}
  </g>
</svg>
'''


def render_workflow(theme: dict) -> str:
    esc = html.escape
    backdrop = render_backdrop(theme, 880, 188, seed_salt=4)
    steps = [
        {"x": 32, "color": theme["accent"], "bevel": theme["bevel1"], "num": "01 · ANALYZE", "title": "Define Scope", "sub": "Evidence first", "delay": "0s"},
        {"x": 242, "color": theme["accent2"], "bevel": theme["bevel2"], "num": "02 · DESIGN", "title": "Pick Stack", "sub": "Least privilege", "delay": "0.4s"},
        {"x": 452, "color": theme["accent3"], "bevel": theme["bevel3"], "num": "03 · BUILD", "title": "Ship Quality", "sub": "Tested &amp; clean", "delay": "0.8s"},
        {"x": 662, "color": theme["highlight"], "bevel": theme["bevel4"], "num": "04 · VERIFY", "title": "Document All", "sub": "Reproducible CI", "delay": "1.2s"},
    ]

    cards = []
    for s in steps:
        cards.append(f'''
  <g>
    <animateTransform attributeName="transform" type="translate" values="0,-2.5;0,2.5;0,-2.5" keyTimes="0;0.5;1" dur="5s" begin="{s['delay']}" repeatCount="indefinite" calcMode="spline" keySplines="0.45 0 0.55 1;0.45 0 0.55 1"/>
    <rect x="{s['x']+3}" y="64" width="186" height="94" rx="13" fill="{s['bevel']}" stroke="{s['color']}" stroke-opacity="0.32"/>
    <rect x="{s['x']}" y="58" width="186" height="94" rx="13" fill="{theme['card']}" fill-opacity="0.95" stroke="{s['color']}" stroke-opacity="0.72" stroke-width="1.3"/>
    <line x1="{s['x']+14}" y1="59" x2="{s['x']+172}" y2="59" stroke="{s['color']}" stroke-opacity="0.9" stroke-width="1.5"/>
    <text x="{s['x']+16}" y="86" fill="{s['color']}" font-size="12.5" font-weight="800" letter-spacing="1.5">{s['num']}</text>
    <text x="{s['x']+16}" y="113" fill="{theme['text_main']}" font-size="17" font-weight="700">{s['title']}</text>
    <text x="{s['x']+16}" y="136" fill="{theme['text_muted']}" font-size="13">{s['sub']}</text>
  </g>''')

    pulses = []
    for i, gx in enumerate([218, 428, 638]):
        path = f"M {gx+5} 105 L {gx+21} 105"
        pulses.append(f'''
  <path d="{path}" stroke="{theme['border']}" stroke-width="2" stroke-linecap="round"/>
  <path d="M {gx+16} 100 L {gx+21} 105 L {gx+16} 110" stroke="{theme['accent']}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
  <circle r="3.2" fill="{theme['highlight']}" filter="url(#wfGlow)">
    <animateMotion path="{path}" dur="1.8s" begin="{i*0.55:.2f}s" repeatCount="indefinite"/>
  </circle>''')

    return f'''<svg width="880" height="188" viewBox="0 0 880 188" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="wf-title wf-desc">
  <title id="wf-title">{esc(theme['label'])} 3D Engineering Workflow</title>
  <desc id="wf-desc">Four elevated 3D glass workflow stages: Analyze, Design, Build, and Verify.</desc>
  <defs>
    <clipPath id="wfClip"><rect x="1" y="1" width="878" height="186" rx="16"/></clipPath>
    <linearGradient id="wfBg" x1="0" y1="0" x2="880" y2="188" gradientUnits="userSpaceOnUse">
      <stop stop-color="{theme['bg0']}"/>
      <stop offset="0.5" stop-color="{theme['bg1']}"/>
      <stop offset="1" stop-color="{theme['bg2']}"/>
    </linearGradient>
    <pattern id="wfGrid" width="32" height="32" patternUnits="userSpaceOnUse">
      <path d="M32 0H0V32" stroke="{theme['accent']}" stroke-opacity="0.045"/>
    </pattern>
    <filter id="wfGlow" x="-80%" y="-80%" width="260%" height="260%">
      <feGaussianBlur stdDeviation="2.5" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  </defs>

  <g clip-path="url(#wfClip)">
    <rect width="880" height="188" fill="url(#wfBg)"/>
    <rect width="880" height="188" fill="url(#wfGrid)"/>
    {backdrop}
  </g>
  <rect x="1" y="1" width="878" height="186" rx="16" stroke="{theme['border']}" stroke-width="1.5"/>

  <text x="32" y="38" fill="{theme['text_sub']}" font-family="Inter, Segoe UI, Arial, sans-serif" font-size="14" font-weight="800" letter-spacing="2.5">ENGINEERING WORKFLOW</text>

  {"".join(pulses)}
  <g font-family="Inter, Segoe UI, Arial, sans-serif">
    {"".join(cards)}
  </g>
</svg>
'''


def render_footer(theme: dict) -> str:
    esc = html.escape
    backdrop = render_backdrop(theme, 880, 114, seed_salt=5)
    return f'''<svg width="880" height="114" viewBox="0 0 880 114" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="ft-title ft-desc">
  <title id="ft-title">MD Mahdi Islam {esc(theme['label'])} Footer</title>
  <desc id="ft-desc">Animated closing banner reading Design with clarity, ship responsibly.</desc>
  <defs>
    <clipPath id="ftClip"><rect x="1" y="1" width="878" height="112" rx="16"/></clipPath>
    <linearGradient id="ftBg" x1="0" y1="0" x2="880" y2="114" gradientUnits="userSpaceOnUse">
      <stop stop-color="{theme['bg0']}"/>
      <stop offset="0.5" stop-color="{theme['bg1']}"/>
      <stop offset="1" stop-color="{theme['bg0']}"/>
    </linearGradient>
    <linearGradient id="ftLine" x1="48" y1="42" x2="832" y2="42" gradientUnits="userSpaceOnUse">
      <stop stop-color="{theme['accent']}" stop-opacity="0"/>
      <stop offset="0.2" stop-color="{theme['accent']}"/>
      <stop offset="0.5" stop-color="{theme['accent2']}"/>
      <stop offset="0.8" stop-color="{theme['highlight']}"/>
      <stop offset="1" stop-color="{theme['highlight']}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="ftSweep" x1="-160" y1="0" x2="0" y2="0" gradientUnits="userSpaceOnUse">
      <stop stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="0.5" stop-color="{theme['highlight']}" stop-opacity="0.95"/>
      <stop offset="1" stop-color="{theme['accent']}" stop-opacity="0"/>
      <animate attributeName="x1" values="-160;880" dur="4.2s" repeatCount="indefinite"/>
      <animate attributeName="x2" values="0;1040" dur="4.2s" repeatCount="indefinite"/>
    </linearGradient>
    <pattern id="ftGrid" width="32" height="32" patternUnits="userSpaceOnUse">
      <path d="M32 0H0V32" stroke="{theme['accent']}" stroke-opacity="0.045"/>
    </pattern>
    <filter id="ftGlow" x="-80%" y="-80%" width="260%" height="260%">
      <feGaussianBlur stdDeviation="3.5" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  </defs>

  <g clip-path="url(#ftClip)">
    <rect width="880" height="114" fill="url(#ftBg)"/>
    <rect width="880" height="114" fill="url(#ftGrid)"/>
    {backdrop}
    <path d="M 440 42 L 160 114 M 440 42 L 300 114 M 440 42 L 580 114 M 440 42 L 720 114" stroke="{theme['accent']}" stroke-opacity="0.08" stroke-width="1"/>
  </g>
  <rect x="1" y="1" width="878" height="112" rx="16" stroke="{theme['border']}" stroke-width="1.5"/>

  <rect x="48" y="41" width="784" height="2" rx="1" fill="url(#ftLine)"/>
  <rect x="48" y="40.75" width="784" height="2.5" rx="1.25" fill="url(#ftSweep)"/>

  <g transform="translate(440 42)">
    <polygon points="0,-9 9,0 0,9 -9,0" fill="{theme['card']}" stroke="{theme['accent']}" stroke-width="1.6"/>
    <circle r="3.5" fill="{theme['highlight']}" filter="url(#ftGlow)">
      <animate attributeName="r" values="2.5;4.5;2.5" keyTimes="0;0.5;1" dur="2.6s" repeatCount="indefinite"/>
    </circle>
  </g>

  <text x="440" y="82" text-anchor="middle" fill="{theme['text_sub']}" font-family="Inter, Segoe UI, Arial, sans-serif" font-size="14" font-weight="600" letter-spacing="3">DESIGN WITH CLARITY&#160;&#160;•&#160;&#160;SHIP RESPONSIBLY</text>
</svg>
'''


def render_buttons(theme: dict) -> dict[str, str]:
    buttons = {
        "btn-portfolio.svg": {
            "w": 176,
            "stroke": theme["accent"],
            "label": "PORTFOLIO",
            "label_x": 42,
            "value": "LIVE",
            "val_bg": theme["accent"],
            "val_fg": theme["btn_fg"],
            "val_x": 124,
            "val_w": 52,
            "icon": f'<polygon points="20,9 27,21 13,21" fill="{theme["highlight"]}"/>',
        },
        "btn-repos.svg": {
            "w": 152,
            "stroke": theme["accent2"],
            "label": "GITHUB",
            "label_x": 40,
            "value": "REPOS",
            "val_bg": theme["bevel2"],
            "val_fg": theme["highlight"],
            "val_x": 96,
            "val_w": 56,
            "icon": f'<circle cx="20" cy="15" r="6" fill="none" stroke="{theme["accent2"]}" stroke-width="1.6"/><circle cx="20" cy="15" r="2" fill="{theme["highlight"]}"/>',
        },
        "btn-email.svg": {
            "w": 146,
            "stroke": theme["highlight"],
            "label": "EMAIL",
            "label_x": 40,
            "value": "HELLO",
            "val_bg": theme["highlight"],
            "val_fg": theme["btn_fg"],
            "val_x": 90,
            "val_w": 56,
            "icon": f'<rect x="13" y="10" width="14" height="10" rx="2" fill="none" stroke="{theme["highlight"]}" stroke-width="1.5"/><path d="M13 11 L20 16 L27 11" stroke="{theme["highlight"]}" stroke-width="1.4" fill="none"/>',
        },
        "btn-theme.svg": {
            "w": 160,
            "stroke": theme["accent3"],
            "label": "THEME",
            "label_x": 38,
            "value": "SWITCH",
            "val_bg": theme["accent2"],
            "val_fg": theme["btn_fg"],
            "val_x": 88,
            "val_w": 72,
            "icon": f'<circle cx="20" cy="15" r="5.5" fill="none" stroke="{theme["accent"]}" stroke-width="1.5"/><path d="M20 8 V11 M20 19 V22 M13 15 H16 M24 15 H27" stroke="{theme["highlight"]}" stroke-width="1.4" stroke-linecap="round"/>',
        },
    }
    rendered = {}
    for fname, b in buttons.items():
        w = b["w"]
        val_cx = b["val_x"] + b["val_w"] / 2
        svg = f'''<svg width="{w}" height="30" viewBox="0 0 {w} 30" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{b['label']} {b['value']}">
  <defs><clipPath id="clip"><rect x="0.5" y="0.5" width="{w-1}" height="29" rx="7"/></clipPath></defs>
  <g clip-path="url(#clip)">
    <rect width="{w}" height="30" fill="{theme['btn_bg']}"/>
    <rect x="{b['val_x']}" y="0" width="{b['val_w']}" height="30" fill="{b['val_bg']}"/>
  </g>
  <rect x="0.75" y="0.75" width="{w-1.5}" height="28.5" rx="7" stroke="{b['stroke']}" stroke-opacity="0.72" stroke-width="1.2"/>
  {b['icon']}
  <text x="{b['label_x']}" y="19" fill="{theme['text_main']}" font-family="Inter, Segoe UI, Arial, sans-serif" font-size="10.5" font-weight="700" letter-spacing="1.2">{b['label']}</text>
  <text x="{val_cx}" y="19" text-anchor="middle" fill="{b['val_fg']}" font-family="Inter, Segoe UI, Arial, sans-serif" font-size="10.5" font-weight="800" letter-spacing="1">{b['value']}</text>
</svg>
'''
        ET.fromstring(svg)
        rendered[fname] = svg
    return rendered


def render_solar_system(theme: dict) -> str:
    """Render full 8-planet 3D perspective animated Solar System observatory SVG."""
    esc = html.escape
    # Keep space observatory dark deep-cosmos inside frame even when theme is light frost
    space_bg0 = "#02010A" if theme.get("is_light") else theme["bg0"]
    space_bg1 = "#07061C" if theme.get("is_light") else theme["bg1"]
    space_bg2 = "#11092E" if theme.get("is_light") else theme["bg2"]
    space_text = "#F8FAFC" if theme.get("is_light") else theme["text_main"]
    space_muted = "#94A3B8" if theme.get("is_light") else theme["text_muted"]

    cx, cy = 440, 166
    rng = random.Random(4207)
    stars = []
    for i in range(56):
        sx = round(rng.uniform(14, 866), 1)
        sy = round(rng.uniform(14, 304), 1)
        sr = round(rng.choice([0.6, 0.8, 1.0, 1.3, 1.6]), 2)
        sc = rng.choice(["#FFFFFF", "#BAE6FD", "#FDE68A", "#E9D5FF", "#94A3B8"])
        op = round(rng.uniform(0.3, 0.9), 2)
        if i % 3 == 0:
            dur = round(rng.uniform(2.5, 5.5), 1)
            stars.append(
                f'<circle cx="{sx}" cy="{sy}" r="{sr}" fill="{sc}" opacity="{op}">'
                f'<animate attributeName="opacity" values="0.2;{op};0.2" keyTimes="0;0.5;1" dur="{dur}s" repeatCount="indefinite"/>'
                f'</circle>'
            )
        else:
            stars.append(f'<circle cx="{sx}" cy="{sy}" r="{sr}" fill="{sc}" opacity="{op}"/>')

    # 8 Planets: (name, rx, ry, radius, grad_or_color, ring_stroke, dur_s, begin_s, extra)
    planets = [
        ("Mercury", 48, 13, 2.8, "#A8A29E", "#64748B", 4.4, -1.2, None),
        ("Venus", 72, 20, 4.2, "#FDE68A", "#F59E0B", 6.8, -3.5, None),
        ("Earth", 104, 28, 5.3, "url(#earthGrad)", "#38BDF8", 10.2, -2.4, "earth_moon"),
        ("Mars", 136, 37, 4.0, "#EF4444", "#F87171", 14.0, -8.1, None),
        ("Jupiter", 210, 57, 10.4, "url(#jupGrad)", "#FB923C", 21.0, -5.2, None),
        ("Saturn", 274, 74, 8.2, "url(#satGrad)", "#FDE68A", 28.0, -16.4, "saturn_rings"),
        ("Uranus", 336, 91, 6.2, "#67E8F9", "#22D3EE", 36.0, -22.0, None),
        ("Neptune", 398, 108, 6.0, "#3B82F6", "#60A5FA", 44.0, -11.5, None),
    ]

    back_orbits, front_orbits, planet_nodes = [], [], []
    # Asteroid belt between Mars (136) and Jupiter (210): rx ~ 166..180
    for k in range(32):
        arx = round(rng.uniform(164, 182), 1)
        ary = round(arx * 0.27, 1)
        adur = round(rng.uniform(16.0, 19.5), 1)
        abeg = round(-rng.uniform(0, adur), 1)
        planet_nodes.append(
            f'<circle r="1.1" fill="#94A3B8" opacity="0.55">'
            f'<animateMotion path="M {arx} 0 A {arx} {ary} 0 0 1 -{arx} 0 A {arx} {ary} 0 0 1 {arx} 0 Z" dur="{adur}s" begin="{abeg}s" repeatCount="indefinite"/>'
            f'</circle>'
        )

    for pname, rx, ry, pr, pfill, rcol, dur, beg, extra in planets:
        back_orbits.append(f'<path d="M -{rx} 0 A {rx} {ry} 0 0 1 {rx} 0" stroke="{rcol}" stroke-opacity="0.22" stroke-width="1"/>')
        front_orbits.append(f'<path d="M {rx} 0 A {rx} {ry} 0 0 1 -{rx} 0" stroke="{rcol}" stroke-opacity="0.45" stroke-width="1.1"/>')
        motion = f'M {rx} 0 A {rx} {ry} 0 0 1 -{rx} 0 A {rx} {ry} 0 0 1 {rx} 0 Z'
        depth_op = f'<animate attributeName="opacity" values="1;1;0.58;0.58;1" keyTimes="0;0.48;0.52;0.98;1" dur="{dur}s" begin="{beg}s" repeatCount="indefinite"/>'

        if extra == "earth_moon":
            planet_nodes.append(
                f'<g>'
                f'<animateMotion path="{motion}" dur="{dur}s" begin="{beg}s" repeatCount="indefinite"/>'
                f'{depth_op}'
                f'<ellipse rx="11.5" ry="4.4" stroke="#94A3B8" stroke-opacity="0.32" stroke-width="0.6" fill="none"/>'
                f'<circle r="{pr}" fill="{pfill}" stroke="#BAE6FD" stroke-width="0.7"/>'
                f'<circle r="1.7" fill="#E2E8F0">'
                f'<animateMotion path="M 11.5 0 A 11.5 4.4 0 0 1 -11.5 0 A 11.5 4.4 0 0 1 11.5 0 Z" dur="2.2s" repeatCount="indefinite"/>'
                f'</circle>'
                f'</g>'
            )
        elif extra == "saturn_rings":
            planet_nodes.append(
                f'<g>'
                f'<animateMotion path="{motion}" dur="{dur}s" begin="{beg}s" repeatCount="indefinite"/>'
                f'{depth_op}'
                f'<g transform="rotate(-18)"><path d="M -17 0 A 17 4.6 0 0 1 17 0" stroke="#FDE68A" stroke-opacity="0.55" stroke-width="2.1" fill="none"/></g>'
                f'<circle r="{pr}" fill="{pfill}" stroke="#FEF08A" stroke-width="0.6"/>'
                f'<g transform="rotate(-18)"><path d="M 17 0 A 17 4.6 0 0 1 -17 0" stroke="#FEF08A" stroke-opacity="0.92" stroke-width="2.3" fill="none"/></g>'
                f'</g>'
            )
        else:
            planet_nodes.append(
                f'<circle r="{pr}" fill="{pfill}" stroke="#FFFFFF" stroke-opacity="0.25" stroke-width="0.5">'
                f'<animateMotion path="{motion}" dur="{dur}s" begin="{beg}s" repeatCount="indefinite"/>'
                f'{depth_op}'
                f'</circle>'
            )

    legend_items = [
        ("Mercury", "#A8A29E", 30),
        ("Venus", "#FDE68A", 104),
        ("Earth", "#38BDF8", 170),
        ("Mars", "#EF4444", 234),
        ("Jupiter", "#FB923C", 294),
        ("Saturn", "#FDE68A", 364),
        ("Uranus", "#67E8F9", 432),
        ("Neptune", "#3B82F6", 502),
    ]
    legend_svg = "".join(
        f'<circle cx="{lx}" cy="297" r="3.4" fill="{lc}"/><text x="{lx+8}" y="301" fill="{space_muted}" font-size="11">{ln}</text>'
        for ln, lc, lx in legend_items
    )

    return f'''<svg width="880" height="318" viewBox="0 0 880 318" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="sol-title sol-desc">
  <title id="sol-title">Animated 3D Solar System Observatory</title>
  <desc id="sol-desc">Real-time animated 3D perspective Solar System with Sun, all 8 planets, Earth Moon, Asteroid Belt, and Saturn Rings.</desc>
  <defs>
    <clipPath id="solClip"><rect x="1" y="1" width="878" height="316" rx="16"/></clipPath>
    <linearGradient id="solBg" x1="0" y1="0" x2="880" y2="318" gradientUnits="userSpaceOnUse">
      <stop stop-color="{space_bg0}"/>
      <stop offset="0.5" stop-color="{space_bg1}"/>
      <stop offset="1" stop-color="{space_bg2}"/>
    </linearGradient>
    <radialGradient id="sunGlow" cx="0.5" cy="0.5" r="0.5">
      <stop stop-color="#FDE047" stop-opacity="0.45"/>
      <stop offset="0.5" stop-color="#F97316" stop-opacity="0.16"/>
      <stop offset="1" stop-color="#EA580C" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="sunCore" cx="0.38" cy="0.36" r="0.65">
      <stop stop-color="#FFFBEB"/>
      <stop offset="0.45" stop-color="#FDE047"/>
      <stop offset="0.82" stop-color="#F97316"/>
      <stop offset="1" stop-color="#DC2626"/>
    </radialGradient>
    <radialGradient id="earthGrad" cx="0.35" cy="0.3" r="0.7">
      <stop stop-color="#BAE6FD"/>
      <stop offset="0.45" stop-color="#0EA5E9"/>
      <stop offset="1" stop-color="#1E3A8A"/>
    </radialGradient>
    <linearGradient id="jupGrad" x1="0" y1="0" x2="0" y2="1">
      <stop stop-color="#FED7AA"/>
      <stop offset="0.4" stop-color="#EA580C"/>
      <stop offset="0.7" stop-color="#FDBA74"/>
      <stop offset="1" stop-color="#7C2D12"/>
    </linearGradient>
    <radialGradient id="satGrad" cx="0.35" cy="0.3" r="0.7">
      <stop stop-color="#FEF9C3"/>
      <stop offset="0.6" stop-color="#EAB308"/>
      <stop offset="1" stop-color="#78350F"/>
    </radialGradient>
    <filter id="solBlur" x="-60%" y="-60%" width="220%" height="220%">
      <feGaussianBlur stdDeviation="4" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  </defs>

  <g clip-path="url(#solClip)">
    <rect width="880" height="318" fill="url(#solBg)"/>
    {"".join(stars)}
  </g>
  <rect x="1" y="1" width="878" height="316" rx="16" stroke="{theme['border']}" stroke-width="1.5"/>

  <g font-family="Inter, Segoe UI, Arial, sans-serif">
    <circle cx="31" cy="28" r="4.5" fill="#FDE047" filter="url(#solBlur)"/>
    <text x="45" y="33" fill="{space_text}" font-size="13.5" font-weight="800" letter-spacing="2">SOLAR SYSTEM OBSERVATORY</text>
    <rect x="582" y="16" width="274" height="24" rx="12" fill="{space_bg0}" stroke="{theme['accent']}" stroke-opacity="0.5"/>
    <text x="719" y="32" text-anchor="middle" fill="{space_muted}" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="10.8">8 PLANETS · EARTH+MOON · ASTEROID BELT</text>
  </g>

  <g transform="translate({cx} {cy})">
    {"".join(back_orbits)}
    <circle r="44" fill="url(#sunGlow)">
      <animate attributeName="r" values="40;50;40" keyTimes="0;0.5;1" dur="4.2s" repeatCount="indefinite"/>
    </circle>
    <circle r="22" fill="url(#sunCore)" filter="url(#solBlur)"/>
    {"".join(front_orbits)}
    {"".join(planet_nodes)}
  </g>

  <g font-family="Inter, Segoe UI, Arial, sans-serif">
    {legend_svg}
    <text x="844" y="301" text-anchor="end" fill="{space_muted}" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="10.5">ACTIVE: {esc(theme['label'])}</text>
  </g>
</svg>
'''


def render_studio_assets(theme: dict, assets_dir: Path) -> None:
    files = {
        "hero.svg": render_hero(theme),
        "solar-system.svg": render_solar_system(theme),
        "stickers.svg": render_stickers(theme),
        "layers-3d.svg": render_layers_3d(theme),
        "workflow.svg": render_workflow(theme),
        "footer.svg": render_footer(theme),
        **render_buttons(theme),
    }
    for fname, content in files.items():
        ET.fromstring(content)
        (assets_dir / fname).write_text(content, encoding="utf-8")
