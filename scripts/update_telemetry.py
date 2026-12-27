#!/usr/bin/env python3
"""Real-time GitHub & portfolio telemetry + premium 3D Contributions Snake renderer."""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
import socket
import subprocess
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "profile.config.json"
TELEMETRY_SVG = ROOT / "assets" / "telemetry-live.svg"
SNAKE_SVG = ROOT / "assets" / "snake-premium.svg"
README_PATH = ROOT / "README.md"

THEMES = {
    "obsidian-aurora": {
        "label": "OBSIDIAN AURORA",
        "bg0": "#050811",
        "bg1": "#0B1120",
        "bg2": "#101829",
        "border": "#1E293B",
        "accent": "#06B6D4",
        "accent2": "#8B5CF6",
        "highlight": "#C9FF63",
        "levels": {
            "NONE": ("#0E1629", "0.95", "#1E293B"),
            "FIRST_QUARTILE": ("#1E3A5F", "0.95", "#38BDF8"),
            "SECOND_QUARTILE": ("#0284C7", "0.96", "#38BDF8"),
            "THIRD_QUARTILE": ("#8B5CF6", "0.97", "#C4B5FD"),
            "FOURTH_QUARTILE": ("#C9FF63", "0.99", "#ECFCCB"),
        },
        "snake_head": "#C9FF63",
        "snake_head_stroke": "#ECFCCB",
        "snake_body": ["#22D3EE", "#06B6D4", "#38BDF8", "#8B5CF6", "#7C3AED", "#6D28D9", "#4C1D95", "#312E81"],
    },
    "royal-gold": {
        "label": "NOIR CHAMPAGNE GOLD",
        "bg0": "#050507",
        "bg1": "#0D0C12",
        "bg2": "#141219",
        "border": "#2C2720",
        "accent": "#D4AF37",
        "accent2": "#F59E0B",
        "highlight": "#FEF08A",
        "levels": {
            "NONE": ("#121116", "0.95", "#27231D"),
            "FIRST_QUARTILE": ("#422A08", "0.95", "#92600A"),
            "SECOND_QUARTILE": ("#92600A", "0.96", "#D4AF37"),
            "THIRD_QUARTILE": ("#D4AF37", "0.97", "#FDE68A"),
            "FOURTH_QUARTILE": ("#FEF08A", "0.99", "#FFFBEB"),
        },
        "snake_head": "#FEF08A",
        "snake_head_stroke": "#FFFBEB",
        "snake_body": ["#FDE047", "#F59E0B", "#D97706", "#B45309", "#92400E", "#78350F", "#57240B", "#3B1806"],
    },
    "emerald-cyber": {
        "label": "EMERALD CYBER",
        "bg0": "#040B09",
        "bg1": "#081713",
        "bg2": "#0C211B",
        "border": "#15382E",
        "accent": "#10B981",
        "accent2": "#06B6D4",
        "highlight": "#6EE7B7",
        "levels": {
            "NONE": ("#0A1915", "0.95", "#143028"),
            "FIRST_QUARTILE": ("#064E3B", "0.95", "#059669"),
            "SECOND_QUARTILE": ("#059669", "0.96", "#10B981"),
            "THIRD_QUARTILE": ("#10B981", "0.97", "#34D399"),
            "FOURTH_QUARTILE": ("#A7F3D0", "0.99", "#ECFDF5"),
        },
        "snake_head": "#A7F3D0",
        "snake_head_stroke": "#ECFDF5",
        "snake_body": ["#34D399", "#10B981", "#06B6D4", "#0891B2", "#0E7490", "#115E59", "#134E4A", "#064E3B"],
    },
}

PUBLIC_QUERY = """
query($login: String!) {
  user(login: $login) {
    login
    name
    followers { totalCount }
    following { totalCount }
    repositories(first: 100, privacy: PUBLIC, ownerAffiliations: OWNER, isFork: false, orderBy: {field: PUSHED_AT, direction: DESC}) {
      totalCount
      nodes {
        name
        isArchived
        stargazerCount
        forkCount
        pushedAt
        url
        description
        primaryLanguage { name color }
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node { name color }
          }
        }
        releases(first: 1, orderBy: {field: CREATED_AT, direction: DESC}) {
          totalCount
          nodes {
            tagName
            publishedAt
            name
            url
          }
        }
      }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
            contributionLevel
          }
        }
      }
    }
  }
}
"""

PRIVATE_QUERY = """
query($login: String!) {
  user(login: $login) {
    repositories(first: 100, privacy: PRIVATE, ownerAffiliations: OWNER, isFork: false, orderBy: {field: PUSHED_AT, direction: DESC}) {
      totalCount
      nodes {
        name
        isArchived
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node { name color }
          }
        }
      }
    }
  }
}
"""


def get_tokens() -> tuple[str, str]:
    """Return (primary_token, private_capable_token)."""
    profile_pat = os.environ.get("GH_PROFILE_TOKEN", "").strip()
    if profile_pat:
        return profile_pat, profile_pat
    gh_env = os.environ.get("GITHUB_TOKEN", "").strip() or os.environ.get("GH_TOKEN", "").strip()
    if gh_env:
        return gh_env, ""
    try:
        cli_tok = subprocess.check_output(["gh", "auth", "token"], text=True).strip()
        return cli_tok, cli_tok
    except Exception:
        return "", ""


