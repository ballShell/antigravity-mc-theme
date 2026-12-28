"""原创的 16×16 方块纹理。对照真实方块的色阶、起伏和纹理走向，用规则生成，不含游戏贴图。

例如：石头是一道道横向短划，原木是一列一列的竖纹，凝灰岩往右上斜，下界岩是一团团的小疙瘩，砖和木板的缝落在同样的行距上。
tile(name) 返回 16 行 16 列的颜色；"" 为镂空。LOOK 里记着每种方块该有的平均色和明暗起伏，tools/check.py 会核对。
"""
import functools
import math
import random

N = 16


SALT = 0                                                                        # 变体用的种子偏移


def rng(seed):
    return random.Random(seed + SALT)


# ---------- 画法 ----------
def noise(seed, cx, cy, shear=0.0):
    """首尾相接的平滑噪声：横向 cx 个、纵向 cy 个起伏。shear 为 1 时纹理往右上斜。"""
    r = rng(seed)
    g = [[r.random() for _ in range(cx)] for _ in range(cy)]
    s = lambda t: t * t * (3 - 2 * t)
    out = []
    for y in range(N):
        row = []
        for x in range(N):
            u, v = ((x + shear * y) % N) / N * cx, y / N * cy
            i, j, a, b = int(u), int(v), s(u % 1), s(v % 1)
            p = lambda q, w: g[(j + w) % cy][(i + q) % cx]
            row.append((p(0, 0) * (1 - a) + p(1, 0) * a) * (1 - b) + (p(0, 1) * (1 - a) + p(1, 1) * a) * b)
        out.append(row)
    return out


def grain(seed):
    r = rng(seed)
    return [[r.random() for _ in range(N)] for _ in range(N)]


def blend(*parts):
    return [[sum(k * n[y][x] for k, n in parts) for x in range(N)] for y in range(N)]


def pals(text):
    """"#颜色 份数" 交替写成一行，从暗到亮。"""
    q = text.split()
    return list(zip(q[::2], map(float, q[1::2])))


def rank(n, text, where=None):
    """按明暗排名分配色阶。where 只处理其中一部分格子，其余留空。"""
    pal = pals(text)
    order = sorted((n[y][x], y, x) for y in range(N) for x in range(N) if where is None or where[y][x])
    out, total, k, acc = [[""] * N for _ in range(N)], sum(p for _, p in pal), 0, pal[0][1]
    for i, (_, y, x) in enumerate(order):
        while (i + .5) / len(order) * total >= acc and k < len(pal) - 1:
            k += 1
            acc += pal[k][1]
        out[y][x] = pal[k][0]
    return out


def cells(seed, n, jitter=.62, sx=1.0):
    """分块：每个像素到最近、次近中心的距离，以及相对最近中心的偏移。sx 大于 1 时块更扁宽。"""
    r, pts = rng(seed), []
    wrap = lambda d, m: (d + m / 2) % m - m / 2
    far = lambda ax, ay, bx, by: math.hypot(wrap(ax - bx, N) / sx, wrap(ay - by, N))
    need, miss = N / math.sqrt(n) * jitter * 1.3 / math.sqrt(sx), 0
    while len(pts) < n:
        q = (r.uniform(0, N), r.uniform(0, N))
        if all(far(*q, *p) > need for p in pts):
            pts.append(q)
        else:
            miss += 1
            if miss > 400:
                need, miss = need * .94, 0
    out = []
    for y in range(N):
        row = []
        for x in range(N):
            d = sorted((far(x + .5, y + .5, a, b), i) for i, (a, b) in enumerate(pts))
            a, b = pts[d[0][1]]
            row.append((d[0][0], d[1][0], d[0][1], wrap(x + .5 - a, N) / sx, wrap(y + .5 - b, N)))
        out.append(row)
    return out


def lumps(seed, n, seam=1.0, slope=.5, rough=.35, sx=1.0, uneven=.4):
    """一堆挤在一起的石块：左上受光、右下背光，石块之间的缝发暗。返回明暗值。"""
    c, g, r = cells(seed, n, sx=sx), grain(seed + 7), rng(seed + 9)
    tone = [r.uniform(-uneven, uneven) for _ in range(n)]
    return [[seam * min(1, (q[1] - q[0]) / 1.8) - slope * (q[3] + q[4]) / 2 + tone[q[2]] + rough * g[y][x] for x, q in enumerate(row)] for y, row in enumerate(c)]


def strokes(t, seed, *marks, dx=1, dy=0):
    """在底色上画一道道短划。marks 为 (颜色, 总格数, 最短, 最长)；同色的短划不上下相贴。"""
    r = rng(seed)
    for col, total, lo, hi in marks:
        done = tries = 0
        while done < total and tries < 6000:
            tries += 1
            n, x, y = r.randint(lo, hi), r.randrange(N), r.randrange(N)
            at = [((x + i * dx) % N, (y + i * dy) % N) for i in range(n)]
            if tries < 5000 and any(t[(b + s) % N][a] == col for a, b in at for s in ((-1, 1) if dy == 0 else (0,))):
                continue
            for a, b in at:
                done += t[b][a] != col
                t[b][a] = col
    return t


