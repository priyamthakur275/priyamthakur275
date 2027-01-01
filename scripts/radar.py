#!/usr/bin/env python3
"""Draw the two radar charts: languages by bytes of code, and areas by number of repos.

Standard library only. Neither chart is a self-rating: both are counted.

    python3 scripts/radar.py
"""
import math
import sys

from cards import ACCENT, Svg, both, load, num, width


def languages(data, cfg):
    total = {}
    for repo in data["repos"]:
        for lang, size in repo["languages"].items():
            if lang not in cfg["exclude"]:
                total[lang] = total.get(lang, 0) + size
    top = sorted(total.items(), key=lambda kv: -kv[1])[:cfg["limit"]]
    whole = sum(total.values())
    def label(n):
        share = 100 * n / whole
        return f"{share:.0f}%" if share >= 1 else "under 1%"
    return [(name, (n / top[0][1]) ** cfg["curve"], label(n)) for name, n in top]


def areas(data, cfg):
    names = {r["name"] for r in data["repos"]}
    rows = []
    for axis in cfg["axes"]:
        missing = [r for r in axis["repos"] if r not in names]
        if missing:
            print(f'  note: {", ".join(missing)} is not a public repo, so "{axis["label"]}" does not count it', file=sys.stderr)
        rows.append((axis["label"], len(axis["repos"]) - len(missing)))
    most = max(n for _, n in rows)
    return [(name, n / most, f"{n} repo" + "s" * (n != 1)) for name, n in rows]


def radar(theme, title, rows):
    w, h, cx, cy, r = 390, 318, 195, 172, 92
    s = Svg(w, h, title + ": " + ", ".join(f"{a} {b}" for a, _, b in rows), theme)
    c, n = s.c, len(rows)
    s.text(0, 22, title, 21, c["text"], "head")
    at = lambda i, k: (cx + r * k * math.sin(2 * math.pi * i / n), cy - r * k * math.cos(2 * math.pi * i / n))
    poly = lambda ks: " ".join(f"{num(x)},{num(y)}" for x, y in (at(i, k) for i, k in enumerate(ks)))
    for ring in (0.25, 0.5, 0.75, 1):
        s.add(f'<polygon points="{poly([ring] * n)}" fill="none" stroke="{c["line"]}"/>')
    for i in range(n):
        s.line(cx, cy, *at(i, 1), c["line"])
    s.add(f'<polygon points="{poly([k for _, k, _ in rows])}" fill="{ACCENT}" fill-opacity=".12" stroke="{ACCENT}" stroke-width="2.5" stroke-linejoin="round"/>')
    s.add(f'<clipPath id="shape"><polygon points="{poly([k for _, k, _ in rows])}"/></clipPath>')
    ruled = "".join(f"M{cx - r} {num(cy - r + k * 3.7)}h{2 * r}" for k in range(int(2 * r / 3.7) + 1))
    s.add(f'<path d="{ruled}" clip-path="url(#shape)" stroke="{ACCENT}" stroke-width="1.7"/>')
    for i, (name, k, value) in enumerate(rows):
        x, y = at(i, k)
        s.add(f'<circle cx="{num(x)}" cy="{num(y)}" r="3.6" fill="{ACCENT}"/>')
        x, y = at(i, 1.14)
        side = "middle" if abs(x - cx) < 14 else "start" if x > cx else "end"
        if side == "middle":
            y += -18 if y < cy else 16
        room = w - x if side == "start" else x if side == "end" else w
        if max(width(name, 14), width(value, 13)) > room + 1:
            sys.exit(f'"{name}" does not fit on the chart; use a shorter label')
        s.text(x, y, name, 14, c["text"], anchor=side)
        s.text(x, y + 16, value, 13, c["muted"], anchor=side)
    return s


def main():
    cfg, data = load("skills.json"), load("data.json")
    both(lambda t: radar(t, cfg["languages"]["title"], languages(data, cfg["languages"])), "radar-languages")
    both(lambda t: radar(t, cfg["areas"]["title"], areas(data, cfg["areas"])), "radar-areas")


if __name__ == "__main__":
    main()