def http_json(url: str, token: str, payload: dict | None = None) -> dict:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "mahdi2372-realtime-telemetry",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode("utf-8")

    orig_getaddrinfo = socket.getaddrinfo

    def ipv4_first(*args, **kwargs):
        res = orig_getaddrinfo(*args, **kwargs)
        v4 = [r for r in res if r[0] == socket.AF_INET]
        return v4 or res

    socket.getaddrinfo = ipv4_first
    try:
        for attempt in range(3):
            try:
                req = urllib.request.Request(url, data=data, headers=headers)
                with urllib.request.urlopen(req, timeout=20) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except Exception:
                if attempt == 2:
                    raise
                time.sleep(1.5)
    finally:
        socket.getaddrinfo = orig_getaddrinfo
    raise RuntimeError("Unreachable")


def ping_portfolio(url: str) -> tuple[str, int]:
    orig_getaddrinfo = socket.getaddrinfo

    def ipv4_first(*args, **kwargs):
        res = orig_getaddrinfo(*args, **kwargs)
        v4 = [r for r in res if r[0] == socket.AF_INET]
        return v4 or res

    socket.getaddrinfo = ipv4_first
    try:
        t0 = time.perf_counter()
        req = urllib.request.Request(url, method="GET", headers={"User-Agent": "mahdi2372-healthcheck"})
        with urllib.request.urlopen(req, timeout=12) as resp:
            ms = int((time.perf_counter() - t0) * 1000)
            return f"{resp.status} OK", ms
    except urllib.error.HTTPError as e:
        return f"HTTP {e.code}", 0
    except Exception:
        return "TIMEOUT", 0
    finally:
        socket.getaddrinfo = orig_getaddrinfo


def compute_streaks(days: list[dict]) -> tuple[int, int, int]:
    active_days = sum(1 for d in days if d["contributionCount"] > 0)
    tail = days[:-1] if days and days[-1]["contributionCount"] == 0 else days
    cur = 0
    for d in reversed(tail):
        if d["contributionCount"] > 0:
            cur += 1
        else:
            break
    best = 0
    run = 0
    for d in days:
        if d["contributionCount"] > 0:
            run += 1
            if run > best:
                best = run
        else:
            run = 0
    return cur, best, active_days


def format_bytes(num: int) -> str:
    if num >= 1_000_000:
        return f"{num / 1_000_000:.2f} MB"
    if num >= 1_000:
        return f"{num / 1_000:.0f} KB"
    return f"{num} B"


def build_snake_cycle(cols: int, active_coords: set[tuple[int, int]]) -> list[tuple[int, int]]:
    """Build a closed Manhattan cycle visiting all active contribution cells smoothly."""
    start = (0, 3)
    path = [start]
    cur = start
    remaining = set(active_coords)
    remaining.discard(start)

    def walk_to(target: tuple[int, int]) -> None:
        nonlocal cur
        w, d = cur
        tw, td = target
        while w != tw:
            w += 1 if tw > w else -1
            cur = (w, d)
            path.append(cur)
            remaining.discard(cur)
        while d != td:
            d += 1 if td > d else -1
            cur = (w, d)
            path.append(cur)
            remaining.discard(cur)

    if not remaining:
        for w in range(1, cols):
            walk_to((w, 3))
        walk_to((cols - 1, 5))
        walk_to((0, 5))
        walk_to((0, 4))
    else:
        while remaining:
            cw, cd = cur
            nxt = min(
                remaining,
                key=lambda p: (abs(p[0] - cw) + abs(p[1] - cd) + 0.35 * (p[0] - cw), p[0], p[1]),
            )
            walk_to(nxt)

        if cur != (0, 4):
            if cur[0] > 0 and cur[1] != 6:
                walk_to((cur[0], 6))
            walk_to((0, 6))
            walk_to((0, 4))

    assert abs(path[-1][0] - path[0][0]) + abs(path[-1][1] - path[0][1]) == 1, "Snake cycle not closed!"
    return path


