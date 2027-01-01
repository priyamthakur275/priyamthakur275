#!/usr/bin/env python3
"""Draw the header, project entries, calendar and contribution snake.

Standard library only. Text is drawn as outlines, so it looks the same everywhere.

    python3 scripts/cards.py --fetch USERNAME    refresh assets/data.json from GitHub
    python3 scripts/cards.py --header --projects draw from saved data, no network
    python3 scripts/cards.py --calendar --snake
"""
import argparse
import datetime as dt
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

ASSETS = Path(__file__).resolve().parent.parent / "assets"
DIST = ASSETS.parent / "dist"  # the snake goes to the output branch, not main
ZONE = os.environ.get("config_timezone", "Asia/Kolkata")


def load(name):
    return json.loads((ASSETS / name).read_text(encoding="utf-8"))


THEME = load("theme.json")
ACCENT = THEME["accent"]
FACES = load("glyphs.json")["faces"]


# ---------------------------------------------------------------- drawing

def num(n):
    return f"{n:.2f}".rstrip("0").rstrip(".")


def width(s, size, face="text", track=0):
    g = FACES[face]
    return sum(g.get(c, g["?"])[0] for c in s) * size / 1000 + track * max(len(s) - 1, 0)


def wrap(s, size, limit, face="text"):
    lines, line = [], ""
    for word in s.split():
        trial = f"{line} {word}".strip()
        if line and width(trial, size, face) > limit:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + [line]


class Svg:
    """A small SVG writer that stores each letter shape once."""

    def __init__(self, w, h, title, theme):
        self.w, self.h, self.title, self.c = w, h, title, THEME[theme]
        self.used, self.body, self.css = set(), [], ""

    def add(self, s):
        self.body.append(s)

    def text(self, x, y, s, size, fill, face="text", anchor="start", track=0):
        w = width(s, size, face, track)
        x -= {"start": 0, "middle": w / 2, "end": w}[anchor]
        k, pen, out, g = size / 1000, 0, [], FACES[face]
        for ch in s:
            ch = ch if ch in g else "?"
            adv, d = g[ch]
            if d:
                self.used.add((face, ch))
                out.append(f'<use href="#{face[0]}{ord(ch)}" x="{num(pen)}"/>')
            pen += adv + track / k
        self.add(f'<g transform="translate({num(x)} {num(y)}) scale({num(k * 1000)}e-3)" fill="{fill}">{"".join(out)}</g>')
        return w

    def rect(self, x, y, w, h, fill="none", stroke="none", sw=1, rx=0, extra=""):
        self.add(f'<rect x="{num(x)}" y="{num(y)}" width="{num(w)}" height="{num(h)}" rx="{num(rx)}" fill="{fill}"'
                 + (f' stroke="{stroke}" stroke-width="{num(sw)}"' if stroke != "none" else "") + f"{extra}/>")

    def line(self, x1, y1, x2, y2, stroke, sw=1):
        self.add(f'<path d="M{num(x1)} {num(y1)}L{num(x2)} {num(y2)}" stroke="{stroke}" stroke-width="{num(sw)}"/>')

    def save(self, name, folder=ASSETS):
        defs = "".join(f'<path id="{f[0]}{ord(c)}" d="{FACES[f][c][1]}"/>' for f, c in sorted(self.used))
        style = f"<style>{self.css}</style>" if self.css else ""
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{num(self.w)}" height="{num(self.h)}" '
               f'viewBox="0 0 {num(self.w)} {num(self.h)}" role="img"><title>{escape(self.title)}</title>'
               f'{style}<defs>{defs}</defs>{"".join(self.body)}</svg>\n')
        path = folder / f"{name}.svg"
        path.write_text(svg, encoding="utf-8", newline="\n")
        print(f"  {path.name}  {len(svg) // 1024} KB")


def both(draw, name, folder=ASSETS):
    for theme in ("dark", "light"):
        draw(theme).save(f"{name}-{theme}", folder)


# ---------------------------------------------------------------- header

