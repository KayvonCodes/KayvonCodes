"""Draws the profile art from commits.csv.  python3 render.py  ->  assets/*.gif, *.png"""
import csv, datetime as dt, math, os, random, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__))
SCALE = 3
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16 + 1 / 32


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


INK, CREAM, GOLD, LIGHT, EDGE = map(rgb, ("#070708", "#F2EFE8", "#D4AF63", "#FFE8A3", "#9C7A33"))


def font(name, size):
    return ImageFont.truetype(f"{ROOT}/fonts/{name}.ttf", size)


def dither(t, ramp):
    """t in 0..1 (h, w) -> ordered-dithered colours from the ramp."""
    h, w = t.shape
    b = np.tile(BAYER, (h // 4 + 1, w // 4 + 1))[:h, :w]
    v = np.clip(t, 0, 0.9999) * (len(ramp) - 1)
    i = np.floor(v).astype(int)
    return np.array(ramp, np.uint8)[np.minimum(i + ((v - i) > b), len(ramp) - 1)]


def text_mask(s, f, spacing=0):
    w = int(sum(f.getlength(c) + spacing for c in s)) + 4
    im = Image.new("L", (w, f.size * 2))
    d = ImageDraw.Draw(im)
    d.fontmode = "1"
    x = 1
    for c in s:
        d.text((x, 2), c, font=f, fill=255)
        x += round(f.getlength(c)) + spacing
    a = np.array(im) > 127
    ys, xs = np.where(a)
    return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def stamp(img, mask, x, y, col):
    h, w = img.shape[:2]
    mh, mw = mask.shape
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + mw, w), min(y + mh, h)
    if x0 >= x1 or y0 >= y1:
        return
    m = mask[y0 - y:y1 - y, x0 - x:x1 - x]
    src = col[y0 - y:y1 - y, x0 - x:x1 - x][m] if isinstance(col, np.ndarray) else col
    img[y0:y1, x0:x1][m] = src


def sprite(rows, pal):
    w = max(map(len, rows))
    rows = [r.ljust(w, ".") for r in rows]
    m = np.array([[c != "." for c in r] for r in rows])
    c = np.array([[pal.get(c, (0, 0, 0)) for c in r] for r in rows], np.uint8)
    return m, c


def put(img, spr, x, y):
    stamp(img, spr[0], x, y, spr[1])


def outlined(img, mask, x, y, col, out=INK):
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (1, 1)):
        stamp(img, mask, x + dx, y + dy, out)
    stamp(img, mask, x, y, col)


def corners(h, w, steps=(5, 3, 2, 1, 1)):
    m = np.ones((h, w), bool)
    for i, s in enumerate(steps):
        for y in (i, h - 1 - i):
            m[y, :s] = m[y, w - s:] = False
    return m