def render_snake_svg(weeks: list[dict], total_contribs: int, theme: dict) -> str:
    esc = html.escape
    cols = len(weeks)
    pitch = 15
    cell = 11.5
    grid_w = round(cols * pitch - (pitch - cell), 1)
    grid_h = round(7 * pitch - (pitch - cell), 1)

    active_cells: list[tuple[int, int, str]] = []
    active_coords: set[tuple[int, int]] = set()
    for wi, week in enumerate(weeks):
        for di, day in enumerate(week["contributionDays"][:7]):
            if day["contributionCount"] > 0:
                active_coords.add((wi, di))
                active_cells.append((wi, di, day["contributionLevel"]))

    cycle = build_snake_cycle(cols, active_coords)
    T = len(cycle)
    dur = round(max(15.0, min(32.0, T * 0.16)), 2)

    first_visit: dict[tuple[int, int], int] = {}
    for step_idx, pos in enumerate(cycle):
        if pos not in first_visit:
            first_visit[pos] = step_idx

    key_times = ";".join(f"{i / T:.4f}" for i in range(T + 1))

    lv_map = theme["levels"]
    none_fill, _, none_stroke = lv_map["NONE"]
    blocks_svg = []
    for wi, di, lvl in active_cells:
        fill, fop, stroke = lv_map.get(lvl, lv_map["FIRST_QUARTILE"])
        bx = wi * pitch
        by = di * pitch
        t_eat = first_visit[(wi, di)]
        u_eat = t_eat / T
        if u_eat <= 0.008:
            anim = (
                f'<animate attributeName="opacity" values="1;0.14;0.14;1" '
                f'keyTimes="0;0.015;0.955;1" dur="{dur}s" repeatCount="indefinite"/>'
            )
        else:
            u1 = min(0.935, max(0.012, u_eat + 0.008))
            u0 = min(u1 - 0.006, max(0.002, u_eat - 0.004))
            anim = (
                f'<animate attributeName="opacity" values="1;1;0.14;0.14;1" '
                f'keyTimes="0;{u0:.4f};{u1:.4f};0.955;1" dur="{dur}s" repeatCount="indefinite"/>'
            )
        blocks_svg.append(
            f'<rect x="{bx}" y="{by}" width="{cell}" height="{cell}" rx="2.5" '
            f'fill="{fill}" fill-opacity="{fop}" stroke="{stroke}" stroke-opacity="0.45" stroke-width="0.7">{anim}</rect>'
        )

    seg_specs = [
        (12.6, -0.55, 4.0, theme["snake_head"], theme["snake_head_stroke"], 1.0, True),
        (11.4, 0.05, 3.5, theme["snake_body"][0], "#FFFFFF", 0.96, False),
        (10.6, 0.45, 3.2, theme["snake_body"][1], "#FFFFFF", 0.92, False),
        (9.8, 0.85, 3.0, theme["snake_body"][2], "#FFFFFF", 0.88, False),
        (9.0, 1.25, 2.8, theme["snake_body"][3], "#FFFFFF", 0.84, False),
        (8.2, 1.65, 2.6, theme["snake_body"][4], "#FFFFFF", 0.78, False),
        (7.4, 2.05, 2.4, theme["snake_body"][5], "#FFFFFF", 0.72, False),
        (6.4, 2.55, 2.2, theme["snake_body"][6], "#FFFFFF", 0.64, False),
        (5.4, 3.05, 2.0, theme["snake_body"][7], "#FFFFFF", 0.54, False),
    ]

    snake_svg = []
    for k in range(len(seg_specs) - 1, -1, -1):
        sz, off, rx, scol, sstroke, sop, is_head = seg_specs[k]
        seq = [cycle[(i - k) % T] for i in range(T)]
        seq.append(seq[0])
        xs = ";".join(f"{round(p[0] * pitch + off, 2)}" for p in seq)
        ys = ";".join(f"{round(p[1] * pitch + off, 2)}" for p in seq)
        filt = ' filter="url(#snkGlow)"' if is_head else ""
        stroke_attr = f' stroke="{sstroke}" stroke-opacity="{"0.85" if is_head else "0.2"}" stroke-width="{"1.0" if is_head else "0.5"}"'
        snake_svg.append(
            f'<rect x="{round(seq[0][0]*pitch+off,2)}" y="{round(seq[0][1]*pitch+off,2)}" '
            f'width="{sz}" height="{sz}" rx="{rx}" fill="{scol}" fill-opacity="{sop}"{stroke_attr}{filt}>'
            f'<animate attributeName="x" values="{xs}" keyTimes="{key_times}" calcMode="linear" dur="{dur}s" repeatCount="indefinite"/>'
            f'<animate attributeName="y" values="{ys}" keyTimes="{key_times}" calcMode="linear" dur="{dur}s" repeatCount="indefinite"/>'
            f'</rect>'
        )

    gx = round(24 + (832 - grid_w) / 2, 1)
    gy = 70
    legend_colors = [lv_map[k][0] for k in ("NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE")]

    return f'''<svg width="880" height="218" viewBox="0 0 880 218" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="snk-title snk-desc">
  <title id="snk-title">Premium Contributions Snake Game — {esc(theme["label"])}</title>
  <desc id="snk-desc">Animated auto-pathfinding snake eating {len(active_cells)} active contribution blocks across the 52-week GitHub calendar ({total_contribs} contributions).</desc>
  <defs>
    <clipPath id="snkClip">
      <rect x="1" y="1" width="878" height="216" rx="16"/>
    </clipPath>
    <linearGradient id="snkBg" x1="0" y1="0" x2="880" y2="218" gradientUnits="userSpaceOnUse">
      <stop stop-color="{theme['bg0']}"/>
      <stop offset="0.52" stop-color="{theme['bg1']}"/>
      <stop offset="1" stop-color="{theme['bg2']}"/>
    </linearGradient>
    <linearGradient id="snkRim" x1="24" y1="52" x2="856" y2="188" gradientUnits="userSpaceOnUse">
      <stop stop-color="{theme['accent']}" stop-opacity="0.7"/>
      <stop offset="0.5" stop-color="{theme['accent2']}" stop-opacity="0.55"/>
      <stop offset="1" stop-color="{theme['highlight']}" stop-opacity="0.7"/>
    </linearGradient>
    <pattern id="snkGridBg" width="32" height="32" patternUnits="userSpaceOnUse">
      <path d="M32 0H0V32" stroke="#94A3B8" stroke-opacity="0.045"/>
    </pattern>
    <pattern id="emptyCells" width="{pitch}" height="{pitch}" patternUnits="userSpaceOnUse">
      <rect x="0" y="0" width="{cell}" height="{cell}" rx="2.5" fill="{none_fill}" fill-opacity="0.92" stroke="{none_stroke}" stroke-opacity="0.4" stroke-width="0.7"/>
    </pattern>
    <filter id="snkGlow" x="-80%" y="-80%" width="260%" height="260%">
      <feGaussianBlur stdDeviation="3.2" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  </defs>

  <g clip-path="url(#snkClip)">
    <rect width="880" height="218" fill="url(#snkBg)"/>
    <rect width="880" height="218" fill="url(#snkGridBg)"/>
  </g>
  <rect x="1" y="1" width="878" height="216" rx="16" stroke="{theme['border']}" stroke-width="1.5"/>

  <g font-family="Inter, Segoe UI, Arial, sans-serif">
    <circle cx="33" cy="29" r="4.5" fill="{theme['highlight']}" filter="url(#snkGlow)"/>
    <text x="47" y="34" fill="#F8FAFC" font-size="13.5" font-weight="800" letter-spacing="2">CONTRIBUTION SNAKE</text>

    <rect x="424" y="17" width="222" height="24" rx="12" fill="{theme['bg0']}" stroke="{theme['accent']}" stroke-opacity="0.5"/>
    <text x="535" y="33" text-anchor="middle" fill="#CBD5E1" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11">SCORE: {total_contribs} · {len(active_cells)} CELLS</text>

    <rect x="656" y="17" width="200" height="24" rx="12" fill="{theme['bg0']}" stroke="{theme['accent2']}" stroke-opacity="0.55"/>
    <text x="756" y="33" text-anchor="middle" fill="{theme['highlight']}" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11">THEME: {esc(theme['label'])}</text>
  </g>

  <rect x="27" y="56" width="832" height="136" rx="14" fill="{theme['bg0']}" stroke="{theme['border']}"/>
  <rect x="24" y="52" width="832" height="136" rx="14" fill="{theme['bg0']}" fill-opacity="0.96" stroke="url(#snkRim)" stroke-width="1.3"/>
  <line x1="42" y1="53" x2="838" y2="53" stroke="#FFFFFF" stroke-opacity="0.22" stroke-width="1"/>

  <g transform="translate({gx} {gy})">
    <rect x="0" y="0" width="{grid_w}" height="{grid_h}" fill="url(#emptyCells)"/>
    {"".join(blocks_svg)}
    {"".join(snake_svg)}
  </g>

  <g font-family="Inter, Segoe UI, Arial, sans-serif">
    <text x="28" y="205" fill="#64748B" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="10.8">365-DAY LIVE GRID  //  SHORTEST-PATH SOLVER ({T} STEPS · {dur:.1f}s LOOP)</text>

    <text x="734" y="205" fill="#64748B" font-size="10.5">Less</text>
    <rect x="762" y="196" width="10" height="10" rx="2.2" fill="{legend_colors[0]}" stroke="{theme['border']}"/>
    <rect x="775" y="196" width="10" height="10" rx="2.2" fill="{legend_colors[1]}"/>
    <rect x="788" y="196" width="10" height="10" rx="2.2" fill="{legend_colors[2]}"/>
    <rect x="801" y="196" width="10" height="10" rx="2.2" fill="{legend_colors[3]}"/>
    <rect x="814" y="196" width="10" height="10" rx="2.2" fill="{legend_colors[4]}"/>
    <text x="829" y="205" fill="#64748B" font-size="10.5">More</text>
  </g>
</svg>
'''