def flat(c):
    return [[c] * N for _ in range(N)]


def stamp(t, x, y, art, pal):
    """盖一个小图案，空格和点不画。"""
    for j, row in enumerate(art):
        for i, k in enumerate(row):
            if k in pal:
                t[(y + j) % N][(x + i) % N] = pal[k]
    return t


def copy(t):
    return [r[:] for r in t]


def capped(top, base, seed, depth, drip=2):
    """上沿盖着一层表土，往下参差地挂着。"""
    r, out, d = rng(seed), copy(base), depth
    for x in range(N):
        d = max(depth - 1, min(depth + drip, d + r.choice((-1, -1, 0, 1, 1))))
        for y in range(d):
            out[y][x] = top[y][x]
    return out


def ore(name, seed, art, pal, spots):
    """把几种形状的矿石嵌进底岩，矿石下方的石头略暗。spots 为 (列, 行, 第几种形状)。"""
    t = copy(tile(name))
    for x, y, k in spots:
        stamp(t, x, y, art[k], pal)
    return t


def bark(seed, text, low=2, high=6):
    """树皮：一列亮一列暗，每列由长短不一的竖条接成，零星几道深色的裂口。"""
    r, v = rng(seed), [[0.0] * N for _ in range(N)]
    for x in range(N):
        base, y, end = (-.2 if x % 2 else .2) + r.uniform(-.12, .12), r.randrange(N), 0
        while end < N:
            k = base + r.gauss(0, .3)
            for i in range(r.randint(low, high)):
                if end < N:
                    v[(y + end) % N][x] = k + r.uniform(-.05, .05)
                    end += 1
    return rank(v, text)


def boards(seed, text, joints=((9, 0), (2, 2))):
    """木板：四条横板，每条三行加一道暗缝，纹路是横向的长丝，板与板的接头很淡。text 从暗到亮七色，前两色是缝。"""
    r, pal, out = rng(seed), [c for c, _ in pals(text)], []
    level = ((6, 5, 5, 4), (5, 4, 4, 3), (4, 3, 3, 2), (0, 0, 0, 1))           # 每条板从上往下渐暗
    for y in range(N):
        row, x, done, last = [""] * N, r.randrange(N), 0, None
        up = y // 4 % 2                                                        # 相邻两条板深浅略有不同
        while done < N:
            c = r.choice([q for q in level[y % 4] if q != last] or [level[y % 4][0]])
            last = c
            for _ in range(r.randint(2, 7)):
                if done < N:
                    row[(x + done) % N] = pal[max(0, c - (up and y % 4 < 3 and r.random() < .35))]
                    done += 1
        out.append(row)
    for x, b in joints:
        for j in range(3):
            out[b * 4 + j][x] = pal[3 if j == 0 else 2]
    return out


def courses(seed, rows, body, hi, lo, seam, rough=.8):
    """砌体。rows 为每一皮 (高度, 竖缝的列)；每块砖上沿受光、下沿背光，砖面有细微深浅。body 从暗到亮。"""
    r, out, n, g = rng(seed), [], noise(seed + 1, 7, 9), grain(seed + 2)
    for h, cuts in rows:
        shade = {}
        for y in range(h):
            row = []
            for x in range(N):
                b = sum(x > c for c in cuts) % len(cuts)
                s = shade.setdefault(b, r.uniform(-.18, .18))
                j = len(out)
                v = .5 + s + rough * (.6 * (n[j][x] - .5) + .3 * (g[j][x] - .5)) - .22 * (y / max(1, h - 2) - .5)
                c = body[max(0, min(len(body) - 1, int(v * len(body))))]
                left, right = (x - 1) % N in cuts, (x + 1) % N in cuts
                if y == h - 1 or x in cuts:
                    c = seam if g[j][x] < .78 else lo
                elif y == 0 and not right and g[j][x] < .86:
                    c = hi
                elif (y == h - 2 or right) and h > 4 and g[j][x] < .8:
                    c = lo
                elif left and g[j][x] < .5:
                    c = hi
                row.append(c)
            out.append(row)
    return out


# ---------- 色阶 ----------
NETHER = "#421717 14 #511717 26 #531c1c 45 #592222 17 #662828 72 #733232 68 #864342 14"
STONE = ("#696969", "#747474", "#7f7f7f", "#8f8f8f")
DEEP = "#30303a 26 #3d3d44 70 #515152 78 #646465 58 #79797a 24"
GREENS = "#4d7f2c 12 #588f33 22 #639e3a 30 #70ae44 22 #82bf55 10 #96cc6a 4"
EMIT = {"#ffb04a", "#f0701a", "#ffd98a", "#2fd0cf", "#4fe6e0", "#ffd54a", "#fff3c0", "#f7c8ff"}   # 这些颜色自己会发光

