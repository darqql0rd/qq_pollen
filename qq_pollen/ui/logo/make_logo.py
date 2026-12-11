"""QQ-Pollen-Logo: die 8-Bit-Hummel aus ui/index.html auf Moos-Kachel, Schriftzug schwarz.

Erzeugt im selben Ordner:
  qq-pollen-mark.svg / .png (512)   Hummel auf Moos-Kachel (App-Symbol, Profilbild)
  qq-pollen-mark-hell.svg / .png    Hummel auf heller Kachel
  qq-pollen-hummel.svg / .png       nur die Hummel, durchsichtig
  favicon-32.png, favicon-64.png, apple-touch-icon.png (180)
  qq-pollen-logo.svg                Hummel + Schriftzug «QQ Pollen» in Schwarz (Schibsted Grotesk)
  qq-pollen-logo.png                dasselbe als Bild (mit Chrome aus der SVG gerendert)
Aufruf: py ui/logo/make_logo.py
"""
from pathlib import Path
from PIL import Image, ImageDraw

OUT = Path(__file__).parent
W, H = 28, 24
C = {"k": "#231C12", "y": "#F6C431", "o": "#DD9A1F", "w": "#FFFFFF", "g": "#CDD6DA", "p": "#F2A0A0"}
MOSS, PAPER, INK, POLLEN = "#2F5D46", "#F2F4EF", "#18261E", "#EDC03A"


def in_e(x, y, cx, cy, rx, ry):
    return ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 <= 1


def sprite(lx=1, ly=0):
    """Gleiche Zeichnung wie sprite(flap=0, lx, ly) in ui/index.html."""
    col = [[None] * W for _ in range(H)]
    ids = [[0] * W for _ in range(H)]

    def put(x, y, c, i):
        if 0 <= x < W and 0 <= y < H:
            col[y][x], ids[y][x] = c, i

    bw, fw = (10, 6, 4.6, 3.2), (11, 7.6, 4.2, 3)
    for y in range(H):
        for x in range(W):
            if in_e(x, y, *bw):
                put(x, y, C["g"], 1)
            if in_e(x, y, 11, 14.5, 7, 5.3):
                put(x, y, C["k"] if x in (6, 7, 10, 11) else C["o"] if y >= 17 else C["y"], 2)
            if in_e(x, y, 19.5, 11.5, 5.8, 5.8):
                put(x, y, C["o"] if y >= 15 else C["y"], 3)
            if in_e(x, y, *fw):
                put(x, y, C["g"] if y + 0.5 >= fw[1] + fw[3] - 1.2 else C["w"], 4)
    put(3, 15, C["k"], 2)
    put(2, 15, C["k"], 2)
    ref = [r[:] for r in ids]
    for y in range(H):
        for x in range(W):
            a = ref[y][x]
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                yy, xx = y + dy, x + dx
                b = ref[yy][xx] if 0 <= yy < H and 0 <= xx < W else 0
                if (a == 0 and b > 0) or (a > 0 and b > a):
                    col[y][x] = C["k"]
                    break
    for x, y in ((18, 4), (17, 3), (17, 2), (16, 1), (17, 1), (22, 4), (23, 3), (23, 2), (23, 1), (24, 1)):
        col[y][x] = C["k"]
    for ex in (18, 22):
        col[10 + ly][ex + lx] = C["k"]
        col[11 + ly][ex + lx] = C["k"]
    for x, y in ((16, 13), (17, 13), (23, 13), (24, 13)):
        col[y][x] = C["p"]
    for x, y in ((19, 13), (20, 14), (21, 13)):
        col[y][x] = C["k"]
    return col


def bounds(col):
    pts = [(x, y) for y in range(H) for x in range(W) if col[y][x]]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def pixels(col, ox, oy):
    """(x, y, Farbe) je Pixel, verschoben."""
    return [(x + ox, y + oy, col[y][x]) for y in range(H) for x in range(W) if col[y][x]]


# Pollenspur hinter der Hummel, wie in der App
TRAIL = [(-3, 16, POLLEN), (-6, 18, POLLEN), (-5, 14, "#F6DE8A")]