def render_telemetry_svg(metrics: dict, theme: dict) -> str:
    esc = html.escape
    tz_label = esc(metrics["tz_label"])
    sync_str = esc(metrics["sync_str"])
    port_status = esc(metrics["port_status"])
    port_ms = metrics["port_ms"]
    port_text = f"PORTFOLIO: {port_status}" + (f" · {port_ms}ms" if port_ms else "")
    port_color = "#22C55E" if "200" in port_status else "#F59E0B"

    total_contribs = metrics["total_contribs"]
    commits = metrics["commits"]
    prs = metrics["prs"]
    cur_streak = metrics["cur_streak"]
    best_streak = metrics["best_streak"]
    active_days = metrics["active_days"]
    total_repos = metrics["total_repos"]
    pub_repos = metrics["pub_repos"]
    priv_repos = metrics["priv_repos"]
    latest_tag = esc(metrics["latest_tag"])
    latest_repo = esc(metrics["latest_repo"])
    latest_date = esc(metrics["latest_date"])

    weeks = metrics["weeks"]
    level_colors = theme["levels"]
    cells = []
    for wi, week in enumerate(weeks):
        x = round(42 + wi * 20.4, 1)
        for di, day in enumerate(week["contributionDays"][:7]):
            y = round(176 + di * 13.6, 1)
            fill, fop, stroke = level_colors.get(day["contributionLevel"], level_colors["NONE"])
            cells.append(
                f'<rect x="{x}" y="{y}" width="15" height="10.5" rx="2.6" '
                f'fill="{fill}" fill-opacity="{fop}" stroke="{stroke}" stroke-opacity="0.38" stroke-width="0.7"/>'
            )

    langs = metrics["top_langs"]
    total_bytes = max(1, metrics["total_lang_bytes"])
    lang_rows = []
    palette = ["#FDE68A", "#D4AF37", "#E5E7EB", "#F59E0B", "#A8A29E"]
    if theme.get("label") == "NOIR CHAMPAGNE GOLD":
        hud_palette = {
            "Kotlin": "#FEF08A",
            "Python": "#D4AF37",
            "C#": "#E5E7EB",
            "TypeScript": "#F59E0B",
            "JavaScript": "#FDE68A",
            "Java": "#D97706",
            "C++": "#D6D3CD",
            "C": "#A8A29E",
            "PowerShell": "#B45309",
            "Rust": "#FBBF24",
        }
    else:
        hud_palette = {
            "Python": "#38BDF8",
            "C#": "#A78BFA",
            "TypeScript": "#60A5FA",
            "JavaScript": "#FACC15",
            "Kotlin": "#C084FC",
            "Java": "#FB923C",
            "C++": "#F472B6",
            "C": "#94A3B8",
            "PowerShell": "#22D3EE",
            "Rust": "#F97316",
        }
    for idx, (lname, lsize, _lcolor) in enumerate(langs[:5]):
        pct = (lsize / total_bytes) * 100.0
        bar_w = max(8.0, round(202.0 * pct / 100.0, 1))
        ry = 179 + idx * 20
        col = hud_palette.get(lname, palette[idx % len(palette)])
        lang_rows.append(f'''
    <text x="498" y="{ry+8}" fill="#E2E8F0" font-size="11.8" font-weight="600">{esc(lname)}</text>
    <rect x="586" y="{ry}" width="202" height="9" rx="4.5" fill="{theme['bg1']}" stroke="{theme['border']}" stroke-width="0.8"/>
    <rect x="586" y="{ry}" width="{bar_w}" height="9" rx="4.5" fill="{esc(col)}">
      <animate attributeName="opacity" values="0.82;1;0.82" keyTimes="0;0.5;1" dur="3.6s" begin="{idx*0.3:.1f}s" repeatCount="indefinite"/>
    </rect>
    <text x="838" y="{ry+8}" text-anchor="end" fill="#94A3B8" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11.5">{pct:.1f}%</text>''')

    legend_colors = [level_colors[k][0] for k in ("NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE")]
    footprint_label = "VERIFIED CODE FOOTPRINT" if (metrics["private_langs_live"] or metrics["private_langs_fallback"]) else "PUBLIC CODE FOOTPRINT"

    return f'''<svg width="880" height="304" viewBox="0 0 880 304" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="tm-title tm-desc">
  <title id="tm-title">Real-Time GitHub &amp; Portfolio Telemetry</title>
  <desc id="tm-desc">Live metrics: {total_contribs} contributions, {cur_streak} day streak, {total_repos} total repos ({pub_repos} public, {priv_repos} private), portfolio {port_status}.</desc>
  <defs>
    <clipPath id="tmClip">
      <rect x="1" y="1" width="878" height="302" rx="16"/>
    </clipPath>
    <linearGradient id="tmBg" x1="0" y1="0" x2="880" y2="304" gradientUnits="userSpaceOnUse">
      <stop stop-color="{theme['bg0']}"/>
      <stop offset="0.52" stop-color="{theme['bg1']}"/>
      <stop offset="1" stop-color="{theme['bg2']}"/>
    </linearGradient>
    <linearGradient id="scanSweep" x1="0" y1="0" x2="1" y2="0">
      <stop stop-color="{theme['accent']}" stop-opacity="0"/>
      <stop offset="0.5" stop-color="{theme['accent']}" stop-opacity="0.24"/>
      <stop offset="1" stop-color="{theme['accent']}" stop-opacity="0"/>
    </linearGradient>
    <pattern id="tmGrid" width="32" height="32" patternUnits="userSpaceOnUse">
      <path d="M32 0H0V32" stroke="#94A3B8" stroke-opacity="0.05"/>
    </pattern>
  </defs>

  <g clip-path="url(#tmClip)">
    <rect width="880" height="304" fill="url(#tmBg)"/>
    <rect width="880" height="304" fill="url(#tmGrid)"/>
  </g>
  <rect x="1" y="1" width="878" height="302" rx="16" stroke="{theme['border']}" stroke-width="1.5"/>

  <g font-family="Inter, Segoe UI, Arial, sans-serif">
    <circle cx="33" cy="31" r="4.5" fill="#22C55E"/>
    <circle cx="33" cy="31" r="4.5" fill="none" stroke="#22C55E" stroke-width="1.4">
      <animate attributeName="r" values="4.5;12" dur="2.4s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0.85;0" dur="2.4s" repeatCount="indefinite"/>
    </circle>
    <text x="48" y="36" fill="#E2E8F0" font-size="13.5" font-weight="800" letter-spacing="2">REAL-TIME GITHUB TELEMETRY</text>

    <rect x="436" y="19" width="206" height="24" rx="12" fill="{theme['bg0']}" stroke="{port_color}" stroke-opacity="0.55"/>
    <circle cx="450" cy="31" r="3.5" fill="{port_color}"/>
    <text x="460" y="35" fill="#CBD5E1" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11">{port_text}</text>

    <rect x="652" y="19" width="202" height="24" rx="12" fill="{theme['bg0']}" stroke="#334155"/>
    <text x="753" y="35" text-anchor="middle" fill="#94A3B8" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11">SYNC: {sync_str} {tz_label}</text>
  </g>

  <g font-family="Inter, Segoe UI, Arial, sans-serif">
    <rect x="29" y="62" width="198" height="68" rx="12" fill="#2E2008" stroke="{theme['accent']}" stroke-opacity="0.28"/>
    <rect x="26" y="58" width="198" height="68" rx="12" fill="{theme['bg1']}" stroke="{theme['accent']}" stroke-opacity="0.68" stroke-width="1.2"/>
    <text x="40" y="77" fill="{theme['accent']}" font-size="10.8" font-weight="800" letter-spacing="1.4">CONTRIBUTIONS (1Y)</text>
    <text x="40" y="102" fill="#F8F5EC" font-size="22" font-weight="800">{total_contribs}</text>
    <text x="40" y="118" fill="#A6A095" font-size="11">{commits} commits · {prs} PRs</text>

    <rect x="239" y="62" width="198" height="68" rx="12" fill="#1F1E24" stroke="#E5E7EB" stroke-opacity="0.25"/>
    <rect x="236" y="58" width="198" height="68" rx="12" fill="{theme['bg1']}" stroke="#E5E7EB" stroke-opacity="0.52" stroke-width="1.2"/>
    <text x="250" y="77" fill="#E5E7EB" font-size="10.8" font-weight="800" letter-spacing="1.4">STREAK &amp; CADENCE</text>
    <text x="250" y="102" fill="#F8F5EC" font-size="22" font-weight="800">{cur_streak}d <tspan font-size="13" font-weight="600" fill="#A6A095">/ {best_streak}d best</tspan></text>
    <text x="250" y="118" fill="#A6A095" font-size="11">{active_days} active days this year</text>

    <rect x="449" y="62" width="198" height="68" rx="12" fill="#3B2305" stroke="{theme['accent2']}" stroke-opacity="0.28"/>
    <rect x="446" y="58" width="198" height="68" rx="12" fill="{theme['bg1']}" stroke="{theme['accent2']}" stroke-opacity="0.68" stroke-width="1.2"/>
    <text x="460" y="77" fill="{theme['accent2']}" font-size="10.8" font-weight="800" letter-spacing="1.4">TOTAL ECOSYSTEM</text>
    <text x="460" y="102" fill="#F8F5EC" font-size="22" font-weight="800">{total_repos} <tspan font-size="13" font-weight="600" fill="#A6A095">repos</tspan></text>
    <text x="460" y="118" fill="#A6A095" font-size="11">{pub_repos} public · {priv_repos} private</text>

    <rect x="659" y="62" width="198" height="68" rx="12" fill="#2E2008" stroke="{theme['highlight']}" stroke-opacity="0.28"/>
    <rect x="656" y="58" width="198" height="68" rx="12" fill="{theme['bg1']}" stroke="{theme['highlight']}" stroke-opacity="0.68" stroke-width="1.2"/>
    <text x="670" y="77" fill="{theme['highlight']}" font-size="10.8" font-weight="800" letter-spacing="1.4">LATEST RELEASE</text>
    <text x="670" y="102" fill="{theme['highlight']}" font-size="20" font-weight="800">{latest_tag}</text>
    <text x="670" y="118" fill="#A6A095" font-size="11">{latest_repo} · {latest_date}</text>
  </g>

  <g font-family="Inter, Segoe UI, Arial, sans-serif">
    <rect x="26" y="140" width="442" height="144" rx="12" fill="{theme['bg0']}" stroke="{theme['border']}" stroke-width="1.2"/>
    <text x="42" y="162" fill="#CBD5E1" font-size="11.5" font-weight="800" letter-spacing="1.4">ACTIVITY MATRIX (20W)</text>

    <text x="336" y="162" fill="#64748B" font-size="10.5">Less</text>
    <rect x="366" y="153" width="10" height="10" rx="2" fill="{legend_colors[0]}" stroke="{theme['border']}"/>
    <rect x="379" y="153" width="10" height="10" rx="2" fill="{legend_colors[1]}"/>
    <rect x="392" y="153" width="10" height="10" rx="2" fill="{legend_colors[2]}"/>
    <rect x="405" y="153" width="10" height="10" rx="2" fill="{legend_colors[3]}"/>
    <rect x="418" y="153" width="10" height="10" rx="2" fill="{legend_colors[4]}"/>
    <text x="433" y="162" fill="#64748B" font-size="10.5">More</text>

    {"".join(cells)}

    <rect x="40" y="174" width="24" height="96" rx="4" fill="url(#scanSweep)">
      <animate attributeName="x" values="40;426;40" keyTimes="0;0.5;1" dur="7s" repeatCount="indefinite" calcMode="spline" keySplines="0.45 0 0.55 1;0.45 0 0.55 1"/>
    </rect>
  </g>

  <g font-family="Inter, Segoe UI, Arial, sans-serif">
    <rect x="482" y="140" width="372" height="144" rx="12" fill="{theme['bg0']}" stroke="{theme['border']}" stroke-width="1.2"/>
    <text x="498" y="162" fill="#CBD5E1" font-size="11.5" font-weight="800" letter-spacing="1.4">{footprint_label}</text>
    <text x="838" y="162" text-anchor="end" fill="#64748B" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="10.5">{esc(format_bytes(total_bytes))} analyzed</text>
    {"".join(lang_rows)}
  </g>
</svg>
'''


