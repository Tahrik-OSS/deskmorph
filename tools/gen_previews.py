#!/usr/bin/env python3
"""Generate data/previews/<look>.svg layout sketches shown on the cards.

These are hand-drawn layout sketches, not screenshots: they show where the
panels, menus and window buttons go in each look.
Run: python3 tools/gen_previews.py
"""

from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "data" / "previews"
W, H = 640, 360          # drawing units (viewBox)
RENDER_W, RENDER_H = 1600, 900  # intrinsic size: GTK rasterises SVGs at this size,
                                # so it must be large enough to stay sharp on HiDPI


def svg(body: str, defs: str = "") -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{RENDER_W}" height="{RENDER_H}" '
            f'viewBox="0 0 {W} {H}" font-family="sans-serif">\n<defs>{defs}</defs>\n{body}\n</svg>\n')


def window(x, y, w, h, title_fill, body_fill, buttons_left, title_fg="#fff", radius=8,
           btn_style="mac", title="Files"):
    s = [f'<g><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{body_fill}" '
         f'stroke="rgba(0,0,0,.25)"/>',
         f'<path d="M{x} {y + radius} a{radius} {radius} 0 0 1 {radius} -{radius} h{w - 2 * radius} '
         f'a{radius} {radius} 0 0 1 {radius} {radius} v{22 - radius} h-{w} z" fill="{title_fill}"/>',
         f'<text x="{x + w / 2}" y="{y + 15}" font-size="10" text-anchor="middle" '
         f'fill="{title_fg}" font-weight="bold">{title}</text>']
    if btn_style == "mac":
        for i, c in enumerate(("#ff5f57", "#febc2e", "#28c840")):
            s.append(f'<circle cx="{x + 12 + i * 14}" cy="{y + 11}" r="5" fill="{c}"/>')
    elif btn_style == "win11":
        for i, ch in enumerate(("—", "☐", "✕")):
            s.append(f'<text x="{x + w - 50 + i * 18}" y="{y + 15}" font-size="10" '
                     f'fill="{title_fg}">{ch}</text>')
    elif btn_style == "xp":
        for i, c in enumerate(("#2a6be8", "#2a6be8", "#e0442a")):
            s.append(f'<rect x="{x + w - 58 + i * 18}" y="{y + 4}" width="15" height="15" rx="3" '
                     f'fill="{c}" stroke="#fff"/>')
    elif btn_style == "98":
        for i in range(3):
            s.append(f'<rect x="{x + w - 50 + i * 15}" y="{y + 5}" width="13" height="12" '
                     f'fill="#c0c0c0" stroke="#000" stroke-width=".6"/>')
    elif btn_style == "human":
        for i, c in enumerate(("#e8c18a", "#e8c18a", "#d1940c")):
            s.append(f'<circle cx="{x + w - 44 + i * 15}" cy="{y + 11}" r="5.5" fill="{c}" '
                     f'stroke="#6f4b25"/>')
    # content lines
    for i in range(4):
        s.append(f'<rect x="{x + 14}" y="{y + 36 + i * 16}" width="{w * (0.7 - i * 0.1):.0f}" '
                 f'height="7" rx="3" fill="rgba(0,0,0,.12)"/>')
    s.append("</g>")
    return "\n".join(s)