def engrave(art, theme):
    """Turn portrait.json into one path, 10000 units wide: a ribbon per line, broken where it is empty."""
    o, cols = art[theme], art["cols"]
    step_x, step_y, out = 1000 / (cols - 1), 1000 * art["height"] / len(art["lines"]), []
    for r, line in enumerate(art["lines"]):
        y = (r + 0.5) * step_y
        for run in re.finditer(r"\d{2,}", line):
            tone = [int(n) / 9 for n in run[0]]
            half = [(o["low"] + (o["high"] - o["low"]) * (v if theme == "dark" else 1 - v) ** o["gamma"]) * step_y / 2
                    for v in tone]
            half[0] = half[-1] = 0.5
            edge = [(run.start() + k) * step_x for k in range(len(half))]
            ring = list(zip(edge, (y - h for h in half))) + list(zip(edge, (y + h for h in half)))[::-1]
            points = [(round(px * 10), round(py * 10)) for px, py in ring]
            out.append("M%d %dl" % points[0] + " ".join(f"{b[0] - a[0]} {b[1] - a[1]}" for a, b in zip(points, points[1:])) + "z")
    return "".join(out).replace(" -", "-")


def header(theme, narrow):
    p = load("profile.json")
    art = load("portrait.json")
    today = dt.datetime.now(ZoneInfo(ZONE))
    w = 390 if narrow else 788
    pw = 168 if narrow else 232
    ph = pw * art["height"]
    left = 0 if narrow else pw + 40
    top = ph + 62 if narrow else 64
    size = 50 if narrow else 66
    lines = wrap(p["statement"], 17 if narrow else 18, w - left)
    lead = 24
    facts_y = top + 30 + lead * len(lines) + 22
    facts = [(key, wrap(value, 14.5, w - left - 92)) for key, value in p["facts"]]
    h = max(facts_y + sum(8 + 18 * len(v) for _, v in facts) + 6, ph + (0 if narrow else 4))
    s = Svg(w, h, f'{p["name"]}. {p["statement"]}', theme)
    c = s.c
    oy = 0 if narrow else h - ph
    s.add(f'<path transform="translate(0 {num(oy)}) scale({pw / 10000:.5f})" d="{engrave(art, theme)}" fill="{c["text"]}"/>')
    s.line(0, oy + ph - 0.5, pw, oy + ph - 0.5, c["text"], 1)
    s.text(left - 2, top, p["name"], size, c["text"], "head")
    for i, line in enumerate(lines):
        s.text(left, top + 34 + i * lead, line, 17 if narrow else 18, c["text"])
    y = facts_y
    for key, value in facts:
        s.line(left, y, w, y, c["line"])
        s.text(left, y + 18, key, 14.5, c["muted"])
        for i, line in enumerate(value):
            s.text(left + 92, y + 18 + i * 18, line, 14.5, c["text"])
        y += 8 + 18 * len(value)
    sx, sy = (w - 74, ph - 40) if narrow else (w - 62, 36)
    date = f"{today.day} {today:%b %Y}".upper()
    s.add(f'<g transform="translate({num(sx)} {num(sy)}) rotate(-8)">')
    s.rect(-58, -25, 116, 50, stroke=ACCENT, sw=2.5, rx=5)
    s.text(0, -5, "REDRAWN", 15, ACCENT, "head", "middle", 1.6)
    s.text(0, 15, date, 18, ACCENT, "head", "middle", 0.6)
    s.add("</g>")
    return s


# ---------------------------------------------------------------- project entries