def update_readme_snapshot(metrics: dict, cfg: dict) -> None:
    readme = README_PATH.read_text(encoding="utf-8")

    # 1. Update Live Telemetry & Showcase Snapshot
    start_marker = "<!-- LIVE_SNAPSHOT_START -->"
    end_marker = "<!-- LIVE_SNAPSHOT_END -->"
    if start_marker in readme and end_marker in readme:
        rows = []
        for rel in metrics["showcase_details"]:
            tag = rel["tag"] or "main"
            pushed = rel["pushed"][:10] if rel["pushed"] else "-"
            rows.append(
                f"| **[{rel['name']}]({rel['url']})** | `{rel['lang']}` | `{tag}` | `{pushed}` |"
            )
        table = "\n".join([
            "| Public Showcase Repo | Language | Latest Release | Last Pushed |",
            "| --- | --- | --- | --- |",
            *rows,
        ])
        priv_mode = "live API" if metrics["private_live"] else "verified baseline"
        snapshot_block = (
            f"{start_marker}\n"
            f"<p align=\"center\">\n"
            f"  <sub>🟢 <b>Live Synced:</b> <code>{metrics['sync_str']} {metrics['tz_label']}</code> · "
            f"<b>Repos:</b> <code>{metrics['total_repos']} ({metrics['pub_repos']} pub · {metrics['priv_repos']} priv)</code> · "
            f"<b>Portfolio:</b> <code>{metrics['port_status']}</code> · "
            f"<b>Latest Ship:</b> <a href=\"{metrics['latest_url']}\"><code>{metrics['latest_repo']} {metrics['latest_tag']}</code></a></sub>\n"
            f"</p>\n\n"
            f"<details>\n"
            f"  <summary><b>📡 Live Ecosystem Snapshot &amp; Release Feed</b> <sub>({metrics['pub_repos']} public · {metrics['priv_repos']} private [{priv_mode}] · auto-updated every 6h)</sub></summary>\n\n"
            f"{table}\n\n"
            f"</details>\n"
            f"{end_marker}"
        )
        pattern = re.compile(re.escape(start_marker) + r".*?" + re.escape(end_marker), flags=re.DOTALL)
        readme = pattern.sub(snapshot_block, readme)

    # 2. Update Private R&D Showcase from profile.config.json
    p_start = "<!-- PRIVATE_SHOWCASE_START -->"
    p_end = "<!-- PRIVATE_SHOWCASE_END -->"
    if p_start in readme and p_end in readme:
        prows = []
        for item in cfg.get("private_showcase", []):
            access = (
                f"[{item['link_label']}]({item['link_url']})"
                if item.get("link_url")
                else f"`{item.get('link_label', 'Closed Source')}`"
            )
            prows.append(
                f"| **`{item['name']}`** | {item['focus']} | `{item['stack']}` | {access} |"
            )
        ptable = "\n".join([
            "| Private Project | Focus | Stack | Access / Distribution |",
            "| --- | --- | --- | --- |",
            *prows,
        ])
        pblock = f"{p_start}\n{ptable}\n{p_end}"
        ppattern = re.compile(re.escape(p_start) + r".*?" + re.escape(p_end), flags=re.DOTALL)
        readme = ppattern.sub(pblock, readme)

    README_PATH.write_text(readme, encoding="utf-8")


