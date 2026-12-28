#!/usr/bin/env python3
"""离线生成地形贴图：python3 tools/terrain/bake.py [场景…]，写入 sidecars/sky/terrain.json。

结构照游戏里的来：村里的小屋、树冠的层数、下界要塞的长桥、末地城的塔、废弃矿井的栈道、滴水石锥的分节、远古城市的城墙和传送门框架。
"""
import json
import math
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(Path(__file__).parent), str(ROOT / "sidecars/sky")]
from blocks import noise, tile  # noqa: E402
from plane import Canvas  # noqa: E402
from scenes import CATALYSTS, CITY_FLOOR, CITY_ROOF, DRIP_FLOOR, DRIP_ROOF, FIRES, FRONT, LAMPS, MINE_ROW, MINES, PILLARS, STALACTITES, STALAGMITES  # noqa: E402
from sky import BELL, FIELD, HILL, HOUSES, MEADOW  # noqa: E402

OUT = ROOT / "sidecars/sky/terrain.json"


def wave(seed, n, amp, *freq):
    """首尾相接的起伏，长度 n。"""
    r = random.Random(seed)
    ph = [r.uniform(0, 6.28) for _ in freq]
    return [sum(amp / (i + 1) * math.sin(2 * math.pi * f * x / n + p) for i, (f, p) in enumerate(zip(freq, ph))) for x in range(n)]


def patch(seed, n, scale=4):
    """成片的随机数，用来决定哪些方块是矿石、玄武岩等。"""
    lat = lambda i, j: random.Random(f"{seed},{i % max(1, n // scale)},{j}").random()

    def at(x, y):
        u, v = x / scale, y / scale
        i, j, a, b = math.floor(u), math.floor(v), u % 1, v % 1
        return (lat(i, j) * (1 - a) + lat(i + 1, j) * a) * (1 - b) + (lat(i, j + 1) * (1 - a) + lat(i + 1, j + 1) * a) * b
    return at


# ---------- 小物件，都画在 16 格一块的尺度上 ----------
METAL = ("#495065", "#3e4453", "#252c3d")                                       # 铁链和灯笼的蓝灰色


def chain(c, x, y0, n, lum=1.0):
    """铁链：正面的扁环和侧面的细环交替，3 格宽。"""
    for i in range(n):
        k = i % 8
        for dx, m in {0: ((1, 0),), 1: ((0, 0), (2, 1)), 2: ((0, 1), (2, 2)), 3: ((0, 1), (2, 2)), 4: ((0, 0), (2, 1)), 5: ((1, 1),), 6: ((1, 2),), 7: ((1, 2),)}[k]:
            c.put(x + dx, y0 + i, METAL[m], lum)


LANTERN = ["..mmmm..", ".mlmmdm.", "mllmmmdm", "dbaaaabd", "dabcccad", "dacwwcad", "dacwwcad", "dabcccad", "dbaaaabd", "mllmmmdm", ".dddddd."]


def lantern(c, x, y, soul=False, lum=1.0, r=74):
    """灯笼：蓝灰的铁框，玻璃里是火（soul 为灵魂火）。(x, y) 为顶部中点。"""
    fire = ("#2ac9cf", "#23c0c6", "#74f1f5", "#f4faff") if soul else ("#ec8144", "#c36322", "#f9c966", "#fdfd8b")
    c.art(x - 4, y + len(LANTERN), LANTERN, dict(zip("lmdabcw", ("#59617a", *METAL[:1], METAL[2], *fire))), lum, "abcw")
    c.light(x, y + 6, r, .95)


def weeping(c, seed, xs, lum=1.0):
    """垂泪藤：弯弯扭扭的暗红藤条，两侧错落长着叶片，叶尖发橙。xs 为 (列, 起点, 长度)。"""
    r = random.Random(seed)
    for x, y0, n in xs:
        ph, side = r.uniform(0, 6), r.choice((-1, 1))
        for i in range(n):
            dx = round(.9 * math.sin(ph + i * .42))
            last = i > n - 4
            c.put(x + dx, y0 + i, ("#7b0202", "#6a0503", "#5b0202")[(i + seed) % 3], lum)
            if not last:
                c.put(x + dx + 1, y0 + i, ("#5b0202", "#6a0503")[i % 2], lum)
            if i % 5 == 2 and i < n - 3:
                side = -side
                s, o = side, dx + (1 if side > 0 else 0)
                for d, k in ((1, "#a42429"), (2, "#c53439"), (3, "#c53439")):
                    c.put(x + o + s * d, y0 + i, k, lum)
                c.put(x + o + s * 2, y0 + i - 1, "#c53439", lum)
                c.put(x + o + s * 3, y0 + i + 1, "#ff6500", lum * 1.15)