def cupertino():
    defs = ('<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#4b79c9"/>'
            '<stop offset=".5" stop-color="#b56ab8"/><stop offset="1" stop-color="#f0a35e"/></linearGradient>')
    b = [f'<rect width="{W}" height="{H}" fill="url(#bg)"/>',
         f'<rect width="{W}" height="18" fill="rgba(255,255,255,.55)"/>',
         '<circle cx="14" cy="9" r="5" fill="#222"/>',
         '<text x="28" y="13" font-size="10" font-weight="bold" fill="#222">Files</text>',
         '<text x="64" y="13" font-size="10" fill="#222">File   Edit   View   Go   Window   Help</text>',
         f'<text x="{W - 10}" y="13" font-size="10" text-anchor="end" fill="#222">Mon 9:41</text>',
         window(110, 60, 400, 210, "#ececec", "#ffffff", True, "#333", 10, "mac"),
         f'<rect x="{W / 2 - 150}" y="{H - 52}" width="300" height="44" rx="14" '
         'fill="rgba(255,255,255,.45)" stroke="rgba(255,255,255,.7)"/>']
    colors = ["#2f9bf3", "#38c759", "#ff9f0a", "#ff375f", "#af52de", "#5ac8fa", "#8e8e93"]
    for i, c in enumerate(colors):
        b.append(f'<rect x="{W / 2 - 138 + i * 40}" y="{H - 46}" width="32" height="32" rx="8" fill="{c}"/>')
    return svg("\n".join(b), defs)


def redmond11():
    defs = ('<linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#cfe3f7"/>'
            '<stop offset="1" stop-color="#8fb9ea"/></linearGradient>')
    b = [f'<rect width="{W}" height="{H}" fill="url(#bg)"/>',
         '<path d="M320 70 C 380 100 400 160 385 230 C 350 200 325 150 320 70Z" fill="#1f6fe0"/>',
         '<path d="M320 70 C 260 100 240 160 255 230 C 290 200 315 150 320 70Z" fill="#4fa3f7"/>',
         window(70, 40, 330, 190, "#f3f3f3", "#ffffff", False, "#222", 8, "win11"),
         # start menu
         f'<rect x="{W / 2 - 130}" y="120" width="260" height="190" rx="10" fill="rgba(243,243,243,.97)" '
         'stroke="rgba(0,0,0,.15)"/>',
         f'<rect x="{W / 2 - 115}" y="132" width="230" height="18" rx="9" fill="#fff" stroke="#ccc"/>',
         f'<text x="{W / 2 - 115}" y="168" font-size="9" font-weight="bold" fill="#222">Pinned</text>']
    for r in range(2):
        for c in range(6):
            b.append(f'<rect x="{W / 2 - 112 + c * 38}" y="{176 + r * 40}" width="26" height="26" rx="6" '
                     f'fill="{["#2f9bf3", "#38a759", "#ff9f0a", "#e81123", "#8764b8", "#0099bc"][c]}"/>')
    b.append(f'<rect y="{H - 34}" width="{W}" height="34" fill="rgba(243,243,243,.92)"/>')
    for i, c in enumerate(["#0a64d8", "#f7c21b", "#2f9bf3", "#38a759", "#ff6a00"]):
        b.append(f'<rect x="{W / 2 - 92 + i * 38}" y="{H - 28}" width="22" height="22" rx="5" fill="{c}"/>')
    b.append(f'<rect x="{W / 2 - 90}" y="{H - 4}" width="18" height="2" rx="1" fill="#0a64d8"/>')
    b.append(f'<text x="{W - 12}" y="{H - 20}" font-size="9" text-anchor="end" fill="#222">9:41 AM</text>')
    b.append(f'<text x="{W - 12}" y="{H - 8}" font-size="9" text-anchor="end" fill="#222">12/5/2026</text>')
    return svg("\n".join(b), defs)