# 每种方块在游戏里的平均色和明暗起伏（量出来的数值），检查时用来核对没有画偏
LOOK = {"netherrack": ("#622626", 13.6), "nether_brick": ("#2c161a", 8.8), "nylium": ("#6b1b1b", 17.1), "nylium_top": ("#831f1f", 16.4), "wart": ("#730302", 9.9), "stem": ("#5d1a1e", 8.6),
        "basalt": ("#49494e", 16.1), "blackstone": ("#2a2429", 15.7), "glowstone": ("#ac8354", 62.3), "shroomlight": ("#f19347", 39.9), "magma": ("#8e3f1f", 43.9), "quartz_ore": ("#76423e", 49.6),
        "gold_ore": ("#73372a", 43.6), "end_stone": ("#dcdf9e", 17.2), "end_brick": ("#dae0a2", 23.1), "obsidian": ("#0f0b19", 15.2), "purpur": ("#aa7eaa", 17.7), "chorus": ("#5e395e", 26.8),
        "stone": ("#7e7e7e", 10.8), "deepslate": ("#505053", 21.1), "cobble": ("#807f80", 29.4), "cobbled_deepslate": ("#4d4d51", 20.8), "deepslate_brick": ("#474747", 22.0), "deepslate_tile": ("#373737", 14.9),
        "cracked_tile": ("#353535", 14.7), "reinforced": ("#666d65", 51.9), "sculk": ("#0d1c22", 9.3), "catalyst": ("#4d5e5a", 66.0), "dripstone": ("#866c5d", 19.6), "tuff": ("#6c6d67", 20.4), "dirt": ("#866043", 23.1),
        "grass": ("#7f6b42", 27.9), "oak_log": ("#6d5533", 21.5), "spruce_log": ("#3b2611", 9.8), "planks": ("#a2834f", 24.9), "spruce_planks": ("#735531", 17.0), "snow": ("#f9fefe", 2.4),
        "coal_ore": ("#6a6a69", 30.0), "copper_ore": ("#7d7e78", 18.0), "iron_ore": ("#88817b", 19.8)}


def tile(name):
    """name 可以带变体编号，例如 dirt:2，纹理规则相同、花纹不同。"""
    return _tile(f"{name}:{SALT // 1000}" if SALT and ":" not in name else name)


@functools.cache
def _tile(name):
    global SALT
    base, _, k = name.partition(":")
    old, SALT = SALT, int(k or 0) * 1000
    try:
        t = TILES[base]()
    finally:
        SALT = old
    assert len(t) == N and all(len(r) == N for r in t), name
    return t


# ---------- 下界 ----------
def nylium():
    """表面一层鲜红的菌丝，往下变成暗红，丝丝缕缕挂在下界岩上。"""
    r, t, top = rng(4), copy(tile("netherrack")), tile("nylium_top")
    d = 6
    for x in range(N):
        d = max(4, min(8, d + r.choice((-2, -1, 0, 1, 2))))
        for y in range(d):
            t[y][x] = r.choice(("#bd3031", "#ac2020", "#ac2020", "#941818")) if y == 0 else r.choice(("#ac2020", "#941818", "#941818")) if y == 1 else r.choice(("#941818", "#7b0202", "#7b0202")) if y == 2 else r.choice(("#7b0202", "#6a0503", "#5b0202", "#5b0202"))
        if r.random() < .3:
            t[min(15, d + r.randrange(1, 4))][x] = "#6a0503"
    return t


def wart():
    t = strokes(flat("#7b0202"), 3, ("#5b0202", 58, 1, 3), ("#6a0503", 46, 1, 3), dx=0, dy=1)
    for x, y, a in ((2, 1, "ab"), (9, 2, "a"), (13, 5, "ba"), (5, 6, "a"), (10, 8, "ab"), (1, 10, "a"), (7, 12, "ba"), (14, 13, "a"), (4, 14, "ab")):
        stamp(t, x, y, [a[0], a[-1]], {"a": "#ac2020", "b": "#941818"})
    return t


def stem():
    """绯红菌柄：紫褐的底，鲜红的筋弯弯曲曲往上爬，偶尔分叉。"""
    t = rank(blend((.55, noise(15, 8, 5)), (.45, grain(3))), "#442131 45 #4b2737 39 #562c3e 22")
    g, red = noise(16, 6, 6), {}
    for x0, p, q in ((1, 0, 1.2), (5, 2.1, 3), (9, 4.4, .4), (13, 1.1, 5)):
        for y in range(N):
            a = 2 * math.pi * y / N
            red[round(x0 + 1.5 * math.sin(a + p) + 1.1 * math.sin(2 * a + q)) % N, y] = 1
    for x, y in ((3, 4), (4, 5), (11, 9), (12, 10), (7, 13), (8, 14)):
        red[x, y] = 1
    for x, y in red:
        for d in (-1, 1):
            if ((x + d) % N, y) not in red and g[y][x] + (d > 0) * .25 > .42:
                t[y][(x + d) % N] = "#521810"
    for x, y in red:
        t[y][x] = ("#7b0202", "#7b0202", "#890f0f", "#961515", "#b12727")[min(4, int(g[y][x] * 5.4))]
    return t