def svg_rects(px, ox=0, oy=0):
    """Gleichfarbige Pixel einer Zeile zu einem Rechteck zusammenfassen."""
    rows = {}
    for x, y, c in px:
        rows.setdefault((y, c), []).append(x)
    out = []
    for (y, c), xs in sorted(rows.items()):
        xs.sort()
        start = prev = xs[0]
        for x in xs[1:] + [None]:
            if x is not None and x == prev + 1:
                prev = x
                continue
            out.append(f'<rect x="{start + ox}" y="{y + oy}" width="{prev - start + 1}" height="1" fill="{c}"/>')
            if x is not None:
                start = prev = x
    return "".join(out)


def layout(col, grid):
    """Hummel samt Spur in einer quadratischen Kachel mit `grid` Pixeln mitteln."""
    x0, y0, x1, y1 = bounds(col)
    tx0 = min(x0, 2 + min(t[0] for t in TRAIL))
    w, h = x1 - tx0 + 1, y1 - y0 + 1
    ox, oy = (grid - w) // 2 - tx0, (grid - h) // 2 - y0
    px = pixels(col, ox, oy)
    trail = [(2 + dx + ox, dy + oy, c) for dx, dy, c in TRAIL]
    return trail + px


def tile_svg(px, grid, bg, radius=0.22):
    r = grid * radius
    body = svg_rects(px)
    bgr = f'<rect width="{grid}" height="{grid}" rx="{r:.2f}" fill="{bg}"/>' if bg else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {grid} {grid}" width="512" height="512" '
            f'shape-rendering="crispEdges">{bgr}{body}</svg>\n')


def tile_png(px, grid, bg, size, radius=0.22):
    s = 8  # Überabtastung für runde Ecken
    big = grid * s * (size // grid + 1)
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    u = big / grid
    if bg:
        d.rounded_rectangle((0, 0, big - 1, big - 1), radius=big * radius, fill=bg)
    for x, y, c in px:
        d.rectangle((round(x * u), round(y * u), round((x + 1) * u) - 1, round((y + 1) * u) - 1), fill=c)
    return img.resize((size, size), Image.LANCZOS)


TEXT = "#000000"


def main():
    col = sprite(lx=1, ly=0)
    grid = 36
    px = layout(col, grid)

    for name, bg in (("qq-pollen-mark", MOSS), ("qq-pollen-mark-hell", PAPER), ("qq-pollen-hummel", None)):
        (OUT / f"{name}.svg").write_text(tile_svg(px, grid, bg), encoding="utf-8")
        tile_png(px, grid, bg, 512).save(OUT / f"{name}.png")
    tile_png(px, grid, MOSS, 180, radius=0).save(OUT / "apple-touch-icon.png")

    # Favicons: engere Kachel, damit die Hummel klein noch lesbar ist
    fpx = layout(col, 32)
    for size in (32, 64):
        tile_png(fpx, 32, MOSS, size, radius=0.2).save(OUT / f"favicon-{size}.png")

    # Waagrechtes Logo: Kachel + Schriftzug
    mark = svg_rects(px)
    logo = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1240 360" width="1240" height="360">\n'
        '<style>@import url("https://fonts.googleapis.com/css2?family=Schibsted+Grotesk:wght@600&amp;display=swap");'
        f'.t{{font:600 172px "Schibsted Grotesk",system-ui,sans-serif;letter-spacing:-0.02em;fill:{TEXT}}}</style>\n'
        f'<g transform="translate(20 20) scale({320 / grid})" shape-rendering="crispEdges">'
        f'<rect width="{grid}" height="{grid}" rx="{grid * 0.22:.2f}" fill="{MOSS}"/>{mark}</g>\n'
        '<text class="t" x="392" y="242">QQ Pollen</text>\n</svg>\n'
    )
    (OUT / "qq-pollen-logo.svg").write_text(logo, encoding="utf-8")
    print("fertig")


if __name__ == "__main__":
    main()