def luna():
    defs = ('<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1a5fd0"/>'
            '<stop offset="1" stop-color="#bfdcf7"/></linearGradient>'
            '<linearGradient id="tb" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3c81f3"/>'
            '<stop offset="1" stop-color="#1941a5"/></linearGradient>'
            '<linearGradient id="tt" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3c8cf3"/>'
            '<stop offset="1" stop-color="#0054e3"/></linearGradient>')
    b = [f'<rect width="{W}" height="{H}" fill="url(#sky)"/>',
         '<path d="M0 260 C 160 190 380 180 640 230 L640 360 L0 360Z" fill="#4f9a2d"/>',
         window(150, 40, 380, 200, "url(#tt)", "#ece9d8", False, "#fff", 8, "xp", "My Documents"),
         # start menu
         '<rect x="0" y="120" width="230" height="210" rx="6" fill="#fff" stroke="#0a3fa8" stroke-width="2"/>',
         '<rect x="0" y="120" width="230" height="34" rx="6" fill="url(#tt)"/>',
         '<text x="12" y="142" font-size="11" fill="#fff" font-weight="bold">User</text>',
         '<rect x="115" y="154" width="115" height="150" fill="#d3e5fa"/>',
         '<rect x="0" y="304" width="230" height="26" fill="url(#tt)"/>']
    for i in range(6):
        b.append(f'<rect x="10" y="{164 + i * 22}" width="16" height="16" rx="3" fill="#5a9bd5"/>'
                 f'<rect x="32" y="{169 + i * 22}" width="70" height="6" rx="3" fill="#bbb"/>')
        b.append(f'<rect x="122" y="{164 + i * 22}" width="14" height="14" rx="3" fill="#2a6be8"/>'
                 f'<rect x="142" y="{168 + i * 22}" width="70" height="6" rx="3" fill="#7a96c8"/>')
    b += [f'<rect y="{H - 30}" width="{W}" height="30" fill="url(#tb)"/>',
          f'<rect x="0" y="{H - 30}" width="88" height="30" rx="0" fill="#3c9a3c"/>',
          f'<path d="M78 {H - 30} q 14 15 0 30 h10 v-30z" fill="#2e7d2e"/>',
          f'<text x="12" y="{H - 10}" font-size="15" font-style="italic" font-weight="bold" fill="#fff">start</text>',
          f'<rect x="96" y="{H - 26}" width="150" height="22" rx="3" fill="#1e52c4" stroke="#5c8ff0"/>',
          f'<text x="104" y="{H - 11}" font-size="10" fill="#fff">My Documents</text>',
          f'<rect x="{W - 90}" y="{H - 30}" width="90" height="30" fill="#0f8de8"/>',
          f'<text x="{W - 12}" y="{H - 11}" font-size="10" text-anchor="end" fill="#fff">9:41 AM</text>']
    return svg("\n".join(b), defs)


def classic98():
    bevel = 'stroke="#000" stroke-width=".8"'
    b = [f'<rect width="{W}" height="{H}" fill="#008080"/>',
         window(150, 40, 380, 200, "#000080", "#c0c0c0", False, "#fff", 0, "98", "My Computer"),
         f'<rect x="0" y="130" width="180" height="200" fill="#c0c0c0" {bevel}/>',
         '<rect x="2" y="132" width="24" height="196" fill="#808080"/>',
         '<text x="20" y="322" font-size="14" font-weight="bold" fill="#c0c0c0" '
         'transform="rotate(-90 20 322)">Classic 98</text>']
    for i, t in enumerate(["Programs", "Documents", "Settings", "Find", "Help", "Run...", "Shut Down..."]):
        b.append(f'<rect x="34" y="{142 + i * 26}" width="16" height="16" fill="#ffff80" stroke="#000" stroke-width=".5"/>'
                 f'<text x="58" y="{154 + i * 26}" font-size="11" fill="#000">{t}</text>')
    b += [f'<rect y="{H - 28}" width="{W}" height="28" fill="#c0c0c0"/>',
          f'<line x1="0" y1="{H - 27}" x2="{W}" y2="{H - 27}" stroke="#fff"/>',
          f'<rect x="3" y="{H - 24}" width="62" height="20" fill="#c0c0c0" {bevel}/>',
          f'<text x="26" y="{H - 10}" font-size="11" font-weight="bold" fill="#000">Start</text>',
          f'<rect x="8" y="{H - 20}" width="13" height="12" fill="#008080" stroke="#000" stroke-width=".5"/>',
          f'<rect x="72" y="{H - 24}" width="150" height="20" fill="#dfdfdf" {bevel}/>',
          f'<text x="80" y="{H - 10}" font-size="11" fill="#000">My Computer</text>',
          f'<rect x="{W - 72}" y="{H - 24}" width="68" height="20" fill="#c0c0c0" stroke="#808080"/>',
          f'<text x="{W - 12}" y="{H - 10}" font-size="11" text-anchor="end" fill="#000">9:41 AM</text>']
    return svg("\n".join(b))