def gauge(s, g, x, y, w):
    c = s.c
    if g["kind"] == "cells":
        n, gap = g["of"], 3 if g["of"] > 24 else 5
        cell = (w - gap * (n - 1)) / n
        for i in range(n):
            s.rect(x + i * (cell + gap), y, cell, 14, ACCENT if i < g["value"] else c["empty"], rx=1.5)
        return
    if g["kind"] == "split":
        total, left = sum(n for n, _ in g["parts"]), x
        for i, (n, label) in enumerate(g["parts"]):
            wide = (w - 5 * (len(g["parts"]) - 1)) * n / total
            s.rect(left, y, wide, 14, ACCENT if i == 0 else c["muted"], rx=1.5)
            s.text(left, y + 29, f"{n} {label}", 12, c["muted"])
            left += wide + 5
        return
    lo, hi = g["scale"]
    at = lambda v: x + (v - lo) / (hi - lo) * w
    s.line(x, y + 9, x + w, y + 9, c["line"], 2)
    for v in g["ticks"]:
        s.line(at(v), y + 4, at(v), y + 14, c["muted"], 1)
        edge = "start" if v == lo else "end" if v == hi else "middle"
        s.text(at(v), y + 29, f"{v:g}", 12, c["muted"], anchor=edge)
    if "range" in g:
        a, b = g["range"]
        s.rect(at(a), y + 4, at(b) - at(a), 10, ACCENT, rx=2, extra=' fill-opacity=".38"')
    if "compare" in g:
        s.rect(at(g["compare"]) - 1.5, y, 3, 18, c["text"], rx=1)
    s.rect(at(g["value"]) - 2, y - 1, 4, 20, ACCENT, rx=1)


def entry(theme, p, repo):
    w, h, pad = 390, 236, 22
    s = Svg(w, h + 10, f'{p["name"]}: {p["figure"]} {p["means"]}', theme)
    c = s.c
    s.rect(0.5, 0.5, w - 1, h - 1, c["card"], c["line"], rx=6)
    s.text(pad, 40, p["name"], 25, c["text"], "head")
    s.line(pad, 54, w - pad, 54, c["line"])
    fw = s.text(pad - 1, 109, p["figure"], 52, ACCENT, "head")
    x = pad + fw + 15
    lines = wrap(p["means"], 14.5, w - pad - x)
    if len(lines) > 3:
        sys.exit(f'{p["repo"]}: shorten "means", it needs {len(lines)} lines')
    y = 90 - (len(lines) - 1) * 9.5 + 5
    for i, line in enumerate(lines):
        s.text(x, y + i * 19, line, 14.5, c["text"])
    gauge(s, p["gauge"], pad, 140, w - 2 * pad)
    s.line(pad, 190, w - pad, 190, c["line"])
    pushed = dt.date.fromisoformat(repo["pushed"])
    s.text(pad, 214, p.get("stack") or repo["lang"], 13, c["muted"])
    s.text(w - pad, 214, f"Last change {pushed.day} {pushed:%b %Y}", 13, c["muted"], anchor="end")
    return s


def projects(data):
    repos = {r["name"]: r for r in data["repos"]}
    for p in load("projects.json")["projects"]:
        both(lambda t: entry(t, p, repos[p["repo"]]), f'entry-{p["repo"].lower()}')


# ---------------------------------------------------------------- calendar

def shade(hex_, k):
    """k below 1 darkens, above 1 lightens."""
    rgb = [int(hex_[i:i + 2], 16) for i in (1, 3, 5)]
    rgb = [n * k if k <= 1 else n + (255 - n) * (k - 1) for n in rgb]
    return "#" + "".join(f"{round(min(255, max(0, n))):02x}" for n in rgb)


def weeks(days):
    out, first = [], dt.date.fromisoformat(days[0][0])
    col = [None] * ((first.weekday() + 1) % 7)
    for date, count in days:
        col.append((date, count))
        if len(col) == 7:
            out.append(col)
            col = []
    return out + ([col + [None] * (7 - len(col))] if col else [])


def runs(days):
    best = run = 0
    for _, n in days:
        run = run + 1 if n else 0
        best = max(best, run)
    return best


