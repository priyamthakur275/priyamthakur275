#!/usr/bin/env python3
"""Draw the header, project entries, calendar and contribution snake.

Standard library only. Text is drawn as outlines, so it looks the same everywhere.

    python3 scripts/cards.py --fetch USERNAME    refresh assets/data.json from GitHub
    python3 scripts/cards.py --header --projects draw from saved data, no network
    python3 scripts/cards.py --telemetry --calendar --snake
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


def relative(d):
    """Rewrite an absolute glyph outline with relative steps, which is about a third shorter."""
    out, x, y, sx, sy = "", 0, 0, 0, 0
    for op, body in re.findall(r"([MLHVQCZ])([^MLHVQCZ]*)", d):
        n = [int(v) for v in re.findall(r"-?\d+", body)]
        if op == "Z":
            out, x, y = out + "z", sx, sy
            continue
        if op in "HV":
            n = [n[0], y] if op == "H" else [x, n[0]]
            op = "L"
        step = " ".join(str(v - (x, y)[k % 2]) for k, v in enumerate(n)).replace(" -", "-")
        out += op.lower() + step
        x, y = n[-2:]
        if op == "M":
            sx, sy = x, y
    return out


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

    def clip(self, words, size, face="head"):
        """Letter shapes for a clipPath, which cannot hold groups."""
        out, k = [], size / 1000
        for x, y, word in words:
            for ch in word:
                adv, d = FACES[face].get(ch, FACES[face]["?"])
                if d:
                    out.append(f'<path transform="translate({num(x)} {num(y)}) scale({k:.4f})" d="{d}"/>')
                x += adv * k
        return "".join(out)

    def rect(self, x, y, w, h, fill="none", stroke="none", sw=1, rx=0, extra=""):
        self.add(f'<rect x="{num(x)}" y="{num(y)}" width="{num(w)}" height="{num(h)}" rx="{num(rx)}" fill="{fill}"'
                 + (f' stroke="{stroke}" stroke-width="{num(sw)}"' if stroke != "none" else "") + f"{extra}/>")

    def line(self, x1, y1, x2, y2, stroke, sw=1):
        self.add(f'<path d="M{num(x1)} {num(y1)}L{num(x2)} {num(y2)}" stroke="{stroke}" stroke-width="{num(sw)}"/>')

    def save(self, name, folder=ASSETS):
        defs = "".join(f'<path id="{f[0]}{ord(c)}" d="{relative(FACES[f][c][1])}"/>' for f, c in sorted(self.used))
        style = f"<style>@media (prefers-reduced-motion:no-preference){{{self.css}}}</style>" if self.css else ""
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

def ribbons(art, theme, scale, x0):
    """Draw the portrait as one swelling ribbon per line. Returns (y, path, covered spans) for each line."""
    o, cols = art[theme], art["cols"]
    step_x, step_y, out = scale / (cols - 1), scale * art["height"] / len(art["lines"]), []
    for r, line in enumerate(art["lines"]):
        y, d, spans = (r + 0.5) * step_y, "", []
        for run in re.finditer(r"\d{2,}", line):
            tone = [int(n) / 9 for n in run[0]]
            half = [(o["low"] + (o["high"] - o["low"]) * (v if theme == "dark" else 1 - v) ** o["gamma"]) * step_y / 2
                    for v in tone]
            half[0] = half[-1] = 0.3
            edge = [x0 + (run.start() + k) * step_x for k in range(len(half))]
            ring = list(zip(edge, (y - h for h in half))) + list(zip(edge, (y + h for h in half)))[::-1]
            points = [(round(px * 20), round(py * 20)) for px, py in ring]
            d += "M%d %dl" % points[0] + " ".join(f"{b[0] - a[0]} {b[1] - a[1]}" for a, b in zip(points, points[1:])) + "z"
            spans.append((edge[0], edge[-1]))
        out.append((y, d.replace(" -", "-"), spans))
    return out


def header(theme, narrow):
    """The lines that engrave the portrait run on across the page and thicken into the name."""
    p, art = load("profile.json"), load("portrait.json")
    today = dt.datetime.now(ZoneInfo(ZONE))
    w = 390 if narrow else 788
    pw = 236 if narrow else 292
    ph = pw * art["height"]
    step = ph / len(art["lines"])
    first, last = p["name"].split(" ", 1)
    if narrow:
        size = min(w * .955 / width(p["name"], 1, "head"), 84)
        words = [(0, ph + size * .78 + 16, p["name"])]
        x, y, limit = 0, ph + size * .78 + 58, w
    else:
        x, limit = pw + 22, w - pw - 22
        size = min(limit / max(width(n, 1, "head") for n in (first, last)), 168)
        words = [(x, size * .76, first), (x, size * 1.56, last)]
        y = size * 1.56 + 46
    said = wrap(p["statement"], 17 if narrow else 18.5, limit)
    facts = [line for f in p["facts"] for line in wrap(f, 14.5, limit)]
    base = max(ph, y + 24 * len(said) + 20 * len(facts) - 4) + 14
    h = base + 32
    s = Svg(w, h, f'{p["name"]}. {p["statement"]} {" ".join(p["facts"])}', theme)
    c = s.c
    s.add(f'<clipPath id="name">{s.clip(words, size)}</clipPath>')
    lines = ribbons(art, theme, pw, 0)
    floor = words[-1][1] + (size * .22 if narrow else step)
    count = max(len(lines), math.ceil(floor / step))
    bands = 23
    for b in range(bands):
        face, thin, name = "", "", ""
        for r in range(b * count // bands, (b + 1) * count // bands):
            ly, d, spans = lines[r] if r < len(lines) else ((r + 0.5) * step, "", [])
            face += d
            if ly <= floor:
                at = 0
                for a, z in spans + [(w, w)]:
                    if a - at > 4:
                        thin += f"M{num(at)} {num(ly)}H{num(a - 1)}"
                    at = z + 1
                name += f"M{words[0][0]:.0f} {num(ly)}H{w}"
        s.add(f'<g class="b b{b}"><path d="{thin}" stroke="{c["line"]}" stroke-width=".8"/>'
              f'<path d="{face}" transform="scale(.05)" fill="{c["text"]}"/>'
              f'<path d="{name}" clip-path="url(#name)" stroke="{c["text"]}" stroke-width="{num(step * .8)}"/></g>')
    s.css += "@keyframes b{from{opacity:.35}}.b{animation:b .5s ease-out backwards}" + "".join(f".b{b}{{animation-delay:{b * .07:.2f}s}}" for b in range(bands))
    s.css += f"@keyframes pen{{0%{{opacity:1;transform:none}}92%{{opacity:1}}100%{{opacity:0;transform:translateY({num(floor)}px)}}}}.pen{{animation:pen 1.7s linear}}"
    s.add(f'<path class="pen" opacity="0" d="M0 1H{w}" stroke="{ACCENT}" stroke-width="2.5"/>')
    for i, line in enumerate(said):
        s.text(x, y + i * 24, line, 17 if narrow else 18.5, c["text"])
    y += 24 * len(said) + 6
    for i, line in enumerate(facts):
        s.text(x, y + i * 20, line, 14.5, c["muted"])
    latest = max(load("data.json")["repos"], key=lambda r: r.get("pushed_at", r["pushed"]))
    day = dt.date.fromisoformat(latest["pushed"])
    s.line(0, base, w, base, c["line"])
    s.add(f'<circle class="live" cx="5" cy="{num(base + 18)}" r="4" fill="{ACCENT}"/>')
    s.css += "@keyframes live{50%{opacity:.25}}.live{animation:live 2.4s ease-in-out infinite}"
    at = 18 + s.text(18, base + 23.5, "LATEST PUSH", 15, c["muted"], "head", track=1.2) + 14
    s.text(at, base + 23, latest["name"], 14.5, c["text"])
    s.text(w, base + 23, f"{day.day} {day:%b %Y}", 14.5, c["muted"], anchor="end")
    sx, sy = (w - 66, ph - 44) if narrow else (66, ph - 34)
    date = f"{today.day} {today:%b %Y}".upper()
    s.add(f'<g transform="translate({num(sx)} {num(sy)}) rotate(-8)">')
    s.rect(-58, -25, 116, 50, c["page"], ACCENT, 2.5, 5)
    s.text(0, -5, "REDRAWN", 15, ACCENT, "head", "middle", 1.6)
    s.text(0, 15, date, 18, ACCENT, "head", "middle", 0.6)
    s.add("</g>")
    return s


# ---------------------------------------------------------------- project entries

def entry(theme, p, repo):
    from scenes import SCENES
    w, h, pad, stage = 390, 372, 22, 198
    s = Svg(w, h + 10, f'{p["name"]}: {p["figure"]} {p["means"]}', theme)
    c = s.c
    s.rect(0.5, 0.5, w - 1, h - 1, c["card"], c["line"], rx=6)
    SCENES[p["scene"]](s, c, p["loop"])
    s.line(0, stage, w, stage, c["line"])
    s.text(pad, stage + 38, p["name"], 27, c["text"], "head")
    fw = s.text(pad - 1, stage + 101, p["figure"], 56, ACCENT, "head")
    x = pad + fw + 15
    lines = wrap(p["means"], 14.5, w - pad - x)
    if len(lines) > 3:
        sys.exit(f'{p["repo"]}: shorten "means", it needs {len(lines)} lines')
    y = stage + 86 - (len(lines) - 1) * 9.5
    for i, line in enumerate(lines):
        s.text(x, y + i * 19, line, 14.5, c["text"])
    s.line(pad, h - 50, w - pad, h - 50, c["line"])
    pushed = dt.date.fromisoformat(repo["pushed"])
    s.text(pad, h - 21, p.get("stack") or repo["lang"], 13, c["muted"])
    s.text(w - pad, h - 21, f"Last change {pushed.day} {pushed:%b %Y}", 13, c["muted"], anchor="end")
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


def ramp(theme, n, most, side=1):
    """One burnt-orange scale for the calendar and the snake: four steps from faint to full.

    side darkens the orange before it is mixed, so a shaded face never turns grey or brown."""
    level = min(3, int(4 * math.sqrt(n / most))) if n < most else 3
    mix = (.52, .68, .84, 1)[level]
    a, b = ([int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in (shade(ACCENT, side), THEME[theme]["page"]))
    return "#" + "".join(f"{round(x * mix + y * (1 - mix)):02x}" for x, y in zip(a, b))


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
    """Contributions as blocks standing on a hairline grid. The totals are in the telemetry strip."""
    days, wk = data["days"], weeks(data["days"])
    began = next((i for i, col in enumerate(wk) if any(d and d[1] for d in col)), 0)
    wk = wk[-27:] if narrow else wk[min(max(began - 1, 0), len(wk) - 27):]
    w = 390 if narrow else 788
    ax = w / (len(wk) + 7)
    ay, rise = ax * 0.36, 78 if narrow else 96
    a, b = ax * .88, ay * .88
    most = max((d[1] for col in wk for d in col if d), default=1) or 1
    lift = lambda n: rise * math.sqrt(n / most) if n else 0
    top = 16 + b - min((i + j) * ay - lift(d[1]) for i, col in enumerate(wk) for j, d in enumerate(col) if d)
    total, active = sum(n for _, n in days), sum(1 for _, n in days if n)
    s = Svg(w, top + (len(wk) + 5) * ay + b + 16, f"{total} contributions in the last year on {active} days", theme)
    c = s.c
    pts = lambda q: " ".join(f"{num(px)},{num(py)}" for px, py in q)
    grid = ""
    for i, col in enumerate(wk):
        for j, day in enumerate(col):
            if day and not day[1]:
                x, y = (i - j + 7) * ax, top + (i + j) * ay
                grid += f"M{num(x)} {num(y - ay)}l{num(ax)} {num(ay)}l{num(-ax)} {num(ay)}l{num(-ax)} {num(-ay)}z"
    s.add(f'<path d="{grid}" fill="none" stroke="{c["line"]}"/>')
    s.css += "@keyframes r{from{transform:translateY(-12px)}}.r{animation:r .35s ease-out backwards}"
    month = None
    for i, col in enumerate(wk):
        first = next(d for d in col if d)[0]
        if first[:7] != month and i < len(wk) - 2:
            if month or first[8:] < "08":
                s.text((i + 1) * ax - 5, top + (i + 6) * ay + b + 11, f"{dt.date.fromisoformat(first):%b}", 12.5, c["muted"], anchor="end")
            month = first[:7]
        s.add(f'<g class="r" style="animation-delay:{i * .014:.3f}s">')
        for j, day in enumerate(col):
            if not day or not day[1]:
                continue
            x, y = (i - j + 7) * ax, top + (i + j) * ay
            cy, tone = y - lift(day[1]), ramp(theme, day[1], most)
            s.add(f'<polygon points="{pts([(x - a, cy), (x, cy + b), (x, y + b), (x - a, y)])}" fill="{ramp(theme, day[1], most, c["left"])}"/>'
                  f'<polygon points="{pts([(x + a, cy), (x, cy + b), (x, y + b), (x + a, y)])}" fill="{ramp(theme, day[1], most, c["right"])}"/>'
                  f'<polygon points="{pts([(x, cy - b), (x + a, cy), (x, cy + b), (x - a, cy)])}" fill="{tone}"/>')
        s.add("</g>")
    return s


# ---------------------------------------------------------------- telemetry

def telemetry(theme, data, narrow):
    """The year in five figures, engraved in the same ruled lines as the name."""
    days, total = data["days"], {}
    for repo in data["repos"]:
        for lang, size in repo["languages"].items():
            total[lang] = total.get(lang, 0) + size
    skip = load("skills.json")["languages"]["exclude"]
    focus = [lang for lang in sorted(total, key=lambda k: -total[k]) if lang not in skip][:2]
    date, most = max(days, key=lambda d: d[1])
    day = dt.date.fromisoformat(date)
    cells = [(f"{sum(n for _, n in days):,}", "Contributions, 12 months"), (f"{runs(days)} days", "Longest streak"),
             (str(most), f"Busiest day, {day.day} {day:%b}"), (str(len(data["repos"])), "Public project repos"),
             (" + ".join(focus), "Active focus")]
    w = 390 if narrow else 788
    places = [(0, 0), (200, 0), (0, 1), (200, 1), (0, 2)] if narrow else [(x, 0) for x in (0, 174, 304, 442, 586)]
    size, row, pitch = 40, 78, 2.5
    h = row * (places[-1][1] + 1) + 2
    s = Svg(w, h, ". ".join(f"{b}: {a}" for a, b in cells), theme)
    c = s.c
    digit = max(FACES["head"][d][0] for d in "0123456789")
    shapes = ""
    for (figure, label), (x, r) in zip(cells, places):
        room, k, pen = (w if narrow and r == 2 else 190 if narrow else 788 - x if x == 586 else 200), size, x
        wide = lambda k: sum(digit if ch.isdigit() else FACES["head"][ch][0] for ch in figure) * k / 1000
        k = min(size, size * room / wide(size))
        for ch in figure:  # every digit takes the same width, so figures line up from one day to the next
            adv, d = FACES["head"][ch]
            slot = digit if ch.isdigit() else adv
            if d:
                s.used.add(("head", ch))
                shapes += f'<use href="#h{ord(ch)}" transform="translate({num(pen + (slot - adv) / 2 * k / 1000)} {row * r + 43}) scale({k / 1000:.4f})"/>'
            pen += slot * k / 1000
        s.text(x, row * r + 65, label, 13.5, c["muted"])
        if r:
            s.line(0, row * r + 1, w, row * r + 1, c["line"])
    s.line(0, 1, w, 1, c["line"])
    s.line(0, h - 1, w, h - 1, c["line"])
    s.add(f'<clipPath id="figures">{shapes}</clipPath>')
    ruled = "".join(f"M0 {num(row * r + 10 + k * pitch)}H{w}" for r in range(places[-1][1] + 1) for k in range(18))
    s.css = ("@keyframes f{from{opacity:.4}}.f{animation:f 1.1s ease-out backwards}"
             f"@keyframes pen{{0%{{opacity:1;transform:none}}92%{{opacity:1}}100%{{opacity:0;transform:translateY({h - 2}px)}}}}.pen{{animation:pen 1.2s linear}}")
    s.add(f'<path class="f" d="{ruled}" clip-path="url(#figures)" stroke="{ACCENT}" stroke-width="{num(pitch * .8)}"/>')
    s.add(f'<path class="pen" opacity="0" d="M0 1H{w}" stroke="{ACCENT}" stroke-width="2.5"/>')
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
    steps, most = len(order), max((d[1] for col in wk for d in col if d), default=1) or 1
    frames = []
    for k, (i, j) in enumerate(order):
        day = wk[i][j]
        if not day:
            continue
        x, y = spot(i, j)
        s.rect(x - size / 2 + .5, y - size / 2 + .5, size - 1, size - 1, stroke=c["line"], rx=2)
        if day[1]:
            eat = 92 * k / steps
            frames.append(f"@keyframes k{k}{{0%,{eat:.2f}%{{opacity:1}}{eat + .4:.2f}%,97%{{opacity:0}}100%{{opacity:1}}}}.k{k}{{animation:k{k} {secs}s linear infinite}}")
            s.rect(x - size / 2, y - size / 2, size, size, ramp(theme, day[1], most), rx=2, extra=f' class="k{k}"')
    s.css = "".join(frames)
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
    local = lambda t: dt.datetime.fromisoformat(t.replace("Z", "+00:00")).astimezone(ZoneInfo(ZONE)).date().isoformat()
    out = [{"name": r["name"], "pushed": local(r["pushed_at"]), "pushed_at": r["pushed_at"], "lang": r["language"] or "",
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
    for part in ("header", "projects", "telemetry", "calendar", "snake"):
        p.add_argument(f"--{part}", action="store_true")
    a = p.parse_args()
    if a.fetch:
        fetch(a.fetch)
    if a.header:
        both(lambda t: header(t, False), "header")
        both(lambda t: header(t, True), "header-phone")
    if a.projects:
        projects(load("data.json"))
    if a.telemetry:
        data = load("data.json")
        both(lambda t: telemetry(t, data, False), "telemetry")
        both(lambda t: telemetry(t, data, True), "telemetry-phone")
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