def human():
    defs = ('<radialGradient id="bg" cx=".5" cy=".45" r=".75"><stop offset="0" stop-color="#b08a5e"/>'
            '<stop offset="1" stop-color="#4a3018"/></radialGradient>'
            '<linearGradient id="tt" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#c99a5c"/>'
            '<stop offset="1" stop-color="#9c6b37"/></linearGradient>'
            '<linearGradient id="pn" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#e9e3dc"/>'
            '<stop offset="1" stop-color="#d6cec5"/></linearGradient>')
    b = [f'<rect width="{W}" height="{H}" fill="url(#bg)"/>',
         f'<rect width="{W}" height="22" fill="url(#pn)"/>',
         '<circle cx="12" cy="11" r="6" fill="#d1940c"/>',
         '<text x="24" y="15" font-size="10" fill="#222">Applications   Places   System</text>',
         f'<text x="{W - 10}" y="15" font-size="10" text-anchor="end" fill="#222">Fri Dec 5, 9:41 AM</text>',
         # applications menu
         '<rect x="20" y="22" width="150" height="150" fill="#efebe7" stroke="#a89f94"/>']
    for i, t in enumerate(["Accessories", "Games", "Graphics", "Internet", "Office", "Sound &amp; Video"]):
        fill = "#d1940c" if i == 3 else "none"
        fg = "#fff" if i == 3 else "#222"
        b.append(f'<rect x="21" y="{26 + i * 24}" width="148" height="22" fill="{fill}"/>'
                 f'<rect x="28" y="{30 + i * 24}" width="14" height="14" rx="2" fill="#8f6b43"/>'
                 f'<text x="48" y="{41 + i * 24}" font-size="10" fill="{fg}">{t}</text>')
    b += [window(200, 60, 360, 200, "url(#tt)", "#efebe7", False, "#fff", 6, "human", "Home Folder"),
          f'<rect y="{H - 24}" width="{W}" height="24" fill="url(#pn)"/>',
          f'<rect x="6" y="{H - 21}" width="150" height="18" fill="#d1940c" stroke="#a46f00"/>',
          f'<text x="14" y="{H - 8}" font-size="10" fill="#fff">Home Folder</text>',
          f'<rect x="160" y="{H - 21}" width="150" height="18" fill="#e3ddd6" stroke="#a89f94"/>',
          f'<text x="168" y="{H - 8}" font-size="10" fill="#222">Terminal</text>']
    for i in range(4):
        b.append(f'<rect x="{W - 90 + i * 20}" y="{H - 20}" width="16" height="16" '
                 f'fill="{"#d1940c" if i == 0 else "#cfc6bb"}" stroke="#8a7f72"/>')
    return svg("\n".join(b), defs)


def original():
    b = [f'<rect width="{W}" height="{H}" fill="#3d3846"/>',
         f'<rect width="{W}" height="20" fill="#000"/>',
         '<text x="12" y="14" font-size="10" fill="#fff">Activities</text>',
         f'<text x="{W / 2}" y="14" font-size="10" text-anchor="middle" fill="#fff">Your desktop</text>',
         window(150, 70, 340, 190, "#ebebeb", "#fafafa", False, "#333", 10, "none", "Your apps"),
         '<g transform="translate(320 300)" fill="none" stroke="#fff" stroke-width="5" stroke-linecap="round">'
         '<path d="M-26 0 a26 26 0 1 0 8 -19"/><path d="M-22 -30 l4 12 -12 3"/></g>']
    return svg("\n".join(b))


OUT.mkdir(parents=True, exist_ok=True)
for name, fn in [("cupertino", cupertino), ("redmond11", redmond11), ("luna", luna),
                 ("classic98", classic98), ("human", human), ("original", original)]:
    (OUT / f"{name}.svg").write_text(fn())
    print("wrote", OUT / f"{name}.svg")
