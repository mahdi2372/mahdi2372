#!/usr/bin/env python3
"""Real-time GitHub & portfolio telemetry + multi-theme 3D SVG studio engine."""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

from svg_studio import render_backdrop, render_studio_assets
from theme_presets import THEMES

CONFIG_PATH = ROOT / "profile.config.json"
ASSETS_DIR = ROOT / "assets"
RENDER_ROOT = ASSETS_DIR / "render"
README_PATH = ROOT / "README.md"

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

    assert abs(path[-1][0] - path[0][0]) + abs(path[-1][1] - path[0][1]) == 1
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
            f'fill="{fill}" fill-opacity="{fop}" stroke="{stroke}" stroke-opacity="0.48" stroke-width="0.7">{anim}</rect>'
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
        stroke_attr = f' stroke="{sstroke}" stroke-opacity="{"0.88" if is_head else "0.22"}" stroke-width="{"1.0" if is_head else "0.5"}"'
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
    backdrop = render_backdrop(theme, 880, 218, seed_salt=7)

    return f'''<svg width="880" height="218" viewBox="0 0 880 218" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="snk-title snk-desc">
  <title id="snk-title">Contributions Snake Game — {esc(theme["label"])}</title>
  <desc id="snk-desc">Animated auto-pathfinding snake eating {len(active_cells)} active contribution blocks across the 52-week GitHub calendar ({total_contribs} contributions).</desc>
  <defs>
    <clipPath id="snkClip"><rect x="1" y="1" width="878" height="216" rx="16"/></clipPath>
    <linearGradient id="snkBg" x1="0" y1="0" x2="880" y2="218" gradientUnits="userSpaceOnUse">
      <stop stop-color="{theme['bg0']}"/>
      <stop offset="0.52" stop-color="{theme['bg1']}"/>
      <stop offset="1" stop-color="{theme['bg2']}"/>
    </linearGradient>
    <linearGradient id="snkRim" x1="24" y1="52" x2="856" y2="188" gradientUnits="userSpaceOnUse">
      <stop stop-color="{theme['accent']}" stop-opacity="0.72"/>
      <stop offset="0.5" stop-color="{theme['accent2']}" stop-opacity="0.58"/>
      <stop offset="1" stop-color="{theme['highlight']}" stop-opacity="0.72"/>
    </linearGradient>
    <pattern id="snkGridBg" width="32" height="32" patternUnits="userSpaceOnUse">
      <path d="M32 0H0V32" stroke="{theme['accent']}" stroke-opacity="0.04"/>
    </pattern>
    <pattern id="emptyCells" width="{pitch}" height="{pitch}" patternUnits="userSpaceOnUse">
      <rect x="0" y="0" width="{cell}" height="{cell}" rx="2.5" fill="{none_fill}" fill-opacity="0.9" stroke="{none_stroke}" stroke-opacity="0.4" stroke-width="0.7"/>
    </pattern>
    <filter id="snkGlow" x="-80%" y="-80%" width="260%" height="260%">
      <feGaussianBlur stdDeviation="3.2" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  </defs>

  <g clip-path="url(#snkClip)">
    <rect width="880" height="218" fill="url(#snkBg)"/>
    <rect width="880" height="218" fill="url(#snkGridBg)"/>
    {backdrop}
  </g>
  <rect x="1" y="1" width="878" height="216" rx="16" stroke="{theme['border']}" stroke-width="1.5"/>

  <g font-family="Inter, Segoe UI, Arial, sans-serif">
    <circle cx="33" cy="29" r="4.5" fill="{theme['highlight']}" filter="url(#snkGlow)"/>
    <text x="47" y="34" fill="{theme['text_main']}" font-size="13.5" font-weight="800" letter-spacing="2">CONTRIBUTION SNAKE</text>

    <rect x="424" y="17" width="222" height="24" rx="12" fill="{theme['card']}" stroke="{theme['accent']}" stroke-opacity="0.5"/>
    <text x="535" y="33" text-anchor="middle" fill="{theme['text_sub']}" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11">SCORE: {total_contribs} · {len(active_cells)} CELLS</text>

    <rect x="656" y="17" width="200" height="24" rx="12" fill="{theme['card']}" stroke="{theme['accent2']}" stroke-opacity="0.55"/>
    <text x="756" y="33" text-anchor="middle" fill="{theme['highlight']}" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11">THEME: {esc(theme['label'])}</text>
  </g>

  <rect x="27" y="56" width="832" height="136" rx="14" fill="{theme['bg0']}" fill-opacity="0.85" stroke="{theme['border']}"/>
  <rect x="24" y="52" width="832" height="136" rx="14" fill="{theme['bg0']}" fill-opacity="0.88" stroke="url(#snkRim)" stroke-width="1.3"/>
  <line x1="42" y1="53" x2="838" y2="53" stroke="#FFFFFF" stroke-opacity="0.22" stroke-width="1"/>

  <g transform="translate({gx} {gy})">
    <rect x="0" y="0" width="{grid_w}" height="{grid_h}" fill="url(#emptyCells)"/>
    {"".join(blocks_svg)}
    {"".join(snake_svg)}
  </g>

  <g font-family="Inter, Segoe UI, Arial, sans-serif">
    <text x="28" y="205" fill="{theme['text_muted']}" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="10.8">365-DAY LIVE GRID  //  SHORTEST-PATH SOLVER ({T} STEPS · {dur:.1f}s LOOP)</text>

    <text x="734" y="205" fill="{theme['text_muted']}" font-size="10.5">Less</text>
    <rect x="762" y="196" width="10" height="10" rx="2.2" fill="{legend_colors[0]}" stroke="{theme['border']}"/>
    <rect x="775" y="196" width="10" height="10" rx="2.2" fill="{legend_colors[1]}"/>
    <rect x="788" y="196" width="10" height="10" rx="2.2" fill="{legend_colors[2]}"/>
    <rect x="801" y="196" width="10" height="10" rx="2.2" fill="{legend_colors[3]}"/>
    <rect x="814" y="196" width="10" height="10" rx="2.2" fill="{legend_colors[4]}"/>
    <text x="829" y="205" fill="{theme['text_muted']}" font-size="10.5">More</text>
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
    palette = theme["lang_palette"]
    hud_palette = theme["hud_langs"]
    for idx, (lname, lsize, _lcolor) in enumerate(langs[:5]):
        pct = (lsize / total_bytes) * 100.0
        bar_w = max(8.0, round(202.0 * pct / 100.0, 1))
        ry = 179 + idx * 20
        col = hud_palette.get(lname, palette[idx % len(palette)])
        lang_rows.append(f'''
    <text x="498" y="{ry+8}" fill="{theme['text_main']}" font-size="11.8" font-weight="600">{esc(lname)}</text>
    <rect x="586" y="{ry}" width="202" height="9" rx="4.5" fill="{theme['bg1']}" stroke="{theme['border']}" stroke-width="0.8"/>
    <rect x="586" y="{ry}" width="{bar_w}" height="9" rx="4.5" fill="{esc(col)}">
      <animate attributeName="opacity" values="0.82;1;0.82" keyTimes="0;0.5;1" dur="3.6s" begin="{idx*0.3:.1f}s" repeatCount="indefinite"/>
    </rect>
    <text x="838" y="{ry+8}" text-anchor="end" fill="{theme['text_sub']}" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11.5">{pct:.1f}%</text>''')

    legend_colors = [level_colors[k][0] for k in ("NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE")]
    footprint_label = "VERIFIED CODE FOOTPRINT" if (metrics["private_langs_live"] or metrics["private_langs_fallback"]) else "PUBLIC CODE FOOTPRINT"
    backdrop = render_backdrop(theme, 880, 304, seed_salt=6)

    return f'''<svg width="880" height="304" viewBox="0 0 880 304" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="tm-title tm-desc">
  <title id="tm-title">Real-Time GitHub &amp; Portfolio Telemetry — {esc(theme["label"])}</title>
  <desc id="tm-desc">Live metrics: {total_contribs} contributions, {cur_streak} day streak, {total_repos} total repos ({pub_repos} public, {priv_repos} private), portfolio {port_status}.</desc>
  <defs>
    <clipPath id="tmClip"><rect x="1" y="1" width="878" height="302" rx="16"/></clipPath>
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
      <path d="M32 0H0V32" stroke="{theme['accent']}" stroke-opacity="0.045"/>
    </pattern>
  </defs>

  <g clip-path="url(#tmClip)">
    <rect width="880" height="304" fill="url(#tmBg)"/>
    <rect width="880" height="304" fill="url(#tmGrid)"/>
    {backdrop}
  </g>
  <rect x="1" y="1" width="878" height="302" rx="16" stroke="{theme['border']}" stroke-width="1.5"/>

  <g font-family="Inter, Segoe UI, Arial, sans-serif">
    <circle cx="33" cy="31" r="4.5" fill="#22C55E"/>
    <circle cx="33" cy="31" r="4.5" fill="none" stroke="#22C55E" stroke-width="1.4">
      <animate attributeName="r" values="4.5;12" dur="2.4s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0.85;0" dur="2.4s" repeatCount="indefinite"/>
    </circle>
    <text x="48" y="36" fill="{theme['text_main']}" font-size="13.5" font-weight="800" letter-spacing="2">REAL-TIME GITHUB TELEMETRY</text>

    <rect x="436" y="19" width="206" height="24" rx="12" fill="{theme['card']}" stroke="{port_color}" stroke-opacity="0.55"/>
    <circle cx="450" cy="31" r="3.5" fill="{port_color}"/>
    <text x="460" y="35" fill="{theme['text_sub']}" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11">{port_text}</text>

    <rect x="652" y="19" width="202" height="24" rx="12" fill="{theme['card']}" stroke="{theme['border']}"/>
    <text x="753" y="35" text-anchor="middle" fill="{theme['text_muted']}" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11">SYNC: {sync_str} {tz_label}</text>
  </g>

  <g font-family="Inter, Segoe UI, Arial, sans-serif">
    <rect x="29" y="62" width="198" height="68" rx="12" fill="{theme['bevel1']}" stroke="{theme['accent']}" stroke-opacity="0.28"/>
    <rect x="26" y="58" width="198" height="68" rx="12" fill="{theme['card']}" stroke="{theme['accent']}" stroke-opacity="0.68" stroke-width="1.2"/>
    <text x="40" y="77" fill="{theme['accent']}" font-size="10.8" font-weight="800" letter-spacing="1.4">CONTRIBUTIONS (1Y)</text>
    <text x="40" y="102" fill="{theme['text_main']}" font-size="22" font-weight="800">{total_contribs}</text>
    <text x="40" y="118" fill="{theme['text_muted']}" font-size="11">{commits} commits · {prs} PRs</text>

    <rect x="239" y="62" width="198" height="68" rx="12" fill="{theme['bevel2']}" stroke="{theme['accent2']}" stroke-opacity="0.28"/>
    <rect x="236" y="58" width="198" height="68" rx="12" fill="{theme['card']}" stroke="{theme['accent2']}" stroke-opacity="0.68" stroke-width="1.2"/>
    <text x="250" y="77" fill="{theme['accent2']}" font-size="10.8" font-weight="800" letter-spacing="1.4">STREAK &amp; CADENCE</text>
    <text x="250" y="102" fill="{theme['text_main']}" font-size="22" font-weight="800">{cur_streak}d <tspan font-size="13" font-weight="600" fill="{theme['text_muted']}">/ {best_streak}d best</tspan></text>
    <text x="250" y="118" fill="{theme['text_muted']}" font-size="11">{active_days} active days this year</text>

    <rect x="449" y="62" width="198" height="68" rx="12" fill="{theme['bevel3']}" stroke="{theme['accent3']}" stroke-opacity="0.28"/>
    <rect x="446" y="58" width="198" height="68" rx="12" fill="{theme['card']}" stroke="{theme['accent3']}" stroke-opacity="0.68" stroke-width="1.2"/>
    <text x="460" y="77" fill="{theme['accent3']}" font-size="10.8" font-weight="800" letter-spacing="1.4">TOTAL ECOSYSTEM</text>
    <text x="460" y="102" fill="{theme['text_main']}" font-size="22" font-weight="800">{total_repos} <tspan font-size="13" font-weight="600" fill="{theme['text_muted']}">repos</tspan></text>
    <text x="460" y="118" fill="{theme['text_muted']}" font-size="11">{pub_repos} public · {priv_repos} private</text>

    <rect x="659" y="62" width="198" height="68" rx="12" fill="{theme['bevel4']}" stroke="{theme['highlight']}" stroke-opacity="0.28"/>
    <rect x="656" y="58" width="198" height="68" rx="12" fill="{theme['card']}" stroke="{theme['highlight']}" stroke-opacity="0.68" stroke-width="1.2"/>
    <text x="670" y="77" fill="{theme['highlight']}" font-size="10.8" font-weight="800" letter-spacing="1.4">LATEST RELEASE</text>
    <text x="670" y="102" fill="{theme['highlight']}" font-size="20" font-weight="800">{latest_tag}</text>
    <text x="670" y="118" fill="{theme['text_muted']}" font-size="11">{latest_repo} · {latest_date}</text>
  </g>

  <g font-family="Inter, Segoe UI, Arial, sans-serif">
    <rect x="26" y="140" width="442" height="144" rx="12" fill="{theme['bg0']}" fill-opacity="0.88" stroke="{theme['border']}" stroke-width="1.2"/>
    <text x="42" y="162" fill="{theme['text_sub']}" font-size="11.5" font-weight="800" letter-spacing="1.4">ACTIVITY MATRIX (20W)</text>

    <text x="336" y="162" fill="{theme['text_muted']}" font-size="10.5">Less</text>
    <rect x="366" y="153" width="10" height="10" rx="2" fill="{legend_colors[0]}" stroke="{theme['border']}"/>
    <rect x="379" y="153" width="10" height="10" rx="2" fill="{legend_colors[1]}"/>
    <rect x="392" y="153" width="10" height="10" rx="2" fill="{legend_colors[2]}"/>
    <rect x="405" y="153" width="10" height="10" rx="2" fill="{legend_colors[3]}"/>
    <rect x="418" y="153" width="10" height="10" rx="2" fill="{legend_colors[4]}"/>
    <text x="433" y="162" fill="{theme['text_muted']}" font-size="10.5">More</text>

    {"".join(cells)}

    <rect x="40" y="174" width="24" height="96" rx="4" fill="url(#scanSweep)">
      <animate attributeName="x" values="40;426;40" keyTimes="0;0.5;1" dur="7s" repeatCount="indefinite" calcMode="spline" keySplines="0.45 0 0.55 1;0.45 0 0.55 1"/>
    </rect>
  </g>

  <g font-family="Inter, Segoe UI, Arial, sans-serif">
    <rect x="482" y="140" width="372" height="144" rx="12" fill="{theme['bg0']}" fill-opacity="0.88" stroke="{theme['border']}" stroke-width="1.2"/>
    <text x="498" y="162" fill="{theme['text_sub']}" font-size="11.5" font-weight="800" letter-spacing="1.4">{footprint_label}</text>
    <text x="838" y="162" text-anchor="end" fill="{theme['text_muted']}" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="10.5">{esc(format_bytes(total_bytes))} analyzed</text>
    {"".join(lang_rows)}
  </g>
</svg>
'''