def glowstone():
    """褐色的脉网里嵌着一簇簇发光的晶体，中间最白。"""
    t = rank(blend((.5, noise(8, 6, 6)), (.5, grain(9))), "#6f4522 50 #734e26 28 #855029 33 #88683a 33")
    big, mid, tiny = [" yY ", "ywwY", "ycwY", " bYb"], [" yY", "ywc", "bYb"], ["yc", "bY"]
    for x, y, a in ((0, 1, mid), (5, 0, big), (11, 1, mid), (14, 5, mid), (3, 6, mid), (8, 5, tiny), (10, 7, big), (0, 11, big), (6, 11, mid), (13, 13, mid), (10, 13, tiny)):
        stamp(t, x, y, a, {"w": "#ffffff", "c": "#fff0da", "y": "#fbda74", "Y": "#fff0da" if a is not tiny else "#fbda74", "b": "#cc8654"})
    return t


def shroomlight():
    c, g = cells(14, 11, .7), grain(4)
    return rank([[-q[0] * .9 + min(1.4, q[1] - q[0]) * .9 - .25 * (q[3] + q[4]) + .5 * g[y][x] for x, q in enumerate(row)] for y, row in enumerate(c)],
                "#b62f09 9 #d7510b 37 #e47205 50 #fe8738 41 #feac6d 58 #ffc67f 33 #fedd9f 21 #fdf4b4 7")


def magma():
    """暗红的岩块，之间裂着细细的岩浆缝。"""
    c, n = cells(23, 8, .7), noise(3, 6, 6)
    edge = sorted(q[1] - q[0] for row in c for q in row)[95]
    hot = [[q[1] - q[0] <= edge for q in row] for row in c]
    a = rank(blend((.6, n), (.4, grain(5))), "#ca4e06 30 #e66410 30 #f0701a 23 #f89e44 11 #ffb04a 3", hot)
    b = rank(lumps(6, 15), "#421717 30 #511b1b 40 #662828 68 #733232 22", [[not v for v in row] for row in hot])
    return [[a[y][x] or b[y][x] for x in range(N)] for y in range(N)]


# ---------- 末地 ----------
def end_stone():
    """浅黄绿色，布满弯弯曲曲的细纹。"""
    a, b, g = noise(31, 7, 8), noise(37, 9, 7), grain(3)
    return rank([[min(abs(a[y][x] - .5), .8 * abs(b[y][x] - .5)) + .3 * a[y][x] + .16 * g[y][x] for x in range(N)] for y in range(N)],
                "#c5be8b 23 #cdc68b 37 #d5da94 75 #dee6a4 49 #eef6b4 61 #f6fabd 11")


def end_brick():
    return courses(9, ((8, (15,)), (8, (7, 15))), ("#d3d394", "#dbe09f", "#e3ecab", "#e8f4b2", "#ecfbaf"), "#eef6c9", "#cbc890", "#aea779", 1.1)


def obsidian():
    t = rank(blend((.4, noise(39, 7, 9)), (.6, grain(40))), "#000001 70 #06030b 84 #100c1c 70")
    strokes(t, 41, ("#271e3d", 17, 2, 3), ("#3b2754", 11, 1, 2), dx=1, dy=-1)
    return strokes(t, 42, ("#271e3d", 28, 1, 3), ("#3b2754", 17, 1, 2))


def purpur():
    """四块方砖拼成，每块左上有亮边、右下有暗边，从上往下渐深。"""
    n, out = blend((.6, noise(12, 5, 9)), (.4, grain(8))), []
    body = ("#a473a3", "#ac7bab", "#b286b3", "#bb94ba")
    for y in range(N):
        row = []
        for x in range(N):
            i, j = x % 8, y % 8
            k = 2.6 - .36 * j + 1.5 * (n[y][x] - .5)
            c = body[max(0, min(3, round(k)))]
            if j == 7:
                c = "#90658f"
            elif i == 7:
                c = "#90658f" if n[y][x] < .62 else "#9e709d"
            elif j == 0:
                c = "#c6a8c7" if i else "#bb94ba"
            elif i == 0:
                c = "#c6a8c7" if j < 4 else "#b286b3"
            elif i == 6 and n[y][x] < .5 or j == 6 and n[y][x] < .45:
                c = "#9e709d"
            row.append(c)
        out.append(row)
    return out


def purpur_pillar():
    n = noise(18, 16, 3)
    pal = ("#8c618b", "#a372a2", "#af80ae", "#ba92b9", "#c8aac9")
    return [[pal[(0, 2, 3, 1, 2, 4, 3, 2, 1, 3, 4, 2, 1, 3, 2, 0)[x] if 0 < y < 15 else 0 if y == 15 else 4] if n[y][x] < .8 else pal[2] for x in range(N)] for y in range(N)]


