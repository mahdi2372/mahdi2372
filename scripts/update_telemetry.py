#!/usr/bin/env python3
"""Real-time GitHub & portfolio telemetry fetcher and 3D glass SVG renderer."""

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
README_PATH = ROOT / "README.md"

GRAPHQL_QUERY = """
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


def get_token() -> str:
    for env_key in ("GH_PROFILE_TOKEN", "GITHUB_TOKEN", "GH_TOKEN"):
        val = os.environ.get(env_key, "").strip()
        if val:
            return val
    try:
        return subprocess.check_output(["gh", "auth", "token"], text=True).strip()
    except Exception:
        return ""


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

    # Prefer IPv4 when local dual-stack IPv6 stalls, cleanly falling back to default getaddrinfo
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


def render_telemetry_svg(metrics: dict) -> str:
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
    pub_repos = metrics["pub_repos"]
    total_releases = metrics["total_releases"]
    total_stars = metrics["total_stars"]
    latest_tag = esc(metrics["latest_tag"])
    latest_repo = esc(metrics["latest_repo"])
    latest_date = esc(metrics["latest_date"])

    # Build 20-week heatmap matrix
    weeks = metrics["weeks"]
    level_colors = {
        "NONE": ("#0F172A", "0.95", "#1E293B"),
        "FIRST_QUARTILE": ("#164E63", "0.95", "#0891B2"),
        "SECOND_QUARTILE": ("#0891B2", "0.95", "#06B6D4"),
        "THIRD_QUARTILE": ("#06B6D4", "0.95", "#67E8F9"),
        "FOURTH_QUARTILE": ("#C9FF63", "0.98", "#ECFCCB"),
    }
    cells = []
    for wi, week in enumerate(weeks):
        x = round(42 + wi * 20.4, 1)
        for di, day in enumerate(week["contributionDays"][:7]):
            y = round(176 + di * 13.6, 1)
            fill, fop, stroke = level_colors.get(day["contributionLevel"], level_colors["NONE"])
            cells.append(
                f'<rect x="{x}" y="{y}" width="15" height="10.5" rx="2.6" '
                f'fill="{fill}" fill-opacity="{fop}" stroke="{stroke}" stroke-opacity="0.35" stroke-width="0.7"/>'
            )

    # Language bars (top 5)
    langs = metrics["top_langs"]
    total_bytes = max(1, metrics["total_lang_bytes"])
    lang_rows = []
    palette = ["#06B6D4", "#8B5CF6", "#38BDF8", "#22C55E", "#C9FF63"]
    for idx, (lname, lsize, lcolor) in enumerate(langs[:5]):
        pct = (lsize / total_bytes) * 100.0
        bar_w = max(8.0, round(202.0 * pct / 100.0, 1))
        ry = 179 + idx * 20
        hud_palette = {"Python": "#38BDF8", "C#": "#A78BFA", "JavaScript": "#FACC15", "TypeScript": "#60A5FA", "Java": "#FB923C", "C++": "#F472B6", "C": "#94A3B8", "PowerShell": "#22D3EE", "Kotlin": "#C084FC"}
        col = hud_palette.get(lname, palette[idx % len(palette)])
        lang_rows.append(f'''
    <text x="498" y="{ry+8}" fill="#E2E8F0" font-size="11.8" font-weight="600">{esc(lname)}</text>
    <rect x="586" y="{ry}" width="202" height="9" rx="4.5" fill="#0F172A" stroke="#1E293B" stroke-width="0.8"/>
    <rect x="586" y="{ry}" width="{bar_w}" height="9" rx="4.5" fill="{esc(col)}">
      <animate attributeName="opacity" values="0.82;1;0.82" keyTimes="0;0.5;1" dur="3.6s" begin="{idx*0.3:.1f}s" repeatCount="indefinite"/>
    </rect>
    <text x="838" y="{ry+8}" text-anchor="end" fill="#94A3B8" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11.5">{pct:.1f}%</text>''')

    return f'''<svg width="880" height="304" viewBox="0 0 880 304" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="tm-title tm-desc">
  <title id="tm-title">Real-Time GitHub &amp; Portfolio Telemetry</title>
  <desc id="tm-desc">Live metrics synced via GitHub Actions: {total_contribs} contributions, {cur_streak} day streak, {pub_repos} public repos, portfolio {port_status}.</desc>
  <defs>
    <clipPath id="tmClip">
      <rect x="1" y="1" width="878" height="302" rx="16"/>
    </clipPath>
    <linearGradient id="tmBg" x1="0" y1="0" x2="880" y2="304" gradientUnits="userSpaceOnUse">
      <stop stop-color="#060A14"/>
      <stop offset="0.52" stop-color="#0D1526"/>
      <stop offset="1" stop-color="#111827"/>
    </linearGradient>
    <linearGradient id="scanSweep" x1="0" y1="0" x2="1" y2="0">
      <stop stop-color="#06B6D4" stop-opacity="0"/>
      <stop offset="0.5" stop-color="#06B6D4" stop-opacity="0.24"/>
      <stop offset="1" stop-color="#06B6D4" stop-opacity="0"/>
    </linearGradient>
    <pattern id="tmGrid" width="32" height="32" patternUnits="userSpaceOnUse">
      <path d="M32 0H0V32" stroke="#94A3B8" stroke-opacity="0.05"/>
    </pattern>
  </defs>

  <g clip-path="url(#tmClip)">
    <rect width="880" height="304" fill="url(#tmBg)"/>
    <rect width="880" height="304" fill="url(#tmGrid)"/>
  </g>
  <rect x="1" y="1" width="878" height="302" rx="16" stroke="#1E293B" stroke-width="1.5"/>

  <!-- Header & Live Sync Pills -->
  <g font-family="Inter, Segoe UI, Arial, sans-serif">
    <circle cx="33" cy="31" r="4.5" fill="#22C55E"/>
    <circle cx="33" cy="31" r="4.5" fill="none" stroke="#22C55E" stroke-width="1.4">
      <animate attributeName="r" values="4.5;12" dur="2.4s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0.85;0" dur="2.4s" repeatCount="indefinite"/>
    </circle>
    <text x="48" y="36" fill="#E2E8F0" font-size="13.5" font-weight="800" letter-spacing="2">REAL-TIME GITHUB TELEMETRY</text>

    <rect x="436" y="19" width="206" height="24" rx="12" fill="#0B1324" stroke="{port_color}" stroke-opacity="0.55"/>
    <circle cx="450" cy="31" r="3.5" fill="{port_color}"/>
    <text x="460" y="35" fill="#CBD5E1" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11">{port_text}</text>

    <rect x="652" y="19" width="202" height="24" rx="12" fill="#0B1324" stroke="#334155"/>
    <text x="753" y="35" text-anchor="middle" fill="#94A3B8" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11">SYNC: {sync_str} {tz_label}</text>
  </g>

  <!-- 4 Elevated 3D Glass KPI Cards -->
  <g font-family="Inter, Segoe UI, Arial, sans-serif">
    <!-- KPI 1 -->
    <rect x="29" y="62" width="198" height="68" rx="12" fill="#083344" stroke="#06B6D4" stroke-opacity="0.28"/>
    <rect x="26" y="58" width="198" height="68" rx="12" fill="#0B1324" stroke="#06B6D4" stroke-opacity="0.68" stroke-width="1.2"/>
    <text x="40" y="77" fill="#06B6D4" font-size="10.8" font-weight="800" letter-spacing="1.4">CONTRIBUTIONS (1Y)</text>
    <text x="40" y="102" fill="#F8FAFC" font-size="22" font-weight="800">{total_contribs}</text>
    <text x="40" y="118" fill="#94A3B8" font-size="11">{commits} commits · {prs} PRs</text>

    <!-- KPI 2 -->
    <rect x="239" y="62" width="198" height="68" rx="12" fill="#2E1065" stroke="#8B5CF6" stroke-opacity="0.28"/>
    <rect x="236" y="58" width="198" height="68" rx="12" fill="#0B1324" stroke="#8B5CF6" stroke-opacity="0.68" stroke-width="1.2"/>
    <text x="250" y="77" fill="#A78BFA" font-size="10.8" font-weight="800" letter-spacing="1.4">STREAK &amp; CADENCE</text>
    <text x="250" y="102" fill="#F8FAFC" font-size="22" font-weight="800">{cur_streak}d <tspan font-size="13" font-weight="600" fill="#94A3B8">/ {best_streak}d best</tspan></text>
    <text x="250" y="118" fill="#94A3B8" font-size="11">{active_days} active days this year</text>

    <!-- KPI 3 -->
    <rect x="449" y="62" width="198" height="68" rx="12" fill="#0C4A6E" stroke="#0EA5E9" stroke-opacity="0.28"/>
    <rect x="446" y="58" width="198" height="68" rx="12" fill="#0B1324" stroke="#0EA5E9" stroke-opacity="0.68" stroke-width="1.2"/>
    <text x="460" y="77" fill="#38BDF8" font-size="10.8" font-weight="800" letter-spacing="1.4">PUBLIC ECOSYSTEM</text>
    <text x="460" y="102" fill="#F8FAFC" font-size="22" font-weight="800">{pub_repos} <tspan font-size="13" font-weight="600" fill="#94A3B8">repos</tspan></text>
    <text x="460" y="118" fill="#94A3B8" font-size="11">{total_releases} showcase releases · {total_stars}★</text>

    <!-- KPI 4 -->
    <rect x="659" y="62" width="198" height="68" rx="12" fill="#052E16" stroke="#22C55E" stroke-opacity="0.28"/>
    <rect x="656" y="58" width="198" height="68" rx="12" fill="#0B1324" stroke="#22C55E" stroke-opacity="0.68" stroke-width="1.2"/>
    <text x="670" y="77" fill="#22C55E" font-size="10.8" font-weight="800" letter-spacing="1.4">LATEST RELEASE</text>
    <text x="670" y="102" fill="#C9FF63" font-size="20" font-weight="800">{latest_tag}</text>
    <text x="670" y="118" fill="#94A3B8" font-size="11">{latest_repo} · {latest_date}</text>
  </g>

  <!-- Bottom Left: 20-Week Glowing Activity Matrix -->
  <g font-family="Inter, Segoe UI, Arial, sans-serif">
    <rect x="26" y="140" width="442" height="144" rx="12" fill="#080D1A" stroke="#1E293B" stroke-width="1.2"/>
    <text x="42" y="162" fill="#CBD5E1" font-size="11.5" font-weight="800" letter-spacing="1.4">ACTIVITY MATRIX (20W)</text>

    <text x="336" y="162" fill="#64748B" font-size="10.5">Less</text>
    <rect x="366" y="153" width="10" height="10" rx="2" fill="#0F172A" stroke="#1E293B"/>
    <rect x="379" y="153" width="10" height="10" rx="2" fill="#164E63"/>
    <rect x="392" y="153" width="10" height="10" rx="2" fill="#0891B2"/>
    <rect x="405" y="153" width="10" height="10" rx="2" fill="#06B6D4"/>
    <rect x="418" y="153" width="10" height="10" rx="2" fill="#C9FF63"/>
    <text x="433" y="162" fill="#64748B" font-size="10.5">More</text>

    {"".join(cells)}

    <!-- Smooth radar scan sweep across matrix -->
    <rect x="40" y="174" width="24" height="96" rx="4" fill="url(#scanSweep)">
      <animate attributeName="x" values="40;426;40" keyTimes="0;0.5;1" dur="7s" repeatCount="indefinite" calcMode="spline" keySplines="0.45 0 0.55 1;0.45 0 0.55 1"/>
    </rect>
  </g>

  <!-- Bottom Right: Verified Code Footprint -->
  <g font-family="Inter, Segoe UI, Arial, sans-serif">
    <rect x="482" y="140" width="372" height="144" rx="12" fill="#080D1A" stroke="#1E293B" stroke-width="1.2"/>
    <text x="498" y="162" fill="#CBD5E1" font-size="11.5" font-weight="800" letter-spacing="1.4">ORIGINAL CODE FOOTPRINT</text>
    <text x="838" y="162" text-anchor="end" fill="#64748B" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="10.5">{esc(format_bytes(total_bytes))} analyzed</text>
    {"".join(lang_rows)}
  </g>
</svg>
'''


def update_readme_snapshot(metrics: dict) -> None:
    readme = README_PATH.read_text(encoding="utf-8")
    start_marker = "<!-- LIVE_SNAPSHOT_START -->"
    end_marker = "<!-- LIVE_SNAPSHOT_END -->"
    if start_marker not in readme or end_marker not in readme:
        return

    rows = []
    for rel in metrics["showcase_details"]:
        tag = rel["tag"] or "main"
        pushed = rel["pushed"][:10] if rel["pushed"] else "-"
        rows.append(
            f"| **[{rel['name']}]({rel['url']})** | `{rel['lang']}` | `{tag}` | `{pushed}` |"
        )
    table = "\n".join([
        "| Showcase Repo | Language | Latest Release | Last Pushed |",
        "| --- | --- | --- | --- |",
        *rows,
    ])
    snapshot_block = (
        f"{start_marker}\n"
        f"<p align=\"center\">\n"
        f"  <sub>🟢 <b>Live Telemetry Synced:</b> <code>{metrics['sync_str']} {metrics['tz_label']}</code> · "
        f"<b>Portfolio:</b> <code>{metrics['port_status']}</code> · "
        f"<b>365d Contributions:</b> <code>{metrics['total_contribs']}</code> · "
        f"<b>Latest Ship:</b> <a href=\"{metrics['latest_url']}\"><code>{metrics['latest_repo']} {metrics['latest_tag']}</code></a></sub>\n"
        f"</p>\n\n"
        f"<details>\n"
        f"  <summary><b>📡 Live Showcase Telemetry &amp; Release Feed</b> <sub>(auto-updated by GitHub Actions every 6h)</sub></summary>\n\n"
        f"{table}\n\n"
        f"</details>\n"
        f"{end_marker}"
    )

    pattern = re.compile(
        re.escape(start_marker) + r".*?" + re.escape(end_marker),
        flags=re.DOTALL,
    )
    README_PATH.write_text(pattern.sub(snapshot_block, readme), encoding="utf-8")


def main() -> None:
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    login = cfg["username"]
    token = get_token()

    res = http_json(
        "https://api.github.com/graphql",
        token,
        {"query": GRAPHQL_QUERY, "variables": {"login": login}},
    )
    user = res["data"]["user"]
    cc = user["contributionsCollection"]
    cal = cc["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    cur_streak, best_streak, active_days = compute_streaks(days)

    weeks_n = int(cfg.get("heatmap_weeks", 20))
    recent_weeks = cal["weeks"][-weeks_n:]

    exclude = set(cfg.get("exclude_repos_from_langs", []))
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
        "pub_repos": user["repositories"]["totalCount"],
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

    svg_out = render_telemetry_svg(metrics)
    ET.fromstring(svg_out)  # verify valid XML before writing
    TELEMETRY_SVG.write_text(svg_out, encoding="utf-8")
    update_readme_snapshot(metrics)
    print(f"Updated telemetry-live.svg & README snapshot ({metrics['sync_str']} {metrics['tz_label']})")


if __name__ == "__main__":
    main()