def replace_marker(text: str, name: str, body: str) -> str:
    s = f"<!-- {name}_START -->"
    e = f"<!-- {name}_END -->"
    if s not in text or e not in text:
        return text
    pat = re.compile(re.escape(s) + r".*?" + re.escape(e), flags=re.DOTALL)
    return pat.sub(f"{s}\n{body}\n{e}", text)


def update_readme(metrics: dict, cfg: dict, theme: dict, render_rel: str) -> None:
    readme = README_PATH.read_text(encoding="utf-8")

    # 0. Rewrite all local asset image src paths to the unique cache-busted render folder
    local_svgs = [
        "hero.svg",
        "solar-system.svg",
        "btn-portfolio.svg",
        "btn-repos.svg",
        "btn-email.svg",
        "btn-theme.svg",
        "stickers.svg",
        "telemetry-live.svg",
        "snake-premium.svg",
        "layers-3d.svg",
        "workflow.svg",
        "footer.svg",
    ]
    for fname in local_svgs:
        readme = re.sub(
            rf'\./assets/(?:render/[^/]+/)?{re.escape(fname)}(?:\?[^"]*)?',
            f"./{render_rel}/{fname}",
            readme,
        )

    # 1. Live Snapshot
    rows = []
    for rel in metrics["showcase_details"]:
        tag = rel["tag"] or "main"
        pushed = rel["pushed"][:10] if rel["pushed"] else "-"
        rows.append(f"| **[{rel['name']}]({rel['url']})** | `{rel['lang']}` | `{tag}` | `{pushed}` |")
    table = "\n".join([
        "| Public Showcase Repo | Language | Latest Release | Last Pushed |",
        "| --- | --- | --- | --- |",
        *rows,
    ])
    priv_mode = "live API" if metrics["private_live"] else "verified baseline"
    snapshot_body = (
        f"<p align=\"center\">\n"
        f"  <sub>🟢 <b>Live Synced:</b> <code>{metrics['sync_str']} {metrics['tz_label']}</code> · "
        f"<b>Theme:</b> <code>{theme['name']}</code> · "
        f"<b>Repos:</b> <code>{metrics['total_repos']} ({metrics['pub_repos']} pub · {metrics['priv_repos']} priv)</code> · "
        f"<b>Portfolio:</b> <code>{metrics['port_status']}</code> · "
        f"<b>Latest Ship:</b> <a href=\"{metrics['latest_url']}\"><code>{metrics['latest_repo']} {metrics['latest_tag']}</code></a></sub>\n"
        f"</p>\n\n"
        f"<details>\n"
        f"  <summary><b>📡 Live Ecosystem Snapshot &amp; Release Feed</b> <sub>({metrics['pub_repos']} public · {metrics['priv_repos']} private [{priv_mode}] · auto-updated every 6h)</sub></summary>\n\n"
        f"{table}\n\n"
        f"</details>"
    )
    readme = replace_marker(readme, "LIVE_SNAPSHOT", snapshot_body)

    # 2. Private Showcase
    prows = []
    for item in cfg.get("private_showcase", []):
        access = (
            f"[{item['link_label']}]({item['link_url']})"
            if item.get("link_url")
            else f"`{item.get('link_label', 'Closed Source')}`"
        )
        prows.append(f"| **`{item['name']}`** | {item['focus']} | `{item['stack']}` | {access} |")
    ptable = "\n".join([
        "| Private Project | Focus | Stack | Access / Distribution |",
        "| --- | --- | --- | --- |",
        *prows,
    ])
    readme = replace_marker(readme, "PRIVATE_SHOWCASE", ptable)

    # 3. Theme Studio Gallery & 1-Click Switcher
    trows = []
    for tname, t in THEMES.items():
        status = "**Active ✓**" if tname == theme["name"] else "Available"
        trows.append(f"| `{tname}` | **{t['label']}** | {t['tagline']} | {status} |")
    ttable = "\n".join([
        "| Theme ID | Name | Visual Style | Status |",
        "| --- | --- | --- | --- |",
        *trows,
    ])
    theme_body = (
        f"<details>\n"
        f"  <summary><b>🎨 Theme Studio — 6 Full Designs &amp; 1-Click Switcher</b> <sub>(Active: <code>{theme['label']}</code> · <a href=\"https://github.com/mahdi2372/mahdi2372/actions/workflows/update-profile.yml\">Switch Theme via Actions</a>)</sub></summary>\n\n"
        f"Switch the entire profile aesthetic (hero 3D scene, stickers, live telemetry HUD, snake arena, architecture stack, workflow &amp; buttons) in **1 click**: open [**Actions → Update Real-Time Telemetry → Run workflow**](https://github.com/mahdi2372/mahdi2372/actions/workflows/update-profile.yml) and pick any theme from the dropdown (or edit `\"theme\"` in `profile.config.json`).\n\n"
        f"{ttable}\n\n"
        f"</details>"
    )
    readme = replace_marker(readme, "THEME_STUDIO", theme_body)

    README_PATH.write_text(readme, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--theme", default="", help="Override active theme name")
    parser.add_argument("--save-theme", action="store_true", help="Persist --theme into profile.config.json")
    args = parser.parse_args()

    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    chosen = args.theme.strip() or cfg.get("theme", "cosmic-universe")
    if chosen not in THEMES:
        raise SystemExit(f"Unknown theme '{chosen}'. Valid: {', '.join(THEMES)}")

    if args.save_theme and cfg.get("theme") != chosen:
        cfg["theme"] = chosen
        CONFIG_PATH.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")

    theme = THEMES[chosen]
    login = cfg["username"]
    primary_tok, priv_tok = get_tokens()

    res = http_json(
        "https://api.github.com/graphql",
        primary_tok,
        {"query": PUBLIC_QUERY, "variables": {"login": login}},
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

    sorted_langs = sorted([(k, v[0], v[1]) for k, v in lang_totals.items()], key=lambda x: -x[1])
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

    # Clean previous render folders and write a unique cache-busted bundle folder
    # so GitHub Fastly/browser max-age=300 cache updates instantaneously on switch.
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d%H%M%S")
    bundle_name = f"{theme['name']}-{stamp}"
    bundle_dir = RENDER_ROOT / bundle_name
    if RENDER_ROOT.exists():
        shutil.rmtree(RENDER_ROOT)
    bundle_dir.mkdir(parents=True, exist_ok=True)
    for legacy in ASSETS_DIR.glob("*.svg"):
        legacy.unlink()

    render_studio_assets(theme, bundle_dir)

    telemetry_out = render_telemetry_svg(metrics, theme)
    ET.fromstring(telemetry_out)
    (bundle_dir / "telemetry-live.svg").write_text(telemetry_out, encoding="utf-8")

    snake_out = render_snake_svg(all_weeks, cal["totalContributions"], theme)
    ET.fromstring(snake_out)
    (bundle_dir / "snake-premium.svg").write_text(snake_out, encoding="utf-8")

    update_readme(metrics, cfg, theme, f"assets/render/{bundle_name}")
    print(f"Rendered theme={theme['name']} ({theme['label']}) -> assets/render/{bundle_name} | {total_repos} repos | {metrics['sync_str']} {metrics['tz_label']}")


if __name__ == "__main__":
    main()