def blades(c, seed, xs, y, pal, lum=1.0, tall=9):
    """一丛丛细长的草叶或菌索，高低错落、往两边散开。y 为函数，返回该列的地面高度；pal 从根到尖。"""
    r = random.Random(seed)
    for x in xs:
        for k in range(r.randrange(4, 8)):
            n, dx, lean = r.randrange(3, tall), r.randrange(-4, 5), r.uniform(-.28, .28)
            for i in range(n):
                q = round(x + dx + lean * i * (1 + i / 9))
                c.put(q, y(x) - 1 - i, pal[min(len(pal) - 1, i * len(pal) // n)], lum * (.8 + .35 * i / n))


FLOWERS = (
    ([" rRr ", "rRkRr", " rrR ", "  g  ", "  g  ", " Gg  ", "  gG "], {"r": "#ec302b", "R": "#bf2629", "k": "#752303"}),                    # 虞美人
    (["     ", " yYy ", "yYoYy", " yYy ", "  g  ", " Gg  ", "  gG "], {"y": "#ffec4f", "Y": "#fed639", "o": "#f19d25"}),                    # 蒲公英
    ([" b b ", "bBbBb", " bBb ", "  v  ", "  g  ", " Gg  ", "  g  "], {"b": "#728ff1", "B": "#466aeb", "v": "#432e99"}),                    # 矢车菊
    ([" www ", "wwyww", "wyYyw", " www ", "  g  ", " Gg  ", "  gG "], {"w": "#f7f7f7", "y": "#ffd639", "Y": "#f4ba27"}),                    # 滨菊
)
FUNGUS = ([" rRr  ", "rorRo ", "rRrrrr", "dDrdDd", "  sS  ", "  sS  "], {"r": "#c53439", "R": "#a42429", "o": "#ff6500", "d": "#730408", "D": "#480000", "s": "#796152", "S": "#5b4538"})
TORCH = (["wy", "yo", "sS", "sS", "sS", "sS", "sS", "sS"], {"w": "#fff3c0", "y": "#ffd54a", "o": "#ff8f00", "s": "#957546", "S": "#6d5736"})
SPIKE = ("#a08d71", "#927965", "#836356", "#735450", "#634a47")


def pointed(out, x, y, n, up=False, seed=0):
    """滴水石锥：n 节，每节 16 格高，从根部、中段、收窄到尖。左亮右暗，每一行的明暗交界都错开一点。(x, y) 为根部中点，返回尖端。"""
    r, total = random.Random(seed or x * 31 + n), 16 * n - 5
    jag, half, wob = 0, 7.5, 0
    for i in range(total):
        d = total - i                                                           # 离尖端还有几格
        want = .7 + d * .22 if d <= 11 else 3.7 + (d - 11) / 16 if d <= 27 else 5 + (d - 27) / 16 * .8 if d <= total - 16 else 6.2 + (d - total + 16) / 16
        if i % r.choice((3, 4, 5)) == 0:
            jag, half = r.choice((-1, 0, 0, 1)) if d > 6 else 0, min(7.5, want + r.choice((0, 0, .7)))
        if i == total // 2 and n > 1:
            wob = r.choice((-1, 0, 1))
        shift = r.uniform(-.14, .14)
        for dx in range(-8, 9):
            if -half - (jag < 0) <= dx < half + (jag > 0):
                t = (dx + half) / (2 * half + .01) + shift
                out[x + dx + wob, y - i if up else y + i] = SPIKE[max(0, min(4, int(t * 5)))]
    return x + wob, y - total if up else y + total


def stalactites(cells, spikes, items, roof, rock, up=False):
    """成簇的滴水石：先垂下几格滴水石块，末端接一串石锥。items 为 (列, 方块数, 节数)，返回各个尖端。"""
    tips = []
    for col, k, n in items:
        y = roof[col]
        for i in range(k):
            cells[col, y - 1 - i if up else y + i] = rock
        y = (y - k) * 16 if up else (y + k) * 16
        tips.append(pointed(spikes, col * 16 + 8, y - 1 if up else y, n, up))
    return tips


def lichen(c, seed, cells, xs, lum=1.0):
    """发光地衣：贴在岩面上的一层细网，灰绿色，微微发亮。"""
    r = random.Random(seed)
    for cx, cy in xs:
        for _ in range(6):
            x, y, a = cx * 16 + r.randrange(16), cy * 16 + r.randrange(16), r.uniform(0, 6)
            for i in range(r.randrange(5, 11)):
                a += r.uniform(-.9, .9)
                x, y = x + math.cos(a), y + math.sin(a)
                if (int(x) // 16, int(y) // 16) in cells and 0 <= y < c.h:
                    c.put(int(x), int(y), r.choice(("#6e7e78", "#739285", "#739285", "#8fb5a0", "#aeaf8c")), 1, 1 if r.random() < .3 else 0)
        c.light(cx * 16 + 8, cy * 16 + 8, 26, .3)


# ---------- 下界 ----------
def nether_far():
    """远崖：洞顶垂岩和海上孤崖，几乎只剩轮廓。"""
    c, n, p, v = Canvas(1440, 250), 90, patch(3, 90), {}
    rock = lambda x, y: "basalt" if p(x, y) > .78 else "blackstone" if p(x, y) > .68 else "netherrack"
    a, b = wave(4, n, 2.3, 3, 7, 13), wave(12, n, 3.6, 2, 5, 9)
    for x in range(n):
        for y in range(max(1, round(3.4 + a[x]))):
            v[x, y] = rock(x, y)
        for y in range(max(0, round(3.0 + b[x]))):
            v[x, 14 - y] = rock(x, y + 9)
    return c.tiles(v, base=.42, rim=.3, depth=9, sky=.12, under=.5, chip=1, seed=2).pack(110)


def nether_fort():
    """要塞：下界砖长桥横跨熔岩海，桥墩顶上一级级挑出来；桥上立着几座带栅栏窗的堡楼。"""
    c, n, v = Canvas(1440, 250), 90, {}
    deck = 7
    for x in range(n):
        v[x, deck - 1] = v[x, deck] = "nether_brick"                            # 护墙和桥面
        k = x % 15
        low = 16 if k < 3 else deck + {3: 4, 14: 4, 4: 3, 13: 3, 5: 2, 12: 2}.get(k, 1)
        for y in range(deck + 1, low):
            v[x, y] = "nether_brick"
    for x0, w, top in ((25, 5, 3), (56, 5, 4), (6, 5, 2), (79, 5, 3)):
        for x in range(x0, x0 + w):
            for y in range(top, 16):
                v[x, y] = "nether_brick"
            v[x, top - 1] = "brick_fence"
        for x in (x0 - 1, x0 + w):
            v[x, top] = "nether_brick"
            v[x, top - 1] = "brick_fence"
        for x in (x0 + 1, x0 + w - 2):
            for y in (top + 1, top + 2, 10, 11, 12):
                v[x, y] = "brick_fence"
    return c.tiles(v, base=.42, rim=.4, depth=9, sky=.25, under=.55, chip=0, seed=3, line=.12).pack(150)


def fungus(c, v, x, y, h, r, lights):
    """巨型绯红菌：菌柄一格粗，菌盖两层，边缘往下垂，里面嵌着菌光体，盖下挂着垂泪藤。"""
    for k in range(1, h + 1):
        v[x, y - k] = "stem"
    for dx in range(-r, r + 1):
        v[x + dx, y - h - 1] = "wart"
        if abs(dx) < r:
            v[x + dx, y - h - 2] = "wart"
    v[x - r, y - h] = v[x + r, y - h] = "wart"
    if h > 2:
        v[x + r, y - h + 1] = "wart"
    for dx, dy in lights:
        v[x + dx, y - h + dy] = "shroomlight"
        c.light((x + dx) * 16 + 8, (y - h + dy) * 16 + 8, 44, .9)
    return [((x - r) * 16 + 4, (y - h + 1) * 16), ((x - r) * 16 + 11, (y - h + 1) * 16), ((x + 1) * 16 + 5, (y - h) * 16), ((x + r) * 16 + 6, (y - h + (2 if h > 2 else 1)) * 16)]


def nether_main():
    """主层：两岸和头顶的岩体。边缘露出纹理，里面沉进黑暗。"""
    c, n, p = Canvas(720, 230), 45, patch(5, 45)
    r, top, low = random.Random(21), {}, {}
    rock = lambda x, y: "gold_ore" if r.random() < .06 else "quartz_ore" if r.random() < .08 else "magma" if r.random() < .02 else "blackstone" if p(x, y) > .72 else "netherrack"
    roof = (3, 3, 2, 2, 2, 1, 1, 1, 2, 2, 2, 2, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 2, 2, 1, 1, 1, 1, 2, 2, 2, 1, 1, 1, 2, 2, 3, 3)
    for x, h in enumerate(roof):
        for y in range(h):
            top[x, y] = rock(x, y)
    lamps = []
    for g in (((13, 1), (14, 1), (15, 1), (14, 2)), ((25, 1), (26, 1), (26, 2), (27, 1)), ((3, 2), (4, 2)), ((38, 1), (39, 1), (40, 1), (39, 2))):    # 荧石一窝窝挂在洞顶
        for x, y in g:
            top[x, y] = "glowstone"
        x, y = sum(q[0] for q in g) / len(g) * 16 + 8, sum(q[1] for q in g) / len(g) * 16 + 8
        c.light(x, y, 66, .85)
        lamps.append((round(x), round(y), 48))
    c.tiles(top, base=.26, rim=.5, depth=13, sky=0, under=.75, chip=1, seed=4)
    # 地面：行号从上往下，9 行大约在画面 288 像素处
    floor = (7, 7, 7, 8, 8, 8, 8, 8, 8, 8, 8, 9, 9, 9, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 9, 9, 8, 8, 8, 8, 8, 8, 9, 9, 8, 7, 7, 7, 7)
    for x, h in enumerate(floor):
        for y in range(h, 15):
            low[x, y] = "nylium" if y == h else rock(x, y)
    drip = fungus(c, low, 9, 8, 3, 2, ((-1, 0), (2, -1))) + fungus(c, low, 35, 8, 3, 2, ((1, 0), (-2, -1))) + fungus(c, low, 5, 8, 2, 1, ((0, -1),))
    lamps += [(x * 16 + 8, y * 16 + 8, 32) for x, y in ((8, 5), (11, 4), (36, 5), (33, 4), (5, 5))]
    c.tiles(low, base=.26, rim=.5, depth=15, sky=.42, under=.3, chip=1, seed=5)
    ys = lambda x: floor[(x // 16) % n] * 16
    red = ("#50062a", "#660627", "#920636", "#ad101c", "#c9242c")
    blades(c, 6, [x for x in range(6, 720, 13) if r.random() < .55 and floor[x // 16] < 10 and x // 16 not in (9, 35)], ys, red, 1, 11)
    for x in (52, 116, 172, 498, 604, 640, 690):
        c.art(x, ys(x), *FUNGUS, 1.05)
    weeping(c, 7, [(x, roof[x // 16 % n] * 16, r.randrange(14, 32)) for x in (92, 141, 152, 196, 402, 456, 470, 540, 602, 640)] + [(x, y, 9 + 5 * (i % 3)) for i, (x, y) in enumerate(drip)])
    return c.pack() | {"lamps": lamps}


def frame(mat, shape, w=70, h=80, post=None, extra=None, **k):
    """画框：贴着窗口上角的近景，几乎全黑，只剩一道边光。"""
    c = Canvas(w, h, wrap=False)
    k = dict(base=.05, rim=.36, depth=5, sky=0, under=.75, line=.2, chip=1, seed=8) | k
    c.tiles({(x, y): mat if isinstance(mat, str) else mat(x, y) for x, col in enumerate(shape) for y in range(col)}, extra=extra, **k)
    if post:
        post(c)
    return c.pack(120)


def nether_nl():
    return frame(lambda x, y: "basalt" if x == 0 else "blackstone", (3, 2, 1, 1), post=lambda c: weeping(c, 3, ((20, 32, 18), (28, 32, 10), (39, 16, 24), (49, 16, 12), (59, 16, 18)), .5))


def nether_nr():
    return frame(lambda x, y: "basalt" if x == 3 else "blackstone", (1, 1, 2, 3), post=lambda c: weeping(c, 5, ((6, 16, 9), (15, 16, 13), (27, 16, 7), (38, 32, 15), (46, 32, 8)), .5))


# ---------- 末地 ----------
CHORUS = (["f  f", "s fs", "ssss", " s  ", " s  ", " s  "], [" f  ", " s f", " s s", " sss", " s  ", " s  "], ["  f ", "f s ", "s s ", "sss ", " s  ", " s  ", " s  "])     # 枝条都从主茎往外、往上长


def isle(v, cx, cy, rx, depth, mat, seed, bump=0):
    """浮空岛的侧面：上面平，下面一级一级收尖。"""
    r = random.Random(seed)
    for x in range(-rx, rx + 1):
        for y in range(max(1, round(depth * (1 - (x / (rx + .6)) ** 2) + r.uniform(-.6, .6)))):
            v[cx + x, cy + y] = mat
        if bump and abs(x) < rx * .5 and r.random() < .6:
            v[cx + x, cy - 1] = mat


def end_far():
    """远处的浮岛和末地城：末地石砖的墙，紫珀柱的角，每层一道紫珀块楼板，顶层挑出一圈，四角竖着末地烛。"""
    c, v = Canvas(1440, 250), {}
    for i, (x, y, rx, d) in enumerate(((7, 7, 4, 3), (19, 4, 2, 2), (30, 8, 5, 4), (42, 4, 2, 2), (54, 6, 3, 3), (67, 8, 7, 5), (83, 5, 4, 3), (75, 2, 2, 1))):
        isle(v, x, y, rx, d, "end_stone", i, rx > 4)
    rods = []
    for x0, w, base, h in ((62, 4, 7, 6), (68, 3, 7, 3), (28, 4, 7, 6), (6, 3, 6, 4)):
        for x in range(x0, x0 + w):
            for y in range(h):
                v[x, base - y] = "purpur" if y % 3 == 0 else "purpur_pillar" if x in (x0, x0 + w - 1) else "end_brick"
        for x in range(x0 + 1, x0 + w - 1):
            for y in range(2, h, 3):
                v[x, base - y] = "magenta_glass"
                c.light(x * 16 + 8, (base - y) * 16 + 8, 26, .5)
        for x in range(x0 - 1, x0 + w + 1):
            v[x, base - h] = "purpur"
        for x in (x0 - 1, x0 + w):
            v[x, base - h - 1] = ("purpur", 1, "t")
            rods.append((x * 16 + 7, (base - h - 1) * 16 + 8))
    c.tiles(v, base=.42, rim=.32, depth=9, sky=.25, chip=1, seed=9)
    for x, y in rods:
        c.art(x, y, ["ww", "ww", "ww", "ww", "ww", "ww", "ww", "ww", "gg"], {"w": "#fdf5ff", "g": "#c9b0a8"}, 1, "w")
        c.light(x + 1, y - 5, 16, .6)
    return c.pack(130)


def pillars(items, ground, seed, h1, **k):
    """黑曜石柱：笔直的方柱，顶上正中一块基岩，水晶就架在上面。"""
    c, v = Canvas(1440, h1), {}
    for x0, h, w in items:
        for x in range(x0, x0 + w):
            for y in range(ground - h, ground + 3):
                v[x % 90, y] = "obsidian"
        v[(x0 + w // 2) % 90, ground - h - 1] = "bedrock"
        c.light((x0 + w / 2) * 16, (ground - h - 1) * 16 - 16, 92, .6)
    return c.tiles(v, seed=seed, chip=0, line=.16, **k)


def end_back():
    return pillars(PILLARS, 15, 10, 300, base=.62, rim=.6, depth=8, sky=.3).pack(110)


def end_main():
    """主层：黑曜石柱和末地石地面。地面上沿受光，往下沉进紫黑。"""
    c = pillars(FRONT, 16, 11, 384, base=.42, rim=.95, depth=9, sky=.5)
    a, v = wave(3, 90, 1.0, 3, 8, 17), {}
    for x in range(90):
        for y in range(max(14, round(15.5 - .8 * a[x // 2 * 2] - 1.2 * abs(math.sin(x * math.pi / 90 - math.pi / 2)) ** 3)), 24):
            v[x, y] = "end_stone"
    return c.tiles(v, base=.2, rim=.55, depth=18, sky=.5, chip=1, seed=12, line=.14).pack(220)


def chorus(c, x, y, rows, u, lum=1.0):
    """紫颂植物：一节一节的茎，拐弯处鼓起一个结，末端开着浅紫白的花。u 为一节的边长。"""
    f = tile("chorus_flower")
    at = lambda i, j: rows[j][i] if 0 <= j < len(rows) and 0 <= i < len(rows[j]) else " "
    m, w = round(u * .22), u - 2 * round(u * .22)
    skin = ("#8f718f", "#6b4969", "#562e56", "#472147", "#3a143a")
    for j, row in enumerate(rows):
        for i, q in enumerate(row):
            if q == " ":
                continue
            X, Y, near = x + i * u, y + (j - len(rows)) * u, {(dx, dy) for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)) if at(i + dx, j + dy) != " " or (dy == 1 and j == len(rows) - 1)}
            knot = q == "s" and (len(near) != 2 or {(0, -1), (0, 1)} != near)   # 分叉和拐弯的地方长成一个结
            for ty in range(u):
                for tx in range(u):
                    a, b = tx - m, ty - m
                    core, up, side = 0 <= a < w and 0 <= b < w, 0 <= a < w and (b < 0 and (0, -1) in near or b >= w and (0, 1) in near), 0 <= b < w and (a < 0 and (-1, 0) in near or a >= w and (1, 0) in near)
                    if q == "s" and (core or up or side or knot and -1 <= a <= w and -1 <= b <= w and not (a in (-1, w) and b in (-1, w))):
                        k = a if core or up else b
                        ring = (up or core) and not knot and (Y + ty) % u in (0, u // 2) or side and tx in (0, u - 1)       # 节与节之间一道浅色的环
                        tone = 0 if ring and k < w - 1 else max(0, min(4, k)) if not knot else 0 if a < 0 or b < 0 else 4 if a >= w or b >= w else 2 + (a + b) % 3 // 2
                        c.put(X + tx, Y + ty, skin[tone], lum * .86)
                    elif q == "f" and (0 < tx < u - 1 or 0 < ty < u - 1):
                        k = f[min(15, ty * 16 // u)][min(15, tx * 16 // u)]
                        c.put(X + tx, Y + ty, k, lum * 1.1, 1 if k[1] in "fde" else 0)


def end_near():
    """近处的坡和紫颂植物，方块比主岛大一倍，更暗。"""
    c, v = Canvas(720, 190), {}
    hs = (6, 6, 6, 7, 7, 7, 8, 8, 8, 9) + (10,) * 25 + (9, 8, 8, 8, 7, 7, 7, 6, 6, 6)
    for x, h in enumerate(hs):
        for y in range(h, 12):
            v[x, y] = "end_stone"
    c.tiles(v, base=.2, rim=.46, depth=14, sky=.42, chip=1, seed=13)
    for x, k in ((7, 0), (3, 2), (36, 1), (40, 2), (10, 1), (43, 0), (0, 1)):
        chorus(c, x * 16 - 12, hs[x] * 16, CHORUS[k], 9)
    return c.pack()


def end_nl():
    """头顶的近岛，只露出下半截。"""
    return frame("end_stone", (3, 3, 2, 2, 1), 96, 64, base=.04, rim=.3, under=.5, seed=4)


def end_nr():
    return frame("end_stone", (0, 1, 1, 2, 3, 2), 96, 64, base=.04, rim=.3, under=.5, seed=6)


# ---------- 溶洞 ----------
def drip_far():
    """远处的洞壁：垂下来的石锥、立起来的石笋，还有几根上下相连的大石柱。"""
    c, n, v, e, r = Canvas(1440, 270), 90, {}, {}, random.Random(41)
    p, a, b = patch(17, n), wave(31, n, 1.5, 3, 7, 13), wave(37, n, 1.6, 4, 9)
    rock = lambda x, y: "tuff" if p(x, y) > .72 else "dripstone"
    roof = [max(1, round(2.6 + a[x])) for x in range(n)]
    low = [min(16, round(14.4 - b[x])) for x in range(n)]
    for x in range(n):
        for y in range(roof[x]):
            v[x, y] = rock(x, y)
        for y in range(low[x], 17):
            v[x, y] = rock(x, y)
    for cx in (20, 57, 80):                                                     # 石柱：上下宽、中间细
        for y in range(1, 17):
            for dx in range(-3, 4):
                if abs(dx) <= (3, 2, 2, 1, 1, 0, 0, 0, 0, 1, 1, 1, 2, 2, 3, 3)[y - 1] + (cx == 57 and 4 < y < 11 and dx == 1):
                    v[cx + dx, y] = "dripstone"
    x = 1
    while x < 89:
        if (x, roof[x]) not in v:
            stalactites(v, e, [(x, r.choice((0, 0, 1, 1, 2)), r.choice((1, 2, 2, 3, 4)))], roof, "dripstone")
        if r.random() < .45 and (x, low[x] - 1) not in v:
            stalactites(v, e, [(x, r.choice((0, 0, 1)), r.choice((1, 2, 2, 3)))], low, "dripstone", True)
        x += r.choice((1, 2, 2, 3, 4))
    return c.tiles(v, base=.42, rim=.34, depth=9, sky=.15, under=.25, chip=1, seed=2, extra=e).pack(120)


def drip_mine():
    """废弃矿井：橡木板栈道、粗原木的立柱，铁链把栈道吊在洞顶上，桥下挂着灯笼。"""
    c, v = Canvas(1440, 280), {}
    for x0, x1 in MINES:
        for x in range(x0, x1):
            v[x, MINE_ROW] = "planks"
        for x in range(x0 + 1, x1, 6):
            for y in range(MINE_ROW + 1, 18):
                v[x, y] = ("oak_log", .92)
    for x0, x1 in MINES:                                                        # 铁链一直吊到洞顶
        for x in {x0 + 5, x1 - 3}:
            if x0 < x < x1:
                chain(c, x * 16 + 6, 0, MINE_ROW * 16 - 14, .8)
                c.art(x * 16 + 5, MINE_ROW * 16, ["plpd", "plmd", "plpd", "mlpd", "plpd", "plmd", "plpd", "mlpd", "plpd", "plpd", "plmd", "plpd", "plpd", "plpd"], {"p": "#af8f55", "l": "#c29d62", "m": "#967441", "d": "#7e6237"}, .85)
    c.tiles(v, base=.55, rim=.42, depth=8, sky=.25, chip=0, seed=5, line=.12)
    for x0, x1 in MINES:
        y = MINE_ROW * 16
        for x in range(x0 * 16, x1 * 16):                                       # 铁轨和枕木
            c.put(x, y - 3, "#abacab" if x % 7 else "#9c9c9c", .95)
            c.put(x, y - 2, "#686868", .85)
            if x % 4 < 2:
                c.put(x, y - 1, "#7e6237", .85)
        for x in range(x0 + 4, x1, 6):                                          # 灯笼
            chain(c, x * 16 + 7, y + 16, 8, .8)
            lantern(c, x * 16 + 8, y + 24)
    return c.pack(190)


def drip_main():
    """主层：头顶一簇簇的滴水石锥和两岸的石笋。"""
    c, n, p, r = Canvas(720, 230), 45, patch(19, 45), random.Random(23)
    rock = lambda x, y: "copper_ore" if r.random() < .08 else "tuff" if p(x, y) > .74 else "stone" if p(x + 20, y) > .78 else "dripstone"
    top, low, e, g = {}, {}, {}, {}
    for x, h in enumerate(DRIP_ROOF):
        for y in range(h):
            top[x, y] = rock(x, y)
    tips = stalactites(top, e, STALACTITES, DRIP_ROOF, "dripstone")
    c.tiles(top, base=.26, rim=.5, depth=12, sky=0, under=.3, chip=1, seed=4, extra=e, line=.16)
    for x, h in enumerate(DRIP_FLOOR):
        for y in range(h, 15):
            low[x, y] = rock(x, y)
    stalactites(low, g, STALAGMITES, DRIP_FLOOR, "dripstone", True)
    c.light(150, 150, 110, .35)
    c.light(590, 150, 110, .35)
    c.tiles(low, base=.26, rim=.5, depth=15, sky=.4, under=0, chip=1, seed=5, extra=g, line=.16)
    lichen(c, 9, top, ((6, 0), (12, 0), (19, 0), (34, 1), (40, 1)))
    return c.pack() | {"tips": tips}


def horn(shape, items):
    """画框：角落的岩块加几根大石锥。"""
    e, v = {}, {(x, y): "dripstone" for x, col in enumerate(shape) for y in range(col)}
    stalactites(v, e, items, shape, "dripstone")
    c = Canvas(74, 84, wrap=False)
    return c.tiles(v, extra={q: m for q, m in e.items() if 0 <= q[0] < 74}, base=.05, rim=.32, depth=5, sky=0, under=.5, line=.16, chip=1, seed=8).pack(120)


def drip_nl():
    return horn((2, 2, 1, 1, 1), ((0, 0, 3), (1, 0, 2), (2, 0, 3), (3, 0, 1)))


def drip_nr():
    return horn((1, 1, 1, 2, 2), ((1, 0, 1), (2, 0, 3), (3, 0, 2), (4, 0, 3)))


# ---------- 远古城市 ----------
def tower(v, x0, w, top, bottom, seed, win=3):
    """残破的城楼：深板岩砖和瓦混砌，每隔几行一道磨制深板岩的腰线，顶上缺一角，中间开着空窗。"""
    r = random.Random(seed)
    for x in range(x0, x0 + w):
        broken = r.choice((0, 0, 1, 2)) if x in (x0, x0 + w - 1) else r.choice((0, 0, 0, 1))
        for y in range(top + broken, bottom):
            q = r.random()
            v[x, y] = "polished_deepslate" if (y - top) % 5 == 2 or x in (x0, x0 + w - 1) and (y - top) % 5 == 3 else "deepslate_brick" if (y - top) % 5 < 2 else "cracked_tile" if q < .25 else "deepslate_tile"
    for y in range(top + 3, bottom - 1, win + 2):
        for x in range(x0 + 1, x0 + w - 1, 2):
            if r.random() < .7:
                v.pop((x, y), None)
                if r.random() < .6:
                    v.pop((x, y + 1), None)


def vein(c, seed, x0, y0, w, h, lum=1.0):
    """幽匿脉络：一片片贴在石头上，深色的芯、青色的边，零星几点亮。"""
    a, b, r = noise(seed, 5, 5), noise(seed + 1, 7, 7), random.Random(seed)
    for y in range(h):
        for x in range(w):
            f = min(1, 3 * min(x, w - 1 - x, y, h - 1 - y) / 16 + .35)
            q = (.6 * a[y % 16][x % 16] + .4 * b[y % 16][x % 16]) * f
            if q > .4 and c.px[(y0 + y) * c.w + (x0 + x) % c.w]:
                k = r.random()
                c.put(x0 + x, y0 + y, "#29dfeb" if k < .012 else "#009295" if k < .05 else "#0d1217" if q > .56 else "#052a32" if q > .47 else "#034150", lum, 1 if k < .05 else 0)


def city_far():
    """远处：洞顶、擎天的巨柱和古城的天际线。"""
    c, n, v = Canvas(1440, 288), 90, {}
    a = wave(51, n, 1.5, 3, 8, 13)
    for x in range(n):
        for y in range(max(1, round(2.4 + a[x]))):
            v[x, y] = "deepslate"
    for x0 in (4, 19, 35, 52, 68, 83):
        for x in range(x0, x0 + 3):
            for y in range(0, 18):
                v[x, y] = "polished_deepslate" if y % 6 == 5 else "deepslate_brick" if y % 6 == 4 else "deepslate_tile"
        for x in (x0 - 1, x0 + 3):
            v[x, 4] = v[x, 5] = "deepslate_brick"
    for x0, w, top in ((0, 4, 11), (8, 6, 9), (14, 4, 12), (23, 7, 10), (31, 3, 12), (39, 5, 11), (45, 6, 12), (56, 5, 9), (62, 5, 11), (72, 7, 9), (79, 3, 12), (87, 3, 10)):
        tower(v, x0, w, top, 18, x0 + 3)
    return c.tiles(v, base=.42, rim=.32, depth=8, sky=.15, chip=1, seed=2, line=.14).pack(90)


def city_mid():
    """中景：两侧的城墙和拱桥，挂着灵魂灯笼。"""
    c, v = Canvas(1440, 290), {}
    for x0, w, top in ((2, 7, 8), (13, 6, 7), (22, 5, 10), (62, 6, 9), (71, 7, 6), (82, 6, 9)):
        tower(v, x0, w, top, 19, x0 + 40)
    for x0, x1, y in ((9, 13, 12), (19, 22, 12), (68, 71, 11), (78, 82, 12)):    # 楼与楼之间的连桥
        for x in range(x0, x1):
            v[x, y] = "deepslate_brick"
            if x % 2:
                v[x, y - 1] = ("deepslate_tile", 1, "t")
    r, tops = random.Random(4), {}
    for x, y in v:
        tops[x] = min(y, tops.get(x, 99))
    for x, y in tops.items():                                                   # 楼顶爬满幽匿
        if r.random() < .45:
            v[x, y] = "sculk"
    for x0, y in LAMPS:
        c.light(x0 + 720, y + 10, 92, .9)
    c.tiles(v, base=.38, rim=.42, depth=9, sky=.25, chip=0, seed=6, line=.14)
    for x, y in tops.items():
        if r.random() < .5 and y < 17:
            vein(c, x * 7 + 3, x * 16 - 4, y * 16 + 6, 24, 22)
    return c.pack(200)


def city_main():
    """主层：强化深板岩的传送门框架、幽匿地面和洞顶。"""
    c, n, r, p = Canvas(720, 230), 45, random.Random(31), patch(23, 45)
    top, low, gate = {}, {}, {}
    rock = lambda x, y: "cobbled_deepslate" if p(x, y) > .68 else "tuff" if p(x + 9, y) > .78 else "deepslate"
    for x, h in enumerate(CITY_ROOF):
        for y in range(h):
            top[x, y] = rock(x, y)
    c.tiles(top, base=.26, rim=.44, depth=12, sky=0, under=.35, chip=1, seed=4, line=.16)
    for x in range(16, 29):
        gate[x, 2] = "reinforced"
    for y in range(3, 9):
        gate[16, y] = gate[28, y] = "reinforced"
    c.light(360, 100, 150, .55)
    c.tiles(gate, base=.62, rim=.34, depth=7, sky=.25, chip=0, seed=9, line=.1)
    for x, h in enumerate(CITY_FLOOR):
        for y in range(h, 15):
            low[x, y] = "sculk" if y - h < 1 + (p(x, 3) > .5) else "deepslate_tile" if r.random() < .16 else rock(x, y)
    for x in CATALYSTS:                                                         # 催发体立在地面上
        low[x, CITY_FLOOR[x] - 1] = "catalyst"
    for x in FIRES:
        low[x, CITY_FLOOR[x]] = "soul_sand"
    c.tiles(low, base=.32, rim=.55, depth=15, sky=.45, chip=1, seed=5, line=.16)
    ys = lambda x: CITY_FLOOR[(x // 16) % n] * 16
    for x in range(720):                                                        # 幽匿块表面零星的亮点
        if low[x // 16, CITY_FLOOR[x // 16]] == "sculk" and r.random() < .1:
            c.put(x, ys(x) + r.randrange(1, 15), r.choice(("#29dfeb", "#009295", "#009295", "#05625d")), 1, 1)
    for x0, y0, w, h, s in ((250, 28, 40, 22, 5), (296, 30, 30, 16, 9), (398, 28, 34, 20, 13), (438, 30, 26, 26, 17), (254, 84, 18, 40, 21), (446, 96, 18, 34, 25)):    # 框架上爬着幽匿脉络
        vein(c, s, x0, y0, w, h)
    for x, k in ((70, 22), (212, 16), (470, 18), (640, 24), (30, 14), (560, 13)):
        chain(c, x, CITY_ROOF[x // 16] * 16 - 1, k)
    return c.pack()


def ruin(mirror):
    """画框：近处的断墙，墙角爬着幽匿。"""
    shape = (4, 3, 1, 1)
    c = Canvas(66, 84, wrap=False)
    v = {(3 - x if mirror else x, y): "polished_deepslate" if x == 1 and y == 2 else "deepslate_brick" if x < 2 else "deepslate" for x, h in enumerate(shape) for y in range(h)}
    c.tiles(v, base=.05, rim=.34, depth=5, sky=0, under=.5, line=.16, chip=0, seed=8)
    for x, y, w, h in ((2, 46, 26, 20), (20, 30, 20, 18), (38, 4, 24, 14)):
        vein(c, 3 + x + mirror, 64 - x - w if mirror else x, y, w, h, .5)
    return c.pack(110)


# ---------- 主世界 ----------
def ow_far():
    """雪山：石头山体，越高雪越厚，山脚一线云杉。"""
    c, n, v, r = Canvas(1440, 260), 90, {}, random.Random(7)
    hs = [0] * n
    for cx, h, k in ((3, 10, .8), (14, 9, .7), (24, 11.5, .9), (35, 8.5, .7), (46, 13, 1), (55, 9, .7), (65, 12, .9), (76, 9.5, .8), (86, 8, .8)):
        for x in range(n):
            d = min(abs(x - cx), n - abs(x - cx))
            hs[x] = max(hs[x], round(h - d * k + r.choice((0, 0, .5))))
    for x, h in enumerate(hs):
        top = 15 - max(2, h)
        deep = (h > 6) + (h > 8) + (h > 11)
        for y in range(top, 17):
            v[x, y] = "snow" if y < top + deep else "snow_top" if y == top and h > 5 else "coal_ore" if r.random() < .03 else "iron_ore" if r.random() < .02 else "stone"
    return c.tiles(v, base=.5, rim=.3, depth=10, sky=.2, chip=0, seed=2, line=.12).pack(110)


def tree(v, x, y, h, kind="oak"):
    """正侧面的树，y 为地面那一格的行号。橡树的树冠下面两层五格宽、上面两层三格宽；云杉从尖顶往下一圈宽一圈窄。"""
    leaf, log = kind + "_leaves", kind + "_log"
    for k in range(1, h + 1):
        v[x, y - k] = log
    if kind == "oak":
        for dy, w in enumerate((2, 2, 1, 1)):
            for dx in range(-w, w + 1):
                v[x + dx, y - h + 1 - dy] = leaf
    else:
        for i, w in enumerate((0, 1, 0, 1, 2, 1, 2, 1, 2)[:h]):
            for dx in range(-w, w + 1):
                if w or i < 2:                                                  # 树冠收到最窄处露出树干
                    v[x + dx, y - h - 1 + i] = leaf


def house(c, v, x0, y, kind):
    """村里的小屋，五格宽。plains 是圆石墙配橡木楼梯的四坡顶；tall 是两层、上层木板墙的人字顶；taiga 是云杉木屋，屋顶由一根根原木搭成。返回烟囱口。"""
    log, wall, up = ("spruce_log", "cobble", "spruce_planks") if kind == "taiga" else ("oak_log", "cobble", "planks")
    tall, mid = 4 if kind == "tall" else 3, x0 + 2
    for k in range(1, tall + 1):
        for x in range(x0, x0 + 5):
            v[x, y - k] = log if x in (x0, x0 + 4) else (up, .92) if k > 2 else wall
    v[mid, y - 1], v[mid, y - 2] = "door_bottom", "door_top"
    panes = [(x0 + 1, y - 2)] + ([(mid, y - 4)] if tall > 3 else [])
    for q in panes:
        v[q] = "window"
        c.light(q[0] * 16 + 8, q[1] * 16 + 8, 46, .6)
    stair, step = ("spruce_stairs", "spruce_end") if kind == "taiga" else ("oak_stairs", "oak_stairs")
    for k in range(4):                                                          # 屋顶：每层往里收一格
        a, b, r = x0 - 1 + k, x0 + 5 - k, y - tall - 1 - k
        for x in range(a, b + 1):
            v[x, r] = stair if kind == "plains" else (up, .72)
        if a == b:
            v[a, r] = (stair, 1, "t")
        else:
            v[a, r], v[b, r] = (step, 1, "" if kind == "taiga" else "tl"), (step, 1, "" if kind == "taiga" else "tr")
    if kind == "plains":
        v[mid, y - 3] = "planks"
    v[x0 + 3, y - tall - 3] = v[x0 + 3, y - tall - 4] = "cobble"                 # 烟囱
    return (x0 + 3) * 16 + 4, (y - tall - 4) * 16, panes, ((x0 + 3) * 16 + 7, (y - 1) * 16 - 2)


def ow_hill():
    """中景：丘陵、树林和村庄。"""
    c, n, v, smoke, lamps, torches = Canvas(1440, 280), 90, {}, [], [], []
    for x, h in enumerate(HILL):
        for y in range(h, 18):
            v[x, y] = "grass" if y == h else "dirt" if y < h + 7 else "stone"
    for x, h, kind in ((1, 5, "oak"), (10, 6, "spruce"), (14, 4, "oak"), (23, 7, "spruce"), (36, 4, "oak"), (41, 8, "spruce"), (44, 6, "spruce"), (56, 5, "oak"), (68, 7, "spruce"), (77, 5, "oak"), (81, 7, "spruce"), (84, 6, "spruce"), (87, 4, "oak")):
        tree(v, x, HILL[x], h, kind)
    for x0, kind in HOUSES:
        x, y, panes, torch = house(c, v, x0, HILL[x0], kind)
        smoke.append((x, y))
        lamps += [(q[0] * 16 + 8, q[1] * 16 + 8, 30) for q in panes]
        torches.append(torch)
    for x in range(*FIELD):
        v[x, HILL[x]] = "farmland"
    c.tiles(v, base=.72, rim=.26, depth=10, sky=.2, chip=0, seed=6, line=.1)
    r = random.Random(3)
    for x, y in torches:                                                        # 门边的火把
        c.art(x, y, *TORCH, 1, "wy")
        c.light(x + 1, y - 7, 34, .7)
        lamps.append((x + 1, y - 7, 26))
    wood = {"l": "#c29d62", "p": "#af8f55", "m": "#967441", "d": "#67502c"}
    for x in range(FIELD[0] * 16, FIELD[1] * 16):                               # 麦田：一垄垄金黄的麦子
        y, n = HILL[x // 16] * 16 + 1, 10 + r.randrange(4)
        if x % 4 != 3:
            for i in range(n):
                c.put(x, y - i, "#7d8a35" if i < 3 else "#a5862f" if i < 6 else r.choice(("#d8b84a", "#c9a53c", "#e3ca62")) if i < n - 1 else "#e9d57a", .95)
    for x in (FIELD[0] - 1, FIELD[1]):                                          # 田边的橡木栅栏
        y = HILL[x] * 16
        c.art(x * 16, y, ["      lpmd      "] * 4 + ["llllllpppmmmmmmm", "ddddddpmmddddddd", "      lpmd      ", "      lpmd      ", "llllllpppmmmmmmm", "ddddddpmmddddddd"] + ["      lpmd      "] * 6, wood, .95)
    x, y = BELL * 16, HILL[BELL] * 16                                           # 村口的钟：两根石柱架着一根深色橡木梁
    stone = ["sStt", "SstT", "ssST", "stST"]
    for dx in (0, 24):
        c.art(x + dx, y, [stone[i % 4] for i in range(26)], {"s": "#8f8f8f", "S": "#7f7f7f", "t": "#747474", "T": "#5c5c5c"}, .95)
    c.art(x + 4, y - 21, ["bbbbBbbbbbbbBbbbbbbb", "bBbbbbbbBbbbbbbBbbbb", "ddddddddddddddddddd "], {"b": "#4f3218", "B": "#3e2912", "d": "#291a0c"}, 1)
    c.art(x + 8, y - 6, ["     dd     ", "   lyygho   ", "  lwyygghO  ", "  lwyygghO  ", "  lwyygghO  ", "  lwyygghO  ", "  lyygghhO  ", " lwyyygghhO ", "lwwyyyggghhO", "OOOOOOOOOOOO", "     kk     "],
          {"l": "#fff68d", "w": "#feffbd", "y": "#ffec4f", "g": "#fed639", "h": "#f5cc27", "o": "#e9b115", "O": "#d39632", "d": "#8c6b0d", "k": "#7b5e0d"}, 1)
    return c.pack(250) | {"smoke": smoke, "lamps": lamps}


def ow_main():
    """主层：草地断面和两棵大树，草皮下是泥土和石头。"""
    c, n, v, r, p = Canvas(720, 230), 45, {}, random.Random(9), patch(29, 45)
    for x, h in enumerate(MEADOW):
        for y in range(h, 15):
            v[x, y] = "grass" if y == h else "dirt" if y < h + 2 + (p(x, 1) > .5) else "coal_ore" if r.random() < .08 else "iron_ore" if r.random() < .06 else "stone"
    trees = ((6, 5, "oak"), (38, 7, "spruce"), (43, 4, "oak"), (1, 7, "spruce"))
    for x, h, kind in trees:
        tree(v, x, MEADOW[x], h, kind)
    c.tiles(v, base=.34, rim=.5, depth=14, sky=.4, chip=0, seed=5, line=.14)
    ys = lambda x: MEADOW[(x // 16) % n] * 16
    trunk = {q for t, _, _ in trees for q in range(t * 16 - 5, t * 16 + 21)}
    green = ("#3f6a24", "#4d7f2c", "#639e3a", "#82bf55", "#a5d47e")
    spots = [x for x in range(4, 716, 7) if x not in trunk]
    blades(c, 11, [x for x in spots if r.random() < .42], ys, green, 1, 8)
    last = -99
    for x in spots:
        if r.random() < .22 and x - last > 13:
            rows, pal = r.choice(FLOWERS)
            c.art(x, ys(x), rows, {"g": "#4a8f28", "G": "#2c7029", **pal}, 1.05)
            last = x
    return c.pack()


def canopy(mirror):
    """画框：头顶垂下来的橡树叶，近得只剩剪影。"""
    c = Canvas(82, 78, wrap=False)
    shape = (3, 2, 2, 1, 1) if mirror else (2, 3, 1, 2, 1)
    v = {(4 - x if mirror else x, y): "oak_leaves" for x, h in enumerate(shape) for y in range(h)}
    return c.tiles(v, base=.1, rim=.34, depth=6, sky=0, under=.35, line=.1, chip=0, seed=8 + mirror).pack(110)


JOBS = {f.__name__: f for f in (nether_far, nether_fort, nether_main, nether_nl, nether_nr, end_far, end_back, end_main, end_near, end_nl, end_nr,
                                drip_far, drip_mine, drip_main, drip_nl, drip_nr, city_far, city_mid, city_main, ow_far, ow_hill, ow_main)}
JOBS.update(ow_nl=lambda: canopy(False), ow_nr=lambda: canopy(True), city_nl=lambda: ruin(False), city_nr=lambda: ruin(True))


def run(name):
    return name, JOBS[name]()


if __name__ == "__main__":
    want = [n for n in JOBS if not sys.argv[1:] or any(n.startswith(p) for p in sys.argv[1:])]
    data = json.loads(OUT.read_text()) if OUT.exists() else {}
    with ProcessPoolExecutor(5) as e:
        for n, t in e.map(run, want):
            data[n] = t
            print(f"{n}: {t['w']}x{t['h']} {len(t['idat']) * 3 // 4096}KiB {len(t['pal'])}色", end="  ")
    data = {n: data[n] for n in JOBS if n in data}
    OUT.write_text(json.dumps(data, separators=(",", ":")))
    print(f"\n共 {OUT.stat().st_size // 1024} KiB")
