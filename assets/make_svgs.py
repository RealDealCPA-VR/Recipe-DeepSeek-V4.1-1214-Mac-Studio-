"""Generate animated SVGs for the recipe README (CSS keyframes; renders in GitHub <img>)."""
from pathlib import Path
from html import escape

OUT = Path(__file__).resolve().parent
OUT.mkdir(exist_ok=True)
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
SURF, BORDER, T1, T2, T3 = "#191919", "#333333", "#efefef", "#9c9c9c", "#6e6e6e"
BLUE, BLUE_LT, GOOD, MISS = "#338ced", "#84b9f3", "#0aac23", "#eb6263"


class Anim:
    """Collects per-element keyframes on one shared loop of T seconds."""
    def __init__(self, T):
        self.T, self.css, self.n = T, [], 0

    def pct(self, t):
        return f"{min(100, max(0, t / self.T * 100)):.3f}%"

    def fade(self, start, dur=0.25, end=None):
        """Visible from start until end (default: loop end - 0.6 s), then fades for the loop restart."""
        end = self.T - 0.6 if end is None else end
        self.n += 1; k = f"a{self.n}"
        self.css.append(f"@keyframes {k}{{0%,{self.pct(start)}{{opacity:0}}{self.pct(start + dur)},{self.pct(end)}{{opacity:1}}"
                        f"{self.pct(end + 0.4)},100%{{opacity:0}}}}.{k}{{opacity:0;animation:{k} {self.T}s linear infinite}}")
        return k

    def grow(self, start, dur, axis="X"):
        self.n += 1; k = f"g{self.n}"; end = self.T - 0.6
        self.css.append(f"@keyframes {k}{{0%,{self.pct(start)}{{transform:scale{axis}(0)}}{self.pct(start + dur)},{self.pct(end)}{{transform:scale{axis}(1)}}"
                        f"{self.pct(end + 0.4)},100%{{transform:scale{axis}(0)}}}}"
                        f".{k}{{transform-box:fill-box;transform-origin:{'left center' if axis == 'X' else 'center bottom'};"
                        f"animation:{k} {self.T}s cubic-bezier(.2,.7,.2,1) infinite}}")
        return k

    def style(self, extra=""):
        return f"<style>{''.join(self.css)}{extra}</style>"