def main() -> None:
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    theme = THEMES.get(cfg.get("theme", "obsidian-aurora"), THEMES["obsidian-aurora"])
    login = cfg["username"]
    primary_tok, priv_tok = get_tokens()

    res = http_json(
        "https://api.github.com/graphql",
        primary_tok,
        {"query": GRAPHQL_QUERY if "GRAPHQL_QUERY" in globals() else PUBLIC_QUERY, "variables": {"login": login}},
    )
    user = res["data"]["user"]
    cc = user["contributionsCollection"]
    cal = cc["contributionCalendar"]
    all_weeks = cal["weeks"]
    days = [d for w in all_weeks for d in w["contributionDays"]]
    cur_streak, best_streak, active_days = compute_streaks(days)

    weeks_n = int(cfg.get("heatmap_weeks", 20))
    recent_weeks = all_weeks[-weeks_n:]

    exclude = set(cfg.get("exclude_repos_from_langs", []))
    priv_lang_allow = set(cfg.get("include_private_repos_in_langs", []))
    showcase_order = cfg.get("showcase_repos", [])
    showcase_set = set(showcase_order)

    repos = user["repositories"]["nodes"]
    lang_totals: dict[str, list] = {}
    total_stars = 0
    total_showcase_releases = 0
    latest_release = None
    showcase_map = {}

    for r in repos:
        total_stars += r["stargazerCount"]
        if not r["isArchived"] and r["name"] not in exclude:
            for edge in r["languages"]["edges"]:
                lname = edge["node"]["name"]
                lcolor = edge["node"]["color"]
                if lname not in lang_totals:
                    lang_totals[lname] = [0, lcolor]
                lang_totals[lname][0] += edge["size"]

        if r["name"] in showcase_set:
            rel_nodes = r["releases"]["nodes"]
            rel_count = r["releases"]["totalCount"]
            total_showcase_releases += rel_count
            tag = rel_nodes[0]["tagName"] if rel_nodes else ""
            pub_at = rel_nodes[0]["publishedAt"] if rel_nodes else ""
            rel_url = rel_nodes[0]["url"] if rel_nodes else r["url"]
            showcase_map[r["name"]] = {
                "name": r["name"],
                "url": r["url"],
                "lang": (r["primaryLanguage"] or {}).get("name") or "-",
                "tag": tag,
                "pushed": r["pushedAt"],
            }
            if rel_nodes and (latest_release is None or pub_at > latest_release["publishedAt"]):
                latest_release = {
                    "repo": r["name"],
                    "tag": tag,
                    "publishedAt": pub_at,
                    "url": rel_url,
                }

    # Optional private repo live fetch when GH_PROFILE_TOKEN (or local PAT) is available
    priv_repos = int(cfg.get("private_repos_fallback", 0))
    private_live = False
    private_langs_live = False
    private_langs_fallback = False
    if priv_tok:
        try:
            pres = http_json(
                "https://api.github.com/graphql",
                priv_tok,
                {"query": PRIVATE_QUERY, "variables": {"login": login}},
            )
            pnodes_obj = pres.get("data", {}).get("user", {}).get("repositories")
            if pnodes_obj and "totalCount" in pnodes_obj:
                priv_repos = int(pnodes_obj["totalCount"])
                private_live = True
                for pr in pnodes_obj.get("nodes", []):
                    if not pr["isArchived"] and pr["name"] in priv_lang_allow:
                        for edge in pr["languages"]["edges"]:
                            lname = edge["node"]["name"]
                            lcolor = edge["node"]["color"]
                            if lname not in lang_totals:
                                lang_totals[lname] = [0, lcolor]
                            lang_totals[lname][0] += edge["size"]
                        private_langs_live = True
        except Exception:
            pass

    if not private_langs_live and cfg.get("private_lang_bytes_fallback"):
        for lname, lbytes in cfg["private_lang_bytes_fallback"].items():
            if lname not in lang_totals:
                lang_totals[lname] = [0, None]
            lang_totals[lname][0] += int(lbytes)
        private_langs_fallback = True

    pub_repos = int(user["repositories"]["totalCount"])
    total_repos = pub_repos + priv_repos

    sorted_langs = sorted(
        [(k, v[0], v[1]) for k, v in lang_totals.items()],
        key=lambda x: -x[1],
    )
    total_lang_bytes = sum(x[1] for x in sorted_langs)

    port_status, port_ms = ping_portfolio(cfg["portfolio_url"])

    tz = dt.timezone(dt.timedelta(hours=int(cfg.get("timezone_offset_hours", 6))))
    now_local = dt.datetime.now(tz)

    if latest_release is None:
        latest_release = {
            "repo": showcase_order[0] if showcase_order else login,
            "tag": "main",
            "publishedAt": now_local.strftime("%Y-%m-%d"),
            "url": f"https://github.com/{login}",
        }

    showcase_details = [showcase_map[name] for name in showcase_order if name in showcase_map]

    metrics = {
        "tz_label": cfg.get("timezone_label", "UTC+6"),
        "sync_str": now_local.strftime("%Y-%m-%d %H:%M"),
        "port_status": port_status,
        "port_ms": port_ms,
        "total_contribs": cal["totalContributions"],
        "commits": cc["totalCommitContributions"],
        "prs": cc["totalPullRequestContributions"],
        "cur_streak": cur_streak,
        "best_streak": best_streak,
        "active_days": active_days,
        "total_repos": total_repos,
        "pub_repos": pub_repos,
        "priv_repos": priv_repos,
        "private_live": private_live,
        "private_langs_live": private_langs_live,
        "private_langs_fallback": private_langs_fallback,
        "total_releases": total_showcase_releases,
        "total_stars": total_stars,
        "latest_tag": latest_release["tag"],
        "latest_repo": latest_release["repo"],
        "latest_date": latest_release["publishedAt"][:10],
        "latest_url": latest_release["url"],
        "weeks": recent_weeks,
        "top_langs": sorted_langs,
        "total_lang_bytes": total_lang_bytes,
        "showcase_details": showcase_details,
    }

    telemetry_out = render_telemetry_svg(metrics, theme)
    ET.fromstring(telemetry_out)
    TELEMETRY_SVG.write_text(telemetry_out, encoding="utf-8")

    snake_out = render_snake_svg(all_weeks, cal["totalContributions"], theme)
    ET.fromstring(snake_out)
    SNAKE_SVG.write_text(snake_out, encoding="utf-8")

    update_readme_snapshot(metrics, cfg)
    print(
        f"Updated telemetry-live.svg, snake-premium.svg ({theme['label']}), & README "
        f"[{total_repos} repos = {pub_repos} pub + {priv_repos} priv ({'live' if private_live else 'fallback'})]"
    )


if __name__ == "__main__":
    main()
