"""The moving drawings on the project cards. Each one shows how that project behaves.

Every scene is complete as a still picture. Motion is added in CSS, and starts from
the finished state, so a reader who prefers reduced motion loses nothing.
"""
import math

from cards import ACCENT, num, width


class Stage:
    """Adds looping reveals to a card: step(at) hides what follows until `at` percent of the loop."""

    def __init__(self, s, loop):
        self.s, self.n, self.loop = s, 0, loop  # seconds; each card has its own, so they drift apart

    def keys(self, frames, extra=""):
        self.n += 1
        self.s.css += f"@keyframes a{self.n}{{{frames}}}.a{self.n}{{animation:a{self.n} {self.loop}s linear -{self.loop * .6:.2f}s infinite;{extra}}}"
        return f'class="a{self.n}"'

    def open(self, attr):
        self.s.add(f"<g {attr}>")

    def close(self):
        self.s.add("</g>")

    def step(self, at):
        self.open(self.keys(f"0%,{at}%{{opacity:0}}{at + 2}%,96%{{opacity:1}}100%{{opacity:0}}"))

    def wipe(self, at, took, x):
        """Grow from the left edge x, as a marker pen would."""
        self.open(self.keys(f"0%,{at}%{{transform:scaleX(0)}}{at + took}%,96%{{transform:scaleX(1);opacity:1}}99%{{transform:scaleX(1);opacity:0}}100%{{transform:scaleX(0);opacity:0}}",
                            f"transform-origin:{num(x)}px 0"))

    def draw(self, d, length, at, took, sw=2.5, colour=ACCENT):
        """Draw a stroke from end to end."""
        attr = self.keys(f"0%,{at}%{{stroke-dashoffset:{length}}}{at + took}%,96%{{stroke-dashoffset:0;opacity:1}}99%{{stroke-dashoffset:0;opacity:0}}100%{{stroke-dashoffset:{length};opacity:0}}",
                         f"stroke-dasharray:{length}")
        self.s.add(f'<path {attr} d="{d}" fill="none" stroke="{colour}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round"/>')


def xray(s, c, loop):
    """ScamGuard marks the phrases that make a message a scam, then gives its verdict."""
    st, size = Stage(s, loop), 17
    rows = [[("Dear customer, your bank", None)],
            [("account ", None), ("will be blocked", "Threat"), (" ", None), ("today", "Deadline"), (".", None)],
            [("To continue, ", None), ("share the OTP", "Asks for OTP")],
            [("at ", None), ("bank-kyc.example", "Fake site")]]
    y, at = 35, 6
    for row in rows:
        x = 22
        for words, tag in row:
            w = width(words, size)
            if tag:
                x += 3
                st.wipe(at, 4, x - 3)
                s.rect(x - 3, y - 16, w + 6, 22, ACCENT, rx=2, extra=' fill-opacity=".26"')
                s.rect(x - 3, y + 6, w + 6, 2.5, ACCENT)
                st.close()
                st.step(at + 3)
                s.text(x - 2, y + 22, tag, 12.5, c["muted"])
                st.close()
                at += 10
            s.text(x, y, words, size, c["text"])
            x += w + (3 if tag else 0)
        y += 42
    st.step(at + 2)
    s.add('<g transform="translate(312 152) rotate(-9)">')
    s.rect(-48, -23, 96, 46, stroke=ACCENT, sw=3, rx=5)
    s.text(0, 11, "Scam", 33, ACCENT, "head", "middle", 1)
    s.add("</g>")
    st.close()


def gate(s, c, loop):
    """Twiggy Genie checks the order, then waits. Nothing is placed until the person says yes."""
    st = Stage(s, loop)

    def bubble(x, y, lines, w, fill, ink):
        s.rect(x, y, w, 15 + 19 * len(lines), fill, rx=12)
        for i, line in enumerate(lines):
            s.text(x + 13, y + 22 + 19 * i, line, 14.5, ink)

    bubble(22, 24, ["A large masala", "dosa, no peanuts"], 138, c["empty"], c["text"])
    st.step(50)
    bubble(98, 142, ["Yes"], 52, c["text"], c["card"])
    st.close()
    x, y, w = 184, 20, 184
    s.rect(x, y, w, 158, c["page"], c["line"], rx=6)
    s.text(x + 16, y + 28, "Masala Dosa (Large)", 18, c["text"], "head")
    s.line(x, y + 42, x + w, y + 42, c["line"])
    for i, check in enumerate(["No peanuts", "Within budget", "Kitchen is open"]):
        yy = y + 64 + i * 22
        s.text(x + 38, yy, check, 14, c["text"])
        st.draw(f"M{x + 16} {yy - 5}l4.5 4.5l9 -10", 20, 12 + i * 7, 3)
    s.rect(x + 12, y + 122, w - 24, 26, "none", c["muted"], 1.2, 4)
    st.open(st.keys("0%,54%{opacity:1}56%,97%{opacity:0}100%{opacity:1}", "") + ' opacity="0"')
    s.text(x + w / 2, y + 140, "Waiting for your yes", 14, c["muted"], anchor="middle")
    st.close()
    st.step(55)
    s.rect(x + 11.4, y + 121.4, w - 22.8, 27.2, ACCENT, rx=4)
    s.text(x + w / 2, y + 141, "Order placed", 17, "#ffffff", "head", "middle", .3)
    st.close()