def chorus():
    """紫颂茎：四团深紫的肉块，中间最深，交界处是发灰的浅紫细纹。"""
    r = rng(17)
    wx, wy = [7 + r.choice((-1, 0, 0, 1)) for _ in range(N)], [7 + r.choice((-1, 0, 0, 1)) for _ in range(N)]
    g = grain(6)
    d = lambda v, c: min(abs(v - c), abs(v - c - 16), abs(v - c + 8), abs(v - c - 8))
    return rank([[-min(d(x, wx[y]), d(y, wy[x]) * 1.15) + .9 * g[y][x] for x in range(N)] for y in range(N)],
                "#3a143a 14 #401a40 28 #472147 33 #562e56 49 #5b345b 66 #6b4969 14 #7c5b7c 27 #8f718f 25")


def chorus_flower():
    """紫颂花：深紫的壳，正面几瓣近白的花。"""
    t = [[tile("chorus")[y][x] for x in range(N)] for y in range(N)]
    pal = {"a": "#fdf5ff", "b": "#f3def5", "c": "#d9b8dd", "d": "#a97fae"}
    return stamp(t, 2, 1, ["    bbbb    ", "   baaaab   ", " bbaaaaaabb ", "baabaaaabaab", "baaacbbcaaab", "baabcddcbaab", " bbcdddDcbb ".replace("D", "d"), "baabcddcbaab", "baaacbbcaaab", "baabaaaabaab", " bbbaaaabbb ", "   baaaab   ", "    bbbb    "], pal)


# ---------- 岩石 ----------
def stone():
    a, b, c, d = STONE
    return strokes(flat(c), 50, (b, 72, 2, 6), (d, 50, 2, 5), (a, 17, 1, 4))