def card(w, h, body, style, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" role="img" aria-label="{escape(title)}">'
            f"<title>{escape(title)}</title>{style}"
            f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="14" fill="{SURF}" stroke="{BORDER}"/>{body}</svg>')


def text(x, y, s, size=14, fill=T1, font=MONO, weight=400, cls="", anchor="start"):
    c = f' class="{cls}"' if cls else ""
    return (f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
            f'text-anchor="{anchor}"{c} xml:space="preserve">{escape(s)}</text>')


# ---------------------------------------------------------------- hero
def hero():
    W, H, T = 960, 470, 14.0
    a = Anim(T); b = []
    b.append(f'<defs><radialGradient id="glow" cx="80%" cy="0%" r="70%"><stop offset="0" stop-color="{BLUE}" stop-opacity=".22"/>'
             f'<stop offset="1" stop-color="{BLUE}" stop-opacity="0"/></radialGradient></defs>'
             f'<rect x="1" y="1" width="{W-2}" height="{H-2}" rx="14" fill="url(#glow)"/>')
    for i, c in enumerate(["#ec4647", "#f2a600", "#0aac23"]):
        b.append(f'<circle cx="{28 + i*20}" cy="26" r="6" fill="{c}" opacity=".85"/>')
    b.append(text(W/2, 31, "mac-studio — omlx serve", 13, T3, anchor="middle"))
    b.append(text(32, 84, "DeepSeek V4.1 Flash", 34, T1, SANS, 700))
    b.append(text(32, 112, "763B parameters · 1M context · native FP4/FP8 · one Mac Studio", 15, T2, SANS))

    # terminal boot log (left column)
    y0, lh = 152, 24
    log = [("$ omlx serve --headless", T1, 0.4),
           ("✓ Engram: SSD offload  (189 GiB mmap)", GOOD, 1.1),
           ("✓ Speculative: embedded DSpark  (active)", GOOD, 1.6),
           ("✓ Context: 1,048,576 tokens", GOOD, 2.1),
           ("✓ Listening 127.0.0.1:8000  (key required)", GOOD, 2.6),
           ('> "write a red-black tree in python"', BLUE_LT, 3.4)]
    for i, (s, c, t) in enumerate(log):
        b.append(text(32, y0 + i*lh, s, 14, c, cls=a.fade(t)))
    code = ["class Node:", "    def __init__(self, key, red=True):", "        self.key, self.red = key, red",
            "        self.left = self.right = None", "", "def rotate_left(h):", "    x = h.right", "    h.right, x.left = x.left, h"]
    cy = y0 + len(log)*lh + 6
    for i, s in enumerate(code):
        b.append(text(48, cy + i*20, s, 13, "#c9d1d9", cls=a.fade(4.0 + i*0.45, 0.12)))
    a.css.append("@keyframes blink{50%{opacity:0}}.cur{animation:blink 1s steps(1) infinite}")
    b.append(f'<rect x="48" y="{cy + len(code)*20 - 13}" width="8" height="15" fill="{BLUE}" class="cur"/>')

    # right column: DSpark lane + live counter
    rx = 560
    b.append(f'<rect x="{rx-16}" y="136" width="{W-rx-16}" height="300" rx="10" fill="#202020" stroke="{BORDER}"/>')
    b.append(text(rx, 164, "DSpark multi-token prediction", 14, T1, SANS, 600))
    b.append(text(rx, 184, "guesses ahead, the big model verifies in one pass", 12, T2, SANS))
    pattern = "AAARAARAAAARAARAAARA"            # A = accepted guess, R = rejected (≈70 % kept)
    for i, ch in enumerate(pattern):
        col, row = i % 10, i // 10
        x, y = rx + col*35, 202 + row*36
        fill = GOOD if ch == "A" else MISS
        b.append(f'<rect x="{x}" y="{y}" width="28" height="28" rx="5" fill="{fill}" class="{a.fade(3.8 + i*0.22, 0.1)}"/>')
        b.append(text(x + 14, y + 19, "✓" if ch == "A" else "×", 13, SURF, anchor="middle", weight=700, cls=a.fade(3.8 + i*0.22, 0.1)))
    b.append(f'<rect x="{rx}" y="290" width="10" height="10" rx="2" fill="{GOOD}"/>' + text(rx + 16, 299, "kept", 12, T2, SANS))
    b.append(f'<rect x="{rx+64}" y="290" width="10" height="10" rx="2" fill="{MISS}"/>' + text(rx + 80, 299, "rejected", 12, T2, SANS))
    b.append(text(rx + 150, 299, "≈ 70 % kept · 2.2 tokens per step", 12, T2, SANS))

    # speed counter: frames swap 0 → 77
    b.append(text(rx, 346, "decode, single stream", 12, T2, SANS))
    frames = [(3.6, "0"), (4.2, "24"), (4.8, "51"), (5.4, "68"), (6.0, "77")]
    for j, (t, v) in enumerate(frames):
        end = frames[j+1][0] if j + 1 < len(frames) else None
        b.append(text(rx, 400, v, 52, T1, SANS, 700, cls=a.fade(t, 0.05, end)))
    b.append(text(rx + 104, 400, "tok/s", 20, T2, SANS))
    b.append(text(rx + 200, 372, "×32 at once", 12, T2, SANS, cls=a.fade(6.6)))
    b.append(text(rx + 200, 400, "169 tok/s", 24, BLUE_LT, SANS, 700, cls=a.fade(6.6)))
    b.append(text(rx, 424, "M5 Ultra · 512 GB · ~316 GB wired", 12, T3, SANS))
    (OUT / "hero.svg").write_text(card(W, H, "".join(b), a.style(), "DeepSeek V4.1 Flash on a Mac Studio: boot log, DSpark guesses and decode speed"))


# ---------------------------------------------------------------- decode bars
def decode():
    W, H, T = 960, 300, 9.0
    a = Anim(T); b = []
    b.append(text(32, 46, "Decode speed, one request", 20, T1, SANS, 700))
    b.append(text(32, 70, "tokens per second · measured on the live endpoint", 13, T2, SANS))
    rows = [("Code generation", 77, BLUE, ""), ("Agent turn, 37K context", 60, BLUE, ""),
            ("Creative prose", 52, BLUE, ""), ("Without DSpark (est.)", 28, "#4a4a4a", "estimated from step timing")]
    x0, bw, scale = 260, 560, 560 / 90
    for i, (lab, v, col, note) in enumerate(rows):
        y = 104 + i*44
        b.append(text(x0 - 16, y + 18, lab, 14, T1 if i < 3 else T2, SANS, anchor="end"))
        w = v * scale
        b.append(f'<rect x="{x0}" y="{y}" width="{w:.1f}" height="26" rx="4" fill="{col}" class="{a.grow(0.3 + i*0.25, 1.1)}"/>')
        b.append(text(x0 + w + 10, y + 19, f"{v} tok/s", 15, T1, SANS, 600, cls=a.fade(1.2 + i*0.25)))
        if note:
            b.append(text(x0 + w + 100, y + 19, note, 12, T3, SANS, cls=a.fade(1.9)))
    b.append(text(x0, 290, "DSpark roughly doubles decode: ~2.2 tokens accepted per verify step", 13, BLUE_LT, SANS, cls=a.fade(2.4)))
    (OUT / "decode.svg").write_text(card(W, H + 10, "".join(b), a.style(), "Decode tok/s: code 77, agent turn 60, prose 52, without DSpark about 28"))


# ---------------------------------------------------------------- concurrency bars
def concurrency():
    W, H, T = 960, 340, 9.0
    a = Anim(T); b = []
    b.append(text(32, 46, "Combined throughput vs concurrent requests", 20, T1, SANS, 700))
    b.append(text(32, 70, "tokens per second across all streams · 1,024 output tokens each · levels off at ~165–170 from 16 streams", 13, T2, SANS))
    data = [(1, 63), (4, 85), (8, 127), (16, 165), (24, 154), (32, 169)]
    base, top, x0, step, bw = 290, 110, 90, 140, 64
    for gv in (50, 100, 150):
        gy = base - gv / 180 * (base - top)
        b.append(f'<line x1="{x0-20}" x2="{W-40}" y1="{gy:.1f}" y2="{gy:.1f}" stroke="#2a2a2a"/>' + text(x0 - 28, gy + 4, str(gv), 11, T3, SANS, anchor="end"))
    b.append(f'<line x1="{x0-20}" x2="{W-40}" y1="{base}" y2="{base}" stroke="#444"/>')
    for i, (c, v) in enumerate(data):
        h = v / 180 * (base - top); x = x0 + i*step
        b.append(f'<rect x="{x}" y="{base - h:.1f}" width="{bw}" height="{h:.1f}" rx="4" fill="{BLUE}" class="{a.grow(0.3 + i*0.2, 1.0, "Y")}"/>')
        b.append(text(x + bw/2, base - h - 10, str(v), 14, T1, SANS, 600, anchor="middle", cls=a.fade(1.1 + i*0.2)))
        b.append(text(x + bw/2, base + 22, f"×{c}", 13, T2, SANS, anchor="middle"))
    (OUT / "concurrency.svg").write_text(card(W, H, "".join(b), a.style(), "Combined tok/s: 1→63, 4→85, 8→127, 16→165, 24→154, 32→169"))


hero(); decode(); concurrency()
print("wrote", sorted(p.name for p in OUT.iterdir()))