def race(s, c, loop):
    """QueueFlow lets six people try for one slot at the same instant. One gets in."""
    st = Stage(s, loop)
    sx, sy, winner = 268, 99, 3
    for i in range(6):
        y = 27 + i * 29
        s.add(f'<path d="M44 {y}C150 {y} 160 {sy} {sx} {sy}" fill="none" stroke="{c["line"]}" stroke-width="1.5"/>')
    s.rect(sx, sy - 31, 100, 62, c["page"], c["text"], 2, 6)
    s.text(sx + 50, sy - 3, "10:30", 25, c["text"], "head", "middle")
    s.text(sx + 50, sy + 17, "one place", 13, c["muted"], anchor="middle")
    bez = lambda t, y: (44 * (1 - t) ** 3 + 3 * 150 * t * (1 - t) ** 2 + 3 * 160 * t * t * (1 - t) + sx * t ** 3,
                        y * ((1 - t) ** 3 + 3 * t * (1 - t) ** 2) + sy * (3 * t * t * (1 - t) + t ** 3))
    for i in range(6):
        y = 27 + i * 29
        win, stop = i == winner, .97 if i == winner else .36 + .035 * abs(i - winner)
        x1, y1 = bez(stop, y)
        frames = [f"0%,8%{{transform:translate({num(44 - x1)}px,{num(y - y1)}px)}}"]
        for k in range(1, 11):
            px, py = bez(stop * k / 10 if win else min(.11 * k, 1.3 * stop), y)
            frames.append(f"{8 + k * 1.8:.1f}%{{transform:translate({num(px - x1)}px,{num(py - y1)}px)}}")
        back = f"transform:translate({num(44 - x1)}px,{num(y - y1)}px)"
        frames.append(f"32%,96%{{transform:none;opacity:1}}98%{{transform:none;opacity:0}}99%{{opacity:0;{back}}}100%{{opacity:1;{back}}}")
        st.open(st.keys("".join(frames)))
        s.add(f'<circle cx="{num(x1)}" cy="{num(y1)}" r="8" fill="{ACCENT if win else c["card"]}" stroke="{ACCENT if win else c["muted"]}" stroke-width="2.5"/>')
        if not win:
            a = 3
            st.step(22)
            s.add(f'<path d="M{num(x1 - a)} {num(y1 - a)}l{2 * a} {2 * a}M{num(x1 + a)} {num(y1 - a)}l{-2 * a} {2 * a}" stroke="{c["muted"]}" stroke-width="2"/>')
            st.close()
        st.close()
    st.step(34)
    s.text(sx + 50, sy + 56, "The other five are", 13.5, c["muted"], anchor="middle")
    s.text(sx + 50, sy + 73, "told it's taken", 13.5, c["muted"], anchor="middle")
    st.close()
    st.step(28)
    s.rect(sx - 1, sy - 32, 102, 64, ACCENT, rx=6)
    s.text(sx + 50, sy - 3, "10:30", 25, "#ffffff", "head", "middle")
    s.text(sx + 50, sy + 17, "booked once", 13, "#ffffff", anchor="middle")
    st.close()