def dripstone():
    """滴水石：几道竖向的棱，每道左亮右暗，每一行又错开一点。"""
    r, g, n = rng(70), grain(71), noise(72, 5, 4)
    prof = (.9, .95, .8, .6, .35, .2, .45, .8, .85, .65, .5, .25, .1, .3, .55, .75)
    w = [r.choice((-2, -1, 0, 1, 2)) for _ in range(N)]
    return rank([[.8 * prof[(x + w[y]) % N] + .75 * n[y][x] + .3 * g[y][x // 2 * 2] for x in range(N)] for y in range(N)], "#634a47 24 #735450 46 #836356 66 #927965 78 #a08d71 42")


def ores():
    """各种矿石的形状。每种矿石的长相不同：煤是横向的黑块，铁和铜是扁扁的一窝，石英是斜插的晶片，金是小颗粒。"""
    return {
        "coal": ([" kkk ", "kKkok", " kok "], ["kKk", "okkk", " ko "], [" kk", "kKk"], ["kko", " kKk"]),
        "iron": ([" bi ", "biIib", " bib "], ["biIi", " bbib"], ["bib", "iIb"], [" iIIi", "biib "]),
        "copper": ([" tOo", "TtOot", " tt  "], ["oOt", "tTTt"], ["TtO", " tot"], ["tT ", " tTo", "  t "]),
        "quartz": (["  hl", " hls", "lms ", "s   "], ["  l", " hm", "ls "], [" hl", "ls "], ["  h", " lm", "ls "]),
        "gold": (["yYo", "Yoo"], [" Y", "YoO"], ["yo", "oO"], ["O"]),
    }


SPOTS = {"coal": ((1, 1, 0), (9, 0, 1), (5, 5, 0), (12, 6, 2), (0, 9, 3), (8, 10, 0), (13, 12, 3), (3, 13, 1)),
         "iron": ((1, 1, 0), (9, 1, 1), (12, 5, 2), (4, 6, 3), (0, 10, 2), (8, 10, 0), (3, 13, 1), (12, 14, 2)),
         "copper": ((1, 1, 0), (9, 0, 2), (12, 4, 0), (5, 5, 1), (0, 9, 3), (8, 9, 0), (3, 13, 2), (12, 13, 1)),
         "quartz": ((1, 0, 0), (8, 1, 1), (12, 4, 2), (4, 6, 0), (0, 10, 1), (9, 9, 3), (6, 13, 2), (13, 12, 1)),
         "gold": ((2, 1, 0), (10, 2, 1), (6, 5, 2), (13, 7, 1), (2, 10, 1), (9, 11, 0), (13, 13, 3), (7, 1, 3), (0, 5, 3), (11, 6, 3), (5, 11, 3))}
ORE = {"coal": {"k": "#252525", "K": "#3a3a37", "o": "#4a4b41"}, "iron": {"b": "#887455", "i": "#d0a88c", "I": "#e2c0aa"}, "copper": {"t": "#3a7061", "T": "#52c09e", "o": "#c1623f", "O": "#f58a6c"},
       "quartz": {"h": "#eae5de", "l": "#d4caba", "m": "#b6a48e", "s": "#8d5f55"}, "gold": {"y": "#ffffb5", "Y": "#fcee4b", "o": "#f8af2b", "O": "#c7641d"}}


# ---------- 远古城市 ----------
def tiles_deep(crack):
    """深板岩瓦：四皮，每皮四行，长短错开，色差很小。"""
    t = courses(18, ((4, (3, 13)), (4, (8, 15)), (4, (4, 12)), (4, (1, 9))), ("#2d2d2d", "#343434", "#3b3b3b", "#434343"), "#525254", "#2d2d2d", "#242424", 1.2)
    if crack:
        for x, y in ((5, 0), (5, 1), (6, 2), (6, 3), (7, 4), (7, 5), (12, 6), (11, 7), (11, 8), (10, 9), (2, 9), (2, 10), (3, 11), (3, 12), (13, 12), (14, 13), (14, 14), (8, 13), (7, 14)):
            t[y][x] = "#242424"
    return t


def reinforced():
    """强化深板岩：深板岩的芯，两侧上下各箍着一对骨白色的爪，爪下是幽匿色的影子。"""
    t = rank(blend((.7, noise(60, 6, 7)), (.3, grain(61))), "#2f2f35 24 #39393b 40 #434346 50 #535354 60 #666667 24 #7a7a7b 5")
    claw = ["Wh   ", "Wh   ", "wWWh ", "wwWWh", "hwWWg", "ghhgS", "hSSs ", "gs   "]
    pal = {"w": "#d1d6b6", "W": "#bbc39b", "h": "#a2af86", "g": "#819988", "s": "#40576c", "S": "#034150"}
    for y in (0, 8):
        stamp(t, 0, y, claw, pal)
        stamp(t, 11, y, [row[::-1] for row in claw], pal)
    return t


def sculk():
    """幽匿块：近乎全黑，散着几点暗青，偶尔一点亮。"""
    t = rank(blend((.45, noise(61, 7, 7)), (.55, grain(6))), "#0d1217 108 #111b21 96 #052a32 42 #034150 6")
    for x, y, c in ((3, 2, "#05625d"), (11, 4, "#05625d"), (6, 8, "#0a7d7c"), (13, 11, "#05625d"), (2, 13, "#0a7d7c"), (9, 14, "#194648"), (14, 1, "#194648")):
        t[y][x] = c
    return t


def catalyst():
    """幽匿催发体：上半截是幽匿，下半截长着一排骨质的齿。"""
    art = """
w..............w
Ww............wW
WWh..........hWW
wWWh...ww...hWWw
wWWWh.wWWw.hWWWw
WWWWhwWWWWwhWWWW
WWWhhwWWWWhhhWWW
hWhhgWWWWhhghhWh
hhhggWWhhhggghhh
gggsshhhhgssgggg
sgssSsgggsSssgss
sSsSSssSssSSsSsS""".split()
    return stamp(copy(tile("sculk")), 0, 4, art, {"w": "#d1d6b6", "W": "#bbc39b", "h": "#a2af86", "g": "#819988", "s": "#40576c", "S": "#034150"})


# ---------- 主世界 ----------
def dirt():
    t = rank(grain(12), "#593d29 34 #79553a 108 #966c4a 70 #b9855c 40")
    for x, y, c in ((3, 5, "#878787"), (11, 9, "#6c6c6c"), (7, 13, "#878787"), (14, 3, "#6c6c6c"), (1, 11, "#878787")):
        t[y][x] = c
    return t


def leaves(seed, pal, holes, needle):
    """树叶：一簇簇小叶，中间有镂空。needle 为真时画成云杉那样细密的针叶。"""
    g = grain(seed)
    v = [[(.34 if (x + y // 3) % 2 else 0) + .3 * g[y][x] + .62 * g[y // 2 * 2][(x + 5) % N] for x in range(N)] for y in range(N)] if needle else blend((.55, noise(seed + 1, 8, 8, -1)), (.45, g))
    return rank(v, f"- {holes} " + pal)


def door(top):
    """橡木门的上下两截。上半截四格小窗，下半截四块门板，左边露出合页，把手在右侧。"""
    a = (["ffffffffffffffff", "flllllllllllllld", "flmddddmmddddmld", "fldggggmdgggglld", "hldggggmdgggglld", "hldggggmdgggglld", "fllllllmmllllmld", "flmddddmmddddmld",
          "fldggggmdgggglld", "fldggggmdgggglld", "fldggggmdgggglld", "fllllllmmllllmld", "flmmmmmmmmmmmmld", "flmddddmmddddhhd", "fldmmmmldmmmmlhd", "fldmfffldmffflld"] if top else
         ["fldmfffldmffflld", "fldmfffldmffflld", "fllllllmmllllmld", "flmddddmmddddmld", "fldmmmmldmmmmlld", "hldmfffldmffflld", "hldmfffldmffflld", "fldmfffldmffflld",
          "fllllllmmllllmld", "flmddddmmddddmld", "fldmmmmldmmmmlld", "fldmfffldmffflld", "fllllllmmllllmld", "flmmmmmmmmmmmmld", "ffffffffffffffdd", "dddddddddddddddd"])
    pal = {"f": "#86683a", "l": "#b08c54", "m": "#9c7a46", "d": "#5f4a2a", "g": "#46565c", "h": "#8a8d90"}
    return [[pal[k] for k in row] for row in a]


def pane(night):
    """玻璃板：浅青的边框，斜着两道反光。night 为天黑后透出的灯光色，白天按玻璃的颜色画（见 terrain.png）。"""
    t = flat(night)
    for i in range(N):
        t[0][i] = t[i][0] = "#cfe8ec"
        t[15][i] = t[i][15] = "#8fbfca"
    for x, y in ((2, 5), (3, 4), (4, 3), (5, 2), (3, 6), (4, 5), (5, 4), (6, 3), (11, 13), (12, 12), (13, 11)):
        t[y][x] = "#fff4d0"
    return t


def stairs(name):
    """楼梯的正面：下半级凸出来，上半级缩进去发暗，级沿一道亮边。"""
    dim = lambda c, k: "#" + "".join(f"{min(255, round(int(c[i:i + 2], 16) * k)):02x}" for i in (1, 3, 5))
    return [[dim(c, .74 if y < 7 else .62 if y == 7 else 1.1 if y == 8 else 1) for c in row] for y, row in enumerate(tile(name))]


def bars():
    """下界砖栅栏：竖着的砖条，中间一道横档，其余镂空。"""
    t, brick = [[""] * N for _ in range(N)], tile("nether_brick")
    for y in range(N):
        for x in range(N):
            if x in (1, 2, 3, 4, 11, 12, 13, 14) or y in (3, 4, 5, 10, 11, 12):
                t[y][x] = brick[y][x]
    return t


def polished():
    """磨制深板岩：横向的磨痕，四边一圈暗框，左上沿受光。"""
    t = rank(blend((.7, noise(101, 3, 11)), (.3, grain(102))), "#383737 26 #414141 60 #4b4c4f 70 #585858 60 #646464 14")
    for i in range(N):
        t[0][i], t[i][0] = "#6e6e6e" if i % 5 else "#585858", "#646464" if i % 4 else "#4b4c4f"
        t[15][i] = t[i][15] = "#2a2a2a"
        if i % 3:
            t[14][min(i, 14)] = t[min(i, 14)][14] = "#383737"
    return t


def soul_sand():
    """灵魂沙：褐色的沙，隐约几张脸。"""
    t = rank(blend((.6, noise(95, 5, 5)), (.4, grain(97))), "#352720 40 #453329 62 #513e32 74 #5e483a 54 #6b5344 26")
    for x, y in ((2, 3), (9, 1), (6, 9), (12, 8), (0, 12)):
        stamp(t, x, y, ["k k", "   ", "kkk"], {"k": "#33261f"})
    return t


def farmland():
    """耕地的侧面：上沿低一格，颜色湿而深。"""
    t = copy(tile("dirt"))
    for x in range(N):
        t[0][x], t[1][x], t[2][x] = "", "#4a2f1b" if x % 4 else "#3a2415", "#5b3b22" if (x + 1) % 4 else "#4a2f1b"
    return t


def snow_top():
    """雪落在石头上：上面八分之二格是雪层。"""
    t = copy(tile("stone"))
    for y in range(4):
        t[y] = tile("snow")[y][:]
    return t


TILES = {
    "netherrack": lambda: rank(lumps(3, 17, .9, .42, .5), NETHER),
    "nether_brick": lambda: courses(5, ((4, (11,)), (4, (3, 7)), (4, (2, 13)), (4, (7,))), ("#291519", "#30181c", "#38181e", "#3e1e24"), "#44242a", "#211114", "#190d10", 1.0),
    "nylium_top": lambda: rank(blend((.3, noise(6, 8, 8)), (.7, grain(5))), "#661f1f 24 #7b0202 64 #733232 50 #941818 58 #864342 29 #ac2020 22 #bd3031 9"),
    "nylium": nylium, "wart": wart, "stem": stem, "glowstone": glowstone, "shroomlight": shroomlight, "magma": magma,
    "basalt": lambda: rank([[.62 * a + .38 * b - .3 * (x in (0, 1, 14, 15)) + .1 * (5 < x < 11) for x, (a, b) in enumerate(zip(p, q))] for p, q in zip(noise(20, 8, 4), grain(4))], "#1b2632 12 #32333d 35 #3a3b48 39 #4f4b4f 95 #5c5c5c 75"),
    "blackstone": lambda: rank(lumps(21, 11, 1.0, .5, .4), "#160f10 30 #20131c 59 #27221c 64 #312c36 56 #3c3947 36 #4e4b54 11"),
    "quartz_ore": lambda: ore("netherrack", 3, ores()["quartz"], ORE["quartz"], SPOTS["quartz"]),
    "gold_ore": lambda: ore("netherrack", 5, ores()["gold"], ORE["gold"], SPOTS["gold"]),
    "end_stone": end_stone, "end_brick": end_brick, "obsidian": obsidian, "purpur": purpur, "purpur_pillar": purpur_pillar, "chorus": chorus, "chorus_flower": chorus_flower,
    "bedrock": lambda: strokes(flat("#555555"), 90, ("#333333", 78, 1, 4), ("#222222", 34, 1, 3), ("#979797", 48, 1, 3)),
    "stone": stone, "dripstone": dripstone,
    "deepslate": lambda: rank(blend((.62, noise(53, 6, 11)), (.38, grain(54))), DEEP),
    "cobble": lambda: rank(lumps(29, 19, 1.0, .5, .35, 1.25), "#525252 11 #616161 61 #6e6d6d 49 #888788 75 #a6a6a6 37 #b5b5b5 23"),
    "cobbled_deepslate": lambda: rank(lumps(33, 14, .9, .45, .4, 1.3), "#353539 49 #3f3f45 58 #4a4a4f 62 #5a5a5a 40 #696969 23 #7a7a7a 24"),
    "tuff": lambda: rank(blend((.45, noise(73, 9, 4, 1)), (.35, noise(76, 7, 7, 1)), (.22, grain(75))), "#4d5046 31 #5d5d52 71 #6a6e6f 76 #85837b 69 #a0a297 9"),
    "deepslate_brick": lambda: courses(16, ((8, (15,)), (8, (7,))), ("#383737", "#414141", "#4b4c4f", "#555556", "#585858"), "#6e6e6e", "#333333", "#262626", 1.2),
    "deepslate_tile": lambda: tiles_deep(False), "cracked_tile": lambda: tiles_deep(True),
    "reinforced": reinforced, "sculk": sculk, "catalyst": catalyst,
    "dirt": dirt,
    "grass_top": lambda: rank(grain(14), GREENS),
    "grass": lambda: capped(tile("grass_top"), tile("dirt"), 7, 3),
    "oak_leaves": lambda: leaves(86, "#33501a 34 #3e601f 36 #4f7a28 57 #659633 45", 85, False),
    "spruce_leaves": lambda: leaves(96, "#1c3021 30 #24402b 20 #3a6244 60 #45734f 45", 97, True),
    "oak_log": lambda: bark(88, "#382b18 19 #4c3d26 37 #5f4a2b 38 #745a36 108 #917142 42 #987849 12"),
    "spruce_log": lambda: bark(89, "#2f1608 19 #2e1c09 38 #321e0c 37 #3b2813 108 #4d3418 42 #553a1f 12"),
    "planks": lambda: boards(90, "#67502c 1 #7e6237 1 #967441 1 #9f844d 1 #af8f55 1 #b8945f 1 #c29d62 1"),
    "spruce_planks": lambda: boards(91, "#4a3520 1 #553d22 1 #69502e 1 #725634 1 #7a5a34 1 #82613a 1 #886539 1"),
    "log_end": lambda: [[("#5a4527" if max(abs(x - 7.5), abs(y - 7.5)) > 7 else "#c29d62" if int(max(abs(x - 7.5), abs(y - 7.5))) % 3 == 1 else "#a98a53" if (x * 7 + y * 5) % 4 else "#967441") for x in range(N)] for y in range(N)],
    "snow": lambda: rank(blend((.7, noise(92, 6, 6, 1)), (.3, grain(23))), "#f0fdfd 61 #f7fefe 77 #ffffff 118"),
    "snow_top": snow_top,
    "coal_ore": lambda: ore("stone", 7, ores()["coal"], ORE["coal"], SPOTS["coal"]),
    "iron_ore": lambda: ore("stone", 7, ores()["iron"], ORE["iron"], SPOTS["iron"]),
    "copper_ore": lambda: ore("stone", 7, ores()["copper"], ORE["copper"], SPOTS["copper"]),
    "oak_stairs": lambda: stairs("planks"), "spruce_stairs": lambda: stairs("spruce_planks"), "brick_fence": bars, "soul_sand": soul_sand, "farmland": farmland,
    "spruce_end": lambda: [[("#3b2813" if max(abs(x - 7.5), abs(y - 7.5)) > 7 else "#8a6a40" if int(max(abs(x - 7.5), abs(y - 7.5))) % 3 == 1 else "#785a35" if (x * 7 + y * 5) % 4 else "#69502e") for x in range(N)] for y in range(N)],
    "door_top": lambda: door(True), "door_bottom": lambda: door(False),
    "window": lambda: pane("#ffd98a"), "polished_deepslate": polished,
    "magenta_glass": lambda: [["#8d3aa6" if x in (0, 15) or y in (0, 15) else "#f7c8ff" if (x + y) % 11 in (0, 1) else "#d88cf0" for x in range(N)] for y in range(N)],
}
NAMES = tuple(TILES)