def save_gif(frames, path, ms):
    keep = corners(*frames[0].shape[:2])
    packed = [f[..., 0].astype(np.uint32) << 16 | f[..., 1].astype(np.uint32) << 8 | f[..., 2] for f in frames]
    cols = np.unique(np.concatenate([np.unique(p) for p in packed]))
    assert len(cols) <= 255, f"{len(cols)} colours"
    pal = [v for c in cols for v in (int(c) >> 16, int(c) >> 8 & 255, int(c) & 255)]
    pal += [0] * (768 - len(pal))
    out, prev = [], None
    for p in packed:
        i = np.searchsorted(cols, p).astype(np.uint8)
        d = i.copy()
        if prev is not None:
            d[i == prev] = 255
        d[~keep] = 255
        prev = i
        im = Image.fromarray(d.repeat(SCALE, 0).repeat(SCALE, 1), "P")
        im.putpalette(pal)
        out.append(im)
    out[0].save(path, save_all=True, append_images=out[1:], duration=ms, loop=0, transparency=255, disposal=1, optimize=False)
    print(os.path.basename(path), len(frames), "frames", len(cols), "colours", os.path.getsize(path) // 1024, "KB")


# ---------- sprites ----------
P = {"k": rgb("#1A1A20"), "s": rgb("#E9B78C"), "w": CREAM, "g": GOLD, "l": LIGHT, "e": EDGE, "b": rgb("#2F6BFF"),
     "r": rgb("#FF5A4E"), "n": rgb("#23263A"), "c": rgb("#8FD3E8"), "d": rgb("#5C6AA8"), "y": rgb("#FFE8A3"), "o": rgb("#E8691E")}
BODY = ["......kkkk...", ".....kkkkkk..", ".....kkwkwk..", ".....ssssss..", ".gg..wwwww...", "gllg.kkkkkss.",
        "gllgswwwww...", "gggg.kkkkk..."]
LEGS = [["....dd..dd...", "...dd....dd..", "..kk......kk."], [".....dddd....", ".....dd.dd...", "....kk..k...."],
        ["......dd.....", ".....ddd.....", "......kk....."], [".....dddd....", "....dd.ddd...", "....k....kk.."]]
THIEF = [sprite(BODY + l, P) for l in LEGS]
CAR = ["........{}........", "......nnnnnnn......", ".....ncccncccn.....", "..wwwwwwnwwwwwwww..", ".wwwwwwwnwwwwwwwwy.",
       ".nnnnnnnnnnnnnnnnn.", ".nnkkknnnnnnkkknnn.", "...kdk......kdk....", "...kkk......kkk...."]


def car(t):
    top = "rrb" if t % 6 < 3 else "wbb"
    return sprite([CAR[0].format(top)] + CAR[1:], P)


# ---------- banner ----------
def load():
    with open(f"{ROOT}/commits.csv") as f:
        return {dt.date.fromisoformat(r["date"]): int(r["commits"]) for r in csv.DictReader(f)}


def banner(only=None):
    W, H, N = 420, 212, 120
    data = load()
    end = max(data)
    counts = [data.get(end - dt.timedelta(29 - i), 0) for i in range(30)]
    total, days = sum(data.values()), sum(1 for v in data.values() if v)
    top = max(counts)
    rnd = random.Random(7)
    yy, xx = np.mgrid[0:H, 0:W]
    arc = (146 + ((np.arange(W) - 210) / 210) ** 2 * 18).round().astype(int)

    glow = np.clip(1 - np.hypot((xx - 225) / 330, (yy - 168) / 135), 0, 1)
    sky = dither(np.clip(yy / 170 * .42 + glow * .72, 0, 1), [rgb(c) for c in
                 ("#0A0B1E", "#12143A", "#231C5C", "#45277A", "#7A3480", "#B94A6B", "#E8743F", "#F5A94A", "#FFD98A")])
    stars = [(rnd.randrange(W), rnd.randrange(80), rnd.randrange(N)) for _ in range(70)]
    for x, y, p in stars:
        sky[y, x] = rgb("#8D86C9")

    # the moon is a vault door
    mx, my, R = 352, 46, 31
    r, a = np.hypot(xx - mx, yy - my), np.arctan2(yy - my, xx - mx)
    moon = r <= R
    shade = np.clip(.62 - ((xx - mx) + (yy - my)) / (R * 3.2), 0, 1)
    sky[moon] = dither(shade, [EDGE, GOLD, rgb("#F3D98B"), LIGHT])[moon]
    sky[(r > R - 1) & moon] = EDGE
    sky[(abs(r - 24) < .6)] = EDGE
    for k in range(12):
        x, y = round(mx + 27.5 * math.cos(k * math.pi / 6)), round(my + 27.5 * math.sin(k * math.pi / 6))
        sky[y:y + 2, x:x + 2] = EDGE

    # far skyline
    x = 0
    while x < W:
        w, h = rnd.randrange(7, 17), rnd.randrange(10, 34)
        for i in range(x, min(x + w, W)):
            sky[arc[i] - h:arc[i], i] = rgb("#3A2160")
        x += w

    # one building per day, taller = more commits
    city = np.zeros((H, W, 3), np.uint8)
    solid = np.zeros((H, W), bool)
    windows = []
    for i, c in enumerate(counts):
        x0 = i * 14 + 1
        base = int(arc[x0:x0 + 12].max())
        h = 6 + rnd.randrange(5) if c == 0 else 12 + round(56 * math.sqrt(c / top))
        body = rgb(("#17152F", "#1C1838", "#141329")[i % 3])
        y0 = base - h
        city[y0:base + 4, x0:x0 + 12] = body
        solid[y0:base + 4, x0:x0 + 12] = True
        city[y0:base + 4, x0] = rgb("#3B2F63")
        city[y0, x0:x0 + 12] = rgb("#5A4585") if c else rgb("#3B2F63")
        if c:
            for y in range(y0 + 3, base - 2, 4):
                for xw in (x0 + 2, x0 + 5, x0 + 8):
                    lit = rnd.random() < .5 + .45 * math.sqrt(c / top)
                    windows.append((xw, y, lit, rnd.randrange(N), rnd.random() < .16))
        if c == top:  # the record day gets a mast
            city[y0 - 9:y0, x0 + 6] = rgb("#5A4585")
            solid[y0 - 9:y0, x0 + 6] = True
            mast = (x0 + 6, y0 - 10)

    name = text_mask("Kay", font("ArchivoBlack", 66))
    nh, nw = name.shape
    nx, ny = 210 - (nw + 14) // 2, 14
    face = dither(np.clip(np.mgrid[0:nh, 0:nw][0] / nh * 1.1 - .15, 0, 1), [rgb("#FFFFFF"), CREAM, LIGHT, GOLD])
    base_y = int(np.where(name[:, :nw // 3].any(1))[0].max()) + 1

    f8, label = font("ArchivoBlack", 15), f"{total:,} commits in {days} days"
    lab = text_mask(label, f8, 1)
    ground, water_top = arc + 15, arc + 17
    frames = []
    for t in range(N) if only is None else only:
        im = sky.copy()
        for x, y, p in stars:
            if (t + p) % 40 < 5:
                im[y, x] = CREAM
        # wheel on the vault moon
        for k in range(3):
            th = k * math.pi / 3 + t / N * math.pi * 2 / 3
            for q in range(-17, 18):
                x, y = round(mx + q * math.cos(th)), round(my + q * math.sin(th))
                im[y:y + 2, x:x + 2] = EDGE
        im[(abs(r - 13) < 1.1)] = EDGE
        im[r < 5] = GOLD
        im[(r >= 4) & (r < 5.5)] = EDGE
        # searchlights
        for sx, ph, amp in ((60, 0, .42), (372, 2.4, .38)):
            ang = -math.pi / 2 + amp * math.sin(2 * math.pi * t / N + ph)
            dx, dy = xx - sx, yy - 158
            along = dx * math.cos(ang) + dy * math.sin(ang)
            off = abs(-dx * math.sin(ang) + dy * math.cos(ang))
            b = np.tile(BAYER, (H // 4 + 1, W // 4 + 1))[:H, :W]
            beam = (along > 0) & (off < 2 + along * .085) & (b < .42 * (1 - along / 190)) & (r > R)
            im[beam] = rgb("#C9B6E8")
        # clouds
        for cx, cy, s in ((40, 34, 1), (268, 26, 1), (120, 88, 1)):
            X = cx + round(6 * math.sin(2 * math.pi * t / N + cx))
            puff = np.zeros((H, W), bool)
            for ox, oy, q in ((6, 7, 5), (14, 3, 7), (24, 1, 9), (35, 4, 6), (43, 8, 4)):
                puff |= np.hypot(xx - X - ox, yy - cy - oy) <= q
            puff &= (yy <= cy + 9) & (r > R)
            im[puff] = rgb("#4A3088")
            up = puff & ~np.roll(puff, 3, 0)
            im[puff & (yy < cy + 5)] = rgb("#6A48A8")
            im[up] = rgb("#A07BD6")
        # name
        for d in (3, 2, 1):
            stamp(im, name, nx + d, ny + d, rgb("#1B1240"))
        stamp(im, name, nx, ny, face)
        dot = np.ones((10, 10), bool)
        for d in (3, 2, 1):
            stamp(im, dot, nx + nw + 4 + d, ny + base_y - 10 + d, rgb("#1B1240"))
        stamp(im, dot, nx + nw + 4, ny + base_y - 10, LIGHT if t % 40 < 5 else GOLD)
        # city
        im[solid] = city[solid]
        for x, y, lit, p, flick in windows:
            on = lit != (flick and (t + p) % N < 30)
            im[y:y + 2, x:x + 2] = (LIGHT if (x + y) % 3 else GOLD) if on else rgb("#2B2450")
        im[mast[1]:mast[1] + 2, mast[0]:mast[0] + 1] = rgb("#FF5A4E") if t % 20 < 10 else rgb("#5A4585")
        # promenade
        for x in range(W):
            g0, g1 = arc[x] + 3, ground[x]
            im[g0:g1, x] = rgb("#0E0D1C")
            im[g0, x] = rgb("#4A3A78")
            im[g1 - 2:g1, x] = EDGE
            im[g1 - 2, x] = GOLD
        above = im.copy()
        # wavy reflection, refreshed every third frame
        tw = t // 3 * 3
        for x in (0,):
            depth = yy - water_top[None, :]
            wav = np.round(1.2 * np.sin(yy * .9 + 2 * math.pi * tw * 4 / N) + (1 + depth / 16) * np.sin(yy * .33 - 2 * math.pi * tw * 2 / N)).astype(int)
            sx = np.clip(xx + wav, 0, W - 1)
            sy = np.clip(arc[sx] + 2 - np.maximum(depth, 0) * 2, 0, H - 1)
            ref = above[sy, sx].astype(int)
            lum = ref.sum(2)
            wt = np.full((H, W, 3), rgb("#0D1030"), np.uint8)
            wt[lum > 150] = rgb("#1B1A4A")
            wt[lum > 330] = rgb("#4A2F6E")
            wt[lum > 470] = rgb("#8A5A4C")
            wt[(lum > 600) & (sy > 88)] = GOLD
            wt[(lum > 330) & (sy < 88)] = rgb("#3A2C6C")
            crest = (np.sin(xx * .16 + yy * 1.7 + 2 * math.pi * tw * 2 / N) + np.sin(xx * .05 - yy * .8)) > 1.72
            wt[crest] = rgb("#5E63B8")
            m = depth >= 0
            im[m] = wt[m]
        im[ground, np.arange(W)] = INK
        im[ground + 1, np.arange(W)] = INK
        # the chase
        tx = -24 + round(t * 500 / N)
        for off, spr, h, bob in ((0, THIEF[t // 2 % 4], 11, t // 2 % 2), (-44, car(t), 9, 0)):
            x = tx + off
            c = min(max(x + 8, 0), W - 1)
            put(im, spr, x, int(ground[c]) - 2 - h - bob)
        # label
        outlined(im, lab, 210 - lab.shape[1] // 2, 190, CREAM)
        frames.append(im)
    return frames


# ---------- the four vaults ----------
def vaults(only=None):
    W, H, N = 420, 114, 80
    yy, xx = np.mgrid[0:H, 0:W]
    rnd = random.Random(3)
    ramps = [("#3A1230", "#8A2F3C", "#D9622F", "#F5A94A", "#FFE0A0"), ("#2A1366", "#6B2C91", "#C2458A", "#F2786B", "#FFC27A"),
             ("#071A3A", "#0B3560", "#13658C", "#2F9DB4", "#9BE3DC"), ("#050914", "#0A1A33", "#0F3350", "#1B5A6E", "#4FA59A")]
    skies = [dither(np.clip(yy / 74, 0, 1), [rgb(c) for c in q]) for q in ramps]
    b = np.tile(BAYER, (H // 4 + 1, W // 4 + 1))[:H, :W]
    pos = np.clip((xx - 52) / 105, 0, 2.9999)
    seg = np.floor(pos).astype(int)
    fr = np.clip((pos - seg - .5) * 3 + .5, 0, 1)
    pick = seg + (fr > b)
    bg = np.choose(pick[..., None], skies)
    arc = (72 + ((np.arange(W) - 210) / 210) ** 2 * 9).round().astype(int)
    im = bg
    d = lambda x, y, w, h, c: im.__setitem__((slice(max(y, 0), max(y + h, 0)), slice(max(x, 0), max(x + w, 0))), rgb(c))
    disc = lambda x, y, r, c, half=False: im.__setitem__((np.hypot(xx - x, yy - y) <= r) & ((yy <= y) | (not half)), rgb(c))

    # 1 souk: sun, domes, minaret
    disc(30, 44, 15, "#FFE8A3")
    for x, r in ((44, 11), (70, 8), (20, 7)):
        disc(x, 56, r, "#5A1F2E", True); disc(x - 1, 55, r - 3, "#7A2F38", True)
        d(x - r, 56, 2 * r + 1, 24, "#5A1F2E"); d(x, 56 - r - 5, 1, 6, "#FFE8A3")
        d(x - 2, 64, 5, 14, "#2C0F1C"); d(x - 1, 63, 3, 1, "#2C0F1C")
    d(84, 28, 5, 50, "#5A1F2E"); d(82, 38, 9, 2, "#7A2F38"); d(85, 23, 3, 5, "#7A2F38"); d(86, 18, 1, 5, "#FFE8A3")
    # 2 getaway: striped sunset, palms
    disc(157, 50, 20, "#FFE0A0")
    for i, y in enumerate((44, 50, 56, 62)):
        m = (np.hypot(xx - 157, yy - 50) <= 20) & (yy >= y) & (yy < y + 1 + i // 2 + 1)
        im[m] = rgb("#F2786B")
    for px, hgt in ((124, 32), (192, 26)):
        for k in range(hgt):
            d(px + round(3 * math.sin(k / hgt * 1.5)), 76 - k, 2, 1, "#2A1240")
        tx, ty = px + 3, 76 - hgt
        for ang in (-2.9, -2.3, -1.2, -.5, .1, 2.9):
            for q in range(12):
                d(round(tx + q * math.cos(ang)), round(ty + q * math.sin(ang) + q * q * .055), 2, 1, "#2A1240")
    # 3 yacht: moon and sea
    disc(292, 20, 9, "#F2EFE8"); disc(296, 18, 8, "#0B3560")
    # 4 swiss: alps
    for px, ph, w in ((348, 34, 30), (376, 50, 40), (408, 38, 32)):
        for x in range(max(px - w, 318), min(px + w, W)):
            h = ph * (1 - abs(x - px) / w) + (x * 7 % 5 - 2) * .6
            if h > 0:
                y0 = 80 - round(h)
                im[y0:84, x] = rgb("#16263F" if x > px else "#1F3654")
                cap = round(max(0, h - ph * .62) * .9)
                im[y0:y0 + cap, x] = rgb("#F2EFE8" if x <= px else "#A9BCD0")
    # rolling ground, except the sea
    for x in range(W):
        sea = 238 < x < 326
        g = arc[x]
        im[g:, x] = rgb("#0B1730" if sea else "#0E0D1C")
        im[g, x] = rgb("#2F9DB4" if sea else "#9C7A33")
    t_ = np.clip((yy - 84) / 40, 0, 1)
    low = yy >= arc[None, :] + 5
    im[low] = dither(t_, [rgb("#1B1636"), rgb("#0E0D1C"), INK])[low]
    # the vault door in the mountain
    vx, vy = 368, 66
    vr = np.hypot(xx - vx, yy - vy)
    im[vr <= 13] = EDGE
    im[vr <= 11] = dither(np.clip(.6 - (xx - vx + yy - vy) / 36, 0, 1), [EDGE, GOLD, LIGHT])[vr <= 11]
    im[abs(vr - 8.5) < .5] = EDGE
    stars = [(x, y, rnd.randrange(N)) for x, y in ((rnd.randrange(235, W), rnd.randrange(34)) for _ in range(45)) if y < 26]

    f1 = font("ArchivoBlack", 12)
    names = [("Dubai Souk", 52), ("Getaway", 157), ("Yacht", 262 + 14), ("Swiss Vault", 364)]
    yacht = sprite(["............w...........", "............wr..........", ".........wwwwwww........", ".........wncncnw........",
                    "......wwwwwwwwwwwww.....", "......wncncncncncnw.....", "wwwwwwwwwwwwwwwwwwwwwwww", ".wwwwwwwwwwwwwwwwwwwwww.",
                    "..gggggggggggggggggggg..", "...nnnnnnnnnnnnnnnnnn..."], P)
    sport = lambda k: sprite(["......rrrrr.......", "....rrcccrrr......", ".rrrrrrrrrrrrrrr..", "rrrrrrrrrrrrrrrry.",
                              "rrkkkrrrrrrkkkrrr.", "..k{}k......k{}k....".format(*("dw" if k else "wd")), "..kkk......kkk...."], P)
    base, frames = im.copy(), []
    for t in range(N) if only is None else only:
        im = base.copy()
        for x, y, p in stars:
            if tuple(base[y, x]) not in (CREAM,):
                im[y, x] = CREAM if (t + p) % 40 < 8 else rgb("#4FA59A")
        # aurora over the alps
        for k, (cy, col) in enumerate(((14, "#7FC99B"), (20, "#4FA59A"))):
            for x in range(330, W):
                y = round(cy + 4 * math.sin(x * .09 + k + 2 * math.pi * t / N) + 2 * math.sin(x * .21 - 2 * math.pi * t / N))
                for q in range(9):
                    if BAYER[(y - q) % 4, x % 4] < .75 - q * .075 and y - q >= 0:
                        if yy[y - q, 0] < 30:
                            im[y - q, x] = rgb(col)
        put(im, yacht, 262, 63 + round(.9 * math.sin(2 * math.pi * t * 2 / N)))
        for x in range(239, 326):
            for q in (1, 3):
                if math.sin(x * .35 + q * 2 + 2 * math.pi * t * 2 / N) > .6:
                    im[arc[x] + q, x] = rgb("#5FC3D0")
        # car with road dashes sliding past
        for x in range(112, 206):
            if (x + t) % 10 < 5:
                im[arc[x] + 3, x] = GOLD
        put(im, sport(t // 2 % 2), 148, 66 + (t % 16 < 2))
        # turning wheel
        for k in range(3):
            th = k * math.pi / 3 + t / N * math.pi / 3 * 2
            for q in range(-6, 7):
                im[round(vy + q * math.sin(th)), round(vx + q * math.cos(th))] = EDGE
        im[vr < 2] = LIGHT
        # souk lanterns
        for k, x in enumerate((12, 32, 57, 76, 95)):
            im[60:62, x:x + 2] = LIGHT if (t + k * 17) % 40 < 30 else rgb("#F5A94A")
        for i, (n, cx) in enumerate(names):
            m = text_mask(n.upper(), f1, 1)
            y = 86 + round(((cx - 210) / 210) ** 2 * 3)
            outlined(im, m, cx - m.shape[1] // 2, y, CREAM)
        frames.append(im)
    return frames


# ---------- buttons ----------
def button(path, label=None, icon=None, fill="#1F1F23", hi="#3B3B44", ink=CREAM):
    H = 18
    lab = text_mask(label, font("ArchivoBlack", 11), 0) if label else np.zeros((1, 0), bool)
    W = (8 + lab.shape[1] + 8) if label else 19
    im = np.zeros((H, W, 3), np.uint8)
    im[:] = rgb(fill)
    im[0] = rgb(hi)
    im[-2:] = INK
    if label:
        asc = text_mask("H", font("ArchivoBlack", 11)).shape[0]
        stamp(im, lab, 8, 4 + (8 - asc) // 2, ink)
    if icon:
        put(im, sprite(icon, {"w": ink}), (W - 11) // 2, 3)
    a = np.dstack([im, corners(H, W, (1,)) * np.uint8(255)])
    Image.fromarray(a.repeat(SCALE, 0).repeat(SCALE, 1)).save(path)


CAMERA = ["..wwwwwww..", ".w.......w.", "w......w..w", "w...www...w", "w..w...w..w", "w..w...w..w", "w..w...w..w", "w...www...w",
          "w.........w", ".w.......w.", "..wwwwwww.."]

if __name__ == "__main__":
    out = f"{ROOT}/assets"
    if len(sys.argv) > 1:  # preview stills
        for n, f in (("banner", banner), ("vaults", vaults)):
            for i, a in zip((20, 60), f([20, 60])):
                Image.fromarray(a.repeat(2, 0).repeat(2, 1)).save(f"{sys.argv[1]}/{n}{i}.png")
    else:
        save_gif(banner(), f"{out}/banner.gif", 80)
        save_gif(vaults(), f"{out}/vaults.gif", 80)
    button(f"{out}/instagram.png", icon=CAMERA)
    button(f"{out}/heist.png", "SEE HEIST  >", fill="#D4AF63", hi="#FFE8A3", ink=INK)