def calendar(theme, data, narrow):
    days = data["days"]
    wk = weeks(days)
    began = next((i for i, col in enumerate(wk) if any(d and d[1] for d in col)), 0)
    wk = wk[-27:] if narrow else wk[min(max(began - 1, 0), len(wk) - 27):]
    w = 390 if narrow else 788
    ax = w / (len(wk) + 7)
    ay, rise = ax * 0.36, 78 if narrow else 96
    top = 108 if narrow else 62
    h = top + (len(wk) + 7) * ay + 12 + (64 if narrow else 6)
    shown = [d for col in wk for d in col if d]
    total, active, peak = sum(n for _, n in days), sum(1 for _, n in days if n), max(days, key=lambda d: d[1])
    s = Svg(w, h, f"{total} contributions in the last year on {active} days", theme)
    c, tall = s.c, math.sqrt(max(n for _, n in shown) or 1)
    for i, col in enumerate(wk):
        for j, day in enumerate(col):
            if not day:
                continue
            n = day[1]
            z = rise * math.sqrt(n) / tall if n else 0
            x, y = (i - j + 7) * ax, top + (i + j) * ay
            g = 0.44
            a, b = ax * 2 * g, ay * 2 * g
            tone = ACCENT if n else c["empty"]
            pts = lambda q: " ".join(f"{num(px)},{num(py)}" for px, py in q)
            cy = y - z
            if z:
                s.add(f'<polygon points="{pts([(x - a, cy), (x, cy + b), (x, y + b), (x - a, y)])}" fill="{shade(tone, .74)}"/>'
                      f'<polygon points="{pts([(x + a, cy), (x, cy + b), (x, y + b), (x + a, y)])}" fill="{shade(tone, .55)}"/>')
            s.add(f'<polygon points="{pts([(x, cy - b), (x + a, cy), (x, cy + b), (x - a, cy)])}" fill="{tone}"/>')
    d = dt.date.fromisoformat(peak[0])
    since = dt.date.fromisoformat(next((day for day, n in days if n), days[0][0]))
    tiles = [(f"{total:,}", f"contributions since {since:%B %Y}"), (str(active), "active days"),
             (str(runs(days)), "days in the longest run"), (str(peak[1]), f"on {d.day} {d:%b}, the busiest day")]
    if narrow:
        for (fig, lab), (x, y) in zip(tiles, [(0, 30), (0, 74), (0, h - 48), (0, h - 8)]):
            f = s.text(x, y, fig, 34, c["text"], "head")
            s.text(x + f + 9, y - 2, lab, 14, c["muted"])
    else:
        for (fig, lab), (x, y, a) in zip(tiles, [(w, 34, "end"), (w, 84, "end"), (0, h - 58, "start"), (0, h - 8, "start")]):
            lw = width(lab, 14.5)
            if a == "end":
                s.text(w, y - 2, lab, 14.5, c["muted"], anchor="end")
                s.text(w - lw - 10, y, fig, 42, c["text"], "head", "end")
            else:
                f = s.text(x, y, fig, 42, c["text"], "head")
                s.text(x + f + 10, y - 2, lab, 14.5, c["muted"])
    return s


# ---------------------------------------------------------------- snake

def snake(theme, data, narrow):
    span, full = (27, 390) if narrow else (53, 788)
    wk = weeks(data["days"])[-span:]
    pitch, size = full / span, 11.4 if not narrow else 11.2
    s = Svg(full, pitch * 7 + 10, "A snake working through the year's contributions, week by week", theme)
    c, secs = s.c, 24 if narrow else 40
    order = [(i, j if i % 2 == 0 else 6 - j) for i in range(len(wk)) for j in range(7)]
    spot = lambda i, j: (i * pitch + pitch / 2, j * pitch + pitch / 2 + 5)
    steps, top = len(order), math.sqrt(max((d[1] for col in wk for d in col if d), default=1) or 1)
    frames = []
    for k, (i, j) in enumerate(order):
        day = wk[i][j]
        if not day:
            continue
        x, y = spot(i, j)
        s.rect(x - size / 2, y - size / 2, size, size, c["empty"], rx=2)
        if day[1]:
            eat = 92 * k / steps
            frames.append(f"@keyframes k{k}{{0%,{eat:.2f}%{{opacity:1}}{eat + .4:.2f}%,97%{{opacity:0}}100%{{opacity:1}}}}.k{k}{{animation:k{k} {secs}s linear infinite}}")
            s.rect(x - size / 2, y - size / 2, size, size, ACCENT, rx=2, extra=f' fill-opacity="{.35 + .65 * math.sqrt(day[1]) / top:.2f}" class="k{k}"')
    s.css = "@media (prefers-reduced-motion:no-preference){" + "".join(frames) + "}"
    path = "M" + "L".join(f"{num(x)} {num(y)}" for x, y in (spot(i, j) for i, j in order))
    for n in range(6):
        r = 7.2 - n * 0.7
        lag = n * 0.78 * secs * 0.92 / steps
        key = f"0;{lag / secs:.5f};{min(.92 + lag / secs, .999):.5f};1"
        s.add(f'<circle r="{num(r)}" fill="{c["text"]}"><animateMotion dur="{secs}s" repeatCount="indefinite" calcMode="linear" '
              f'keyPoints="0;0;1;1" keyTimes="{key}" path="{path}"/></circle>')
    return s