def working(s, c, loop):
    """AXIOM reads a student's own lines and stops at the first one that breaks."""
    st = Stage(s, loop)
    lines = [("5x – 7", "3x + 9"), ("5x – 3x", "9 – 7"), ("2x", "2"), ("x", "1")]
    eq, size = 104, 25
    for i, (l, r) in enumerate(lines):
        y, dim = 42 + i * 43, i > 1
        if dim:
            s.add(f'<g opacity="{c["faint"]}">')
        s.text(eq - 13, y, l, size, c["text"], anchor="end")
        s.text(eq, y, "=", size, c["text"], anchor="middle")
        s.text(eq + 13, y, r, size, c["text"])
        if dim:
            s.add("</g>")
    x = eq + 13 + width("9 ", size) + width("– 7", size) / 2 + 3
    st.draw(f"M{num(x + 24)} 70C{num(x + 20)} 53 {num(x - 20)} 53 {num(x - 21)} 76C{num(x - 21)} 99 {num(x + 27)} 99 {num(x + 26)} 74C{num(x + 25)} 62 {num(x + 8)} 57 {num(x - 8)} 59", 175, 14, 9, 3)
    st.draw(f"M{num(x + 30)} 76C{num(x + 44)} 74 {num(x + 50)} 62 {num(x + 62)} 56", 42, 25, 4, 2)
    st.step(29)
    nx = x + 70
    s.text(nx, 52, "The sign should", 15, c["text"])
    s.text(nx, 71, "flip: 9 + 7", 15, c["text"])
    st.close()
    st.step(40)
    s.text(nx, 128, "Both lines below", 14, c["muted"])
    s.text(nx, 146, "follow from it", 14, c["muted"])
    s.add(f'<path d="M{num(nx - 12)} 112v66" stroke="{c["muted"]}" stroke-width="1.5"/>')
    st.close()


def trace(s, c, loop):
    """FolioProof ties each number to the page it came from, and refuses one it cannot place."""
    st = Stage(s, loop)
    s.rect(24, 20, 124, 158, c["page"], c["line"], rx=3)
    for i, w in enumerate((92, 84, 96, 0, 88, 94, 70, 92, 60)):
        if w:
            s.line(38, 40 + i * 15, 38 + w, 40 + i * 15, c["empty"], 5)
    st.wipe(8, 5, 34)
    s.rect(34, 74, 104, 22, ACCENT, rx=2, extra=' fill-opacity=".26"')
    st.close()
    s.text(40, 90, "Price", 13, c["text"])
    s.text(132, 90, "700.00", 13, c["text"], anchor="end")
    st.draw("M140 85C172 85 168 62 200 62", 72, 14, 8)
    x, w = 204, 164
    s.text(x, 38, "IC note", 18, c["text"], "head")
    s.rect(x, 48, w, 42, c["page"], c["line"], rx=4)
    s.text(x + 12, 74, "700.00", 17, c["text"])
    st.step(22)
    s.rect(x, 48, w, 42, "none", ACCENT, 2, 4)
    s.text(x + w - 12, 74, "source found", 13, c["muted"], anchor="end")
    st.close()
    s.rect(x, 102, w, 42, c["page"], c["line"], rx=4)
    s.text(x + 12, 128, "42%", 17, c["text"])
    st.draw(f"M{x + 8} 123h42", 42, 42, 4, 2.5, c["muted"])
    st.step(46)
    s.text(x + w - 12, 128, "no source", 13, c["muted"], anchor="end")
    s.text(x, 168, "Draft rejected", 15, c["text"])
    st.close()


def breaker(s, c, loop):
    """FixSaathi hides the risky steps until the technician has confirmed the power is off."""
    st = Stage(s, loop)
    s.rect(26, 24, 76, 150, c["page"], c["line"], rx=6)
    s.rect(48, 48, 32, 84, c["empty"], rx=4)
    st.open(st.keys("0%,12%{transform:translateY(-38px)}17%,97%{transform:none}100%{transform:translateY(-38px)}"))
    s.rect(44, 90, 40, 38, c["text"], rx=4)
    st.close()
    s.text(64, 158, "MCB", 13, c["muted"], anchor="middle")
    for i, line in enumerate(["Power off at the MCB", "Checked with my tester"]):
        y = 48 + i * 34
        s.rect(126, y - 14, 18, 18, c["page"], c["muted"], 1.5, 3)
        s.text(154, y, line, 15, c["text"])
        st.draw(f"M130 {y - 5}l4 4.5l8 -9", 19, 18 + i * 10, 3)
    y = 118
    s.rect(126, y, 242, 52, c["page"], c["muted"], 1.5, 5)
    st.open(st.keys("0%,36%{opacity:1}38%,97%{opacity:0}100%{opacity:1}") + ' opacity="0"')
    s.add(f'<path d="M147 {y + 24}v-5a6 6 0 0 1 12 0v5" fill="none" stroke="{c["muted"]}" stroke-width="2.5"/>')
    s.rect(143, y + 23, 20, 15, c["muted"], rx=2)
    s.text(176, y + 32, "Next step is hidden", 15, c["muted"])
    st.close()
    st.step(37)
    s.rect(125, y - 1, 244, 54, ACCENT, rx=5)
    s.text(247, y + 33, "Next step unlocked", 20, "#ffffff", "head", "middle", .3)
    st.close()


SCENES = {"xray": xray, "gate": gate, "race": race, "working": working, "trace": trace, "breaker": breaker}