# ---------------------------------------------------------------- data

TOKENS = [t for t in dict.fromkeys(map(os.environ.get, ("METRICS_TOKEN", "GITHUB_TOKEN"))) if t]


def call(url, body=None):
    head = {"User-Agent": "profile-readme", "Accept": "application/vnd.github+json"}
    for attempt in range(4):
        if TOKENS:
            head["Authorization"] = f"Bearer {TOKENS[0]}"
        try:
            req = urllib.request.Request(url, json.dumps(body).encode() if body else None, head)
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except (urllib.error.URLError, TimeoutError) as err:
            if getattr(err, "code", 0) == 401 and len(TOKENS) > 1:
                print("  METRICS_TOKEN was refused (expired?); using the built-in token")
                TOKENS.pop(0)
                continue
            if attempt == 3 or getattr(err, "code", 500) in (401, 403, 404):
                raise
            time.sleep(5 * 2 ** attempt)


QUERY = """query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{
weeks{contributionDays{date contributionCount}}}}}}"""


def fetch(user):
    """Write assets/data.json only when every request worked, so a bad day at GitHub changes nothing."""
    api, repos, page = "https://api.github.com", [], 1
    while True:
        batch = call(f"{api}/users/{user}/repos?per_page=100&page={page}")
        repos += [r for r in batch if not r["fork"] and not r["private"] and r["name"].lower() != user.lower()]
        if len(batch) < 100:
            break
        page += 1
    out = [{"name": r["name"], "pushed": r["pushed_at"][:10], "lang": r["language"] or "",
            "languages": call(f"{api}/repos/{user}/{r['name']}/languages")} for r in repos]
    reply = call(f"{api}/graphql", {"query": QUERY, "variables": {"u": user}})
    cal = reply["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    days = [[d["date"], d["contributionCount"]] for w in cal["weeks"] for d in w["contributionDays"]]
    if not out or len(days) < 300:
        sys.exit("GitHub returned incomplete data; keeping the existing files")
    data = {"user": user, "repos": sorted(out, key=lambda r: r["name"].lower()), "days": days}
    (ASSETS / "data.json").write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"  data.json  {len(out)} repos, {sum(n for _, n in days)} contributions")


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--fetch", metavar="USERNAME")
    for part in ("header", "projects", "calendar", "snake"):
        p.add_argument(f"--{part}", action="store_true")
    a = p.parse_args()
    if a.fetch:
        fetch(a.fetch)
    if a.header:
        both(lambda t: header(t, False), "header")
        both(lambda t: header(t, True), "header-phone")
    if a.projects:
        projects(load("data.json"))
    if a.calendar:
        data = load("data.json")
        both(lambda t: calendar(t, data, False), "calendar")
        both(lambda t: calendar(t, data, True), "calendar-phone")
    if a.snake:
        data = load("data.json")
        DIST.mkdir(exist_ok=True)
        both(lambda t: snake(t, data, False), "snake", DIST)
        both(lambda t: snake(t, data, True), "snake-phone", DIST)


if __name__ == "__main__":
    main()
