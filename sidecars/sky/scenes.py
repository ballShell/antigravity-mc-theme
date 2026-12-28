"""下界、末地、溶洞、远古城市四个场景。全部图形为程序绘制的原创像素画，不含游戏素材。

每个函数返回 (天空四个色标, CSS, 图形)。坐标以面板水平中线为 0，左右各画 1440，窗口多宽都能铺满。
画面主体放在 y 0 至 300：官方遮罩会让壁纸越往下越淡。
"""
import functools
import math
import random

import mobs
from terrain import atlas, bitmap, bloom, drift, edge, floor, haze, image, shade, sheet, soft, strip
from pixels import W, Art, ceiling, contrast, curve, fill, ground, halo, keyframes, line, mix, motes, peaks, ridge, runs  # noqa: F401

# ---------- 下界 ----------
# 灰白的方块身体：细缝一样的闭眼、小嘴、淡粉的泪痕和灰斑。c 亮边，b 暗侧，d、D 灰斑，t 泪痕，k、K 眼和嘴
GHAST = """
cccccccccccccccc
aaaadaaaaaaaaaab
aaadaaaaaatdaaab
aaataaaaaaadtaab
aaaaaaaaaaaaaaab
aakkkKaaaKkkkaab
aaataaaaaaataaab
adataaaaaatadadb
dDataadaaatadaDd
aaadaaaaaaaaaadb
Ddaaaaaadaadaadb
adDaadaaaaaaadDb
aaaaaaaKkkaaaaab
dDaaaaaaaaaaddab
abaadaaaaadaabbb
bbbbbbbbbbbbbbbb""".split()
# 吐火球时：红眼圆睁，嘴张开。画在闭眼的脸上面
GHAST_CRY = {(x, y): k for y, x0, row in ((4, 2, "kkkk"), (5, 2, "krrk"), (6, 2, "krrk"), (7, 3, "tt"), (4, 9, "kkkk"), (5, 9, "krrk"), (6, 9, "krrk"), (7, 10, "tt"), (11, 6, "kkkk"), (12, 6, "kRRk"), (13, 6, "kkkk")) for x, k in enumerate(row, x0)}
# 触手：根部位置、长度、前后层（g 最远，f 居中，e 最近，大写为暗侧）、摆动相位
LIMBS = ((2, 8, "g", 1.0), (7, 10, "g", 3.0), (12, 8, "g", 5.0), (4, 12, "f", 2.0), (10, 9, "f", 4.0), (0, 10, "e", 0), (5, 11, "e", 6.0), (9, 13, "e", 2.6), (14, 11, "e", .8))
GHAST_W, GHAST_U, SWAYS, DEPTH, BAND = 34, 5, 24, 15, 3


def tentacles(frame):
    """触手的一帧：方直的长条，绕根部整根摆动，每根快慢一致、先后错开；末端略微滞后，不会显得僵。"""
    f = 2 * math.pi * frame / SWAYS
    g = [[" "] * GHAST_W for _ in range(DEPTH)]
    for x, n, k, ph in LIMBS:
        for d in range(n):
            c = round(GHAST_W // 2 - 8 + x + d * math.tan(.25 * math.sin(f + ph - d * .05)) + (d / 13) ** 2 * .8 * math.sin(f + ph - 1.3))
            g[d][c], g[d][c + 1] = "d" if k == "e" and (d + x) % 5 == 3 else k, k.upper()
    return ["".join(r) for r in g]


def ghast_path(t):
    """漂浮路线，t 从 0 到 1 走完一圈：在瀑布两侧绕着飘，高低不定。"""
    w = 2 * math.pi * t
    return 132 + 184 * math.sin(w) + 24 * math.sin(2 * w + 1), 68 + 20 * math.sin(w) + 20 * math.sin(3 * w + .5) + 8 * math.sin(5 * w)


def ghast_lean(band):
    """触手往移动的反方向拖，越往下拖得越多、反应越慢。"""
    def at(t):
        q = t - .006 * band
        v = (ghast_path(q + .004)[0] - ghast_path(q - .004)[0]) / .008 / 1500
        return -24 * v * ((band + .5) * BAND / DEPTH) ** 1.15, 0
    return at


def ghast(a, tone):
    u, w = GHAST_U, GHAST_W * GHAST_U
    frames = [tentacles(i) for i in range(SWAYS)]
    a.raw('<g class="gp"><g class="gb">')
    for b in range(DEPTH // BAND):
        a.raw(f'<g class="g{b}"><svg x="{-w // 2}" y="{(16 + b * BAND) * u - 1}" width="{w}" height="{BAND * u + 1}"><g class="sway">')
        a.raw(sheet([rows[b * BAND:(b + 1) * BAND] for rows in frames], u, tone))
        a.raw("</g></svg></g>")
    a.raw(sheet([GHAST], u, tone, -8 * u, 0))
    cry = ["".join(GHAST_CRY.get((x, y), " ") for x in range(16)) for y in range(16)]
    a.raw('<g class="cry">' + sheet([cry], u, tone, -8 * u, 0) + "</g>")
    soft(a, "fbg", "#ffb14a", [], .8)
    a.raw('<g class="shot"><circle cy="62" r="34" fill="url(#fbg)"/>' + sheet([[" oOOo ", "oOyyOo", "OyYYyO", "OyYYyO", "oOyyOo", " oOOo "]], 4, tone, -12, 50) + "</g></g></g>")
    bands = range(DEPTH // BAND)
    # 每 24 秒睁眼吐一颗火球：先睁眼，火球飞出去落进熔岩海，再闭眼
    return (f"@keyframes sway{{to{{transform:translateX({-SWAYS * w}px)}}}}.sway{{animation:sway {SWAYS / 10}s steps({SWAYS}) infinite}}"
            "@keyframes cry{0%,80%{visibility:hidden}80%,90%{visibility:visible}90%,100%{visibility:hidden}}.cry{animation:cry 24s step-end infinite}"
            "@keyframes shot{0%,85%{visibility:hidden;transform:none}85%{visibility:visible;transform:none;animation-timing-function:steps(20)}93.333%{visibility:visible;transform:translate(-190px,150px)}93.4%,100%{visibility:hidden;transform:none}}"
            ".shot{visibility:hidden;animation:shot 24s step-end infinite}"
            + keyframes("gb", 12, lambda t: (0, 5 * math.sin(2 * math.pi * t))) + ".gb{animation:gb 3.6s steps(3) infinite}"
            + keyframes("gp", 40, ghast_path) + ".gp{animation:gp 48s steps(12) -5s infinite}"
            + "".join(keyframes(f"g{b}", 40, ghast_lean(b)) + f".g{b}{{animation:g{b} 48s steps(12) -5s infinite}}" for b in bands))


LAVA = ("#b92d04", "#c73a06", "#cf4a0a", "#d55a10", "#dd6c1a", "#e88a2c", "#f2ac44", "#fbd460")
SEA = ("#1f3f80", "#24478c", "#294f98", "#2d57a4", "#3562b4", "#3f76e4", "#8db8ff")


def cloudy(seed, w, h, cx, cy):
    """横竖都首尾相接的平滑噪声，cx、cy 为每个起伏的宽高（格）。"""
    r, nx, ny = random.Random(seed), max(1, round(w / cx)), max(1, round(h / cy))
    g = [[r.random() for _ in range(nx)] for _ in range(ny)]
    s = lambda t: t * t * (3 - 2 * t)
    out = []
    for y in range(h):
        v = y / h * ny
        j, b = int(v), s(v % 1)
        row = []
        for x in range(w):
            u = x / w * nx
            i, a = int(u), s(u % 1)
            p = lambda q, k: g[(j + k) % ny][(i + q) % nx]
            row.append((p(0, 0) * (1 - a) + p(1, 0) * a) * (1 - b) + (p(0, 1) * (1 - a) + p(1, 1) * a) * b)
        out.append(row)
    return out


def ranked(v, share):
    """按大小排名分成几档，share 为各档的比例。"""
    flat, cut, acc = sorted(q for row in v for q in row), [], 0
    for k in share[:-1]:
        acc += k / sum(share)
        cut.append(flat[min(len(flat) - 1, int(acc * len(flat)))])
    return [[sum(q >= c for c in cut) for q in row] for row in v]


def lava_skin(seed, w, h, cx=3.2, cy=3.2):
    """熔岩的纹理：橙红的底，一团团发黄的亮斑。"""
    a, b = cloudy(seed, w, h, cx, cy), cloudy(seed + 1, w, h, cx * 1.9, cy * 1.9)
    return ranked([[.62 * p + .38 * q for p, q in zip(r, s)] for r, s in zip(a, b)], (6, 14, 22, 24, 16, 9, 6, 3))


def water_skin(seed, w, h):
    """水的纹理：深浅相近的蓝，横着几道浅色的波光。"""
    r, g = random.Random(seed), ranked(cloudy(seed, w, h, 9, 1.4), (14, 24, 30, 22, 10))
    for _ in range(w * h // 95):
        x, y, n = r.randrange(w), r.randrange(h), r.randrange(3, 9)
        for i in range(n):
            g[y][(x + i) % w] = 5 if r.random() < .8 else 6
    return g


@functools.lru_cache(8)
def lava_column(w, seed):
    return lava_skin(seed, w, 60, 2.6, 9)


def lavafall(a, x, w, y0, y1, seed=1):
    """熔岩瀑布：竖向拉长的亮斑往下流，落点溅起亮沫。"""
    n, r = w // 2, random.Random(seed)
    g = lava_column(n, seed)
    rows = [[LAVA[max(0, min(7, k + 1 - 2 * (i in (0, n - 1)) - (i in (1, n - 2))))] for i, k in enumerate(row)] for row in g]
    a.raw(f'<svg x="{x}" y="{y0}" width="{w}" height="{y1 - y0}"><g class="fall"><g id="lf">{bitmap(rows, 2, 0, -120)}</g>'
          + "".join(f'<use href="#lf" y="{120 * q}"/>' for q in range(1, (y1 - y0) // 120 + 2)) + "</g></svg>")
    for i in range(7):
        a.r(x - 12 + i * (w + 18) // 7, y1 - 4 - 4 * (i % 2), 8, 8, LAVA[7 - i % 2])


def nether(mode):
    L = mode == "light"
    sky = "#2c0709 #c24a20 #f5a457 #f0a868" if L else "#130405 #4f180d #8a3b18 #1a1c21"
    fog, k = ("#d9622c", 1) if L else ("#5c1e0f", .66)
    lit = lambda f, power=1.0, key="#ffe4d8", c=fog, dark="#260b09" if L else "#140606": dict(dark=dark, key=mix("#000000", key, k), glow="#ff6a1e", fog=c, f=f, power=power * (1 if L else .85))
    a = Art()
    bloom(a, "b1", 196, 214, 430, 190, "#ffd98a", .85 if L else .4)
    # 一、最远的崖影，几乎化在亮雾里
    a.raw(f'<g class="l1" opacity="{.4 if L else .45}"><use href="#nether_far" transform="translate(300 92) scale(.6)"/></g>')
    # 二、远崖
    a.raw('<g class="l2">' + strip("nether_far", 0, 1, **lit(.6, .5)) + "</g>")
    haze(a, "h1", 90, 240, "#ffb25e", .7 if L else .3)
    # 三、要塞长桥
    a.raw('<g class="l3">' + strip("nether_fort", 0, 1, **lit(.2, .7, c="#a83c1c" if L else "#43140c")) + "</g>")
    bloom(a, "b2", 198, 150, 110, 190, "#ff8a2a", .75)
    lavafall(a, 176, 44, 0, 256, 1)
    bloom(a, "b3", 198, 240, 120, 34, "#fff0b0", .8)
    haze(a, "h2", 170, 262, "#ff9a3e", .55 if L else .28)
    # 四、熔岩海：三层浪，浪头发亮，往下沉成暗红，上面漂着黑壳；越近越暗越快
    dim = lambda k, c="#3a0c06": [sink(q, c, k) for q in LAVA]
    ripples(a, "lava", 3, 238, ((0, dim(0 if L else .22), "#ffe9a0" if L else "#ffd27a"), (14, dim(.2 if L else .42), "#ffb84a" if L else "#e8842e"), (32, dim(.44 if L else .62), "#ee6f1c" if L else "#a8420f")), "#2a0806")
    # 五、主层：两岸、洞顶和巨型菌
    a.raw('<g class="l4">' + strip("nether_main", 0, 2, **lit(0)))
    soft(a, "gs", "#ffc765", [(x, y, r) for x, y, r in ((-272, 48, 92), (112, 48, 84), (-608, 80, 76), (560, 48, 84), (-448, 176, 60), (-368, 144, 60), (432, 176, 60), (336, 144, 60))], .5)
    a.raw("</g>")
    # 六、恶魂飘在主层前面
    float_css = ghast(a, dict(zip("acbdDtkKeEfFgGrRoOyY", ("#efe9e5 #ffffff #cbc0ba #dbd1cc #c2b6b0 #e3bfb8 #433b3a #8f8480 #e4dbd6 #bcaea7 #c4b5ad #9d8c84 #a3918a #84726b #e0301e #8e1a10 #c9390a #ff7a18 #ffc044 #fff3c4" if L else
                                                                 "#c3b9b4 #ddd5d1 #94877f #aea29c #94877f #b58f88 #2a2322 #6a5f5b #b5aaa4 #8a7b73 #92837a #6f6058 #716159 #55473f #e0301e #7a150d #b83208 #f06c12 #ffb63a #fff0b8").split())))
    a.raw(motes(5, 80, 30, 380, "#ffc46a", (3, 3, 4), 3))
    # 七、最前面的画框
    near = edge("nether_nl", 0, -46, -16, 4, "l5", **lit(0, .8, dark="#1c0707")) + edge("nether_nr", 1, -234, -16, 4, "l5", **lit(0, .8, dark="#1c0707"))
    css = ("@keyframes fall{to{transform:translateY(120px)}}.fall{animation:fall 6s steps(30) infinite}"
           + float_css + drift("l1", 3, k=4) + drift("l2", 6, k=4) + drift("l3", 11) + drift("l4", 20) + drift("l5", 34)
           + flow(((320, 64), (-320, 40), (320, 32)))
           + "@keyframes up{to{transform:translate(12px,-70px);opacity:0}}" + "".join(f".m{i}{{animation:up {t}s steps({t * 5}) infinite}}" for i, t in enumerate((9, 12, 15))))
    return sky, css, str(a), near


# ---------- 末地 ----------
# 黑曜石柱：左缘格数、高、宽，与 tools/terrain/bake.py 共用
PILLARS = ((26, 11, 3), (37, 8, 2), (51, 10, 3), (64, 8, 2), (15, 9, 2), (77, 11, 3), (4, 10, 3), (87, 8, 2))
FRONT = ((20, 8, 3), (57, 11, 3), (70, 8, 3), (9, 11, 3), (82, 9, 3))


CRYSTAL_W, SPINS = 34, 40


@functools.lru_cache(1)
def crystal_frames():
    """末影水晶转一圈：最外和里面各一层玻璃方框，中间是洋红色的核，正面刻着符文。"""
    def spin(v, a):
        x, y, z = v
        return x * math.cos(a) + z * math.sin(a), y, z * math.cos(a) - x * math.sin(a)

    def tilt(v, t=math.pi / 3, k=math.sqrt(.5)):
        """绕水平面里的斜轴转 60 度，方块就立在一个角上。"""
        x, y, z = v
        d, c, n = (x + z) * k * (1 - math.cos(t)) * k, math.cos(t), math.sin(t) * k
        return x * c - y * n + d, y * c + (x - z) * n, z * c + y * n + d

    corner = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    edges = [(i, j) for i in range(8) for j in range(i) if sum(a != b for a, b in zip(corner[i], corner[j])) == 1]
    faces = [[k for k in range(8) if corner[k][ax] == s] for ax in range(3) for s in (-1, 1)]
    out, m = [], CRYSTAL_W / 2
    for f in range(SPINS):
        a, g = 2 * math.pi * f / SPINS, [[" "] * CRYSTAL_W for _ in range(CRYSTAL_W)]
        one = lambda v: spin(tilt(v), a)
        two = lambda v: one(tilt(spin(v, a)))
        three = lambda v: two(tilt(spin(v, a)))
        at = lambda v, s: (m + v[0] * s, m - v[1] * s)
        core = [three(v) for v in corner]
        for q in faces:                                                         # 核：朝前的三个面，越正对越亮
            c = [sum(core[k][d] for k in q) / 4 for d in range(3)]
            if c[2] > .02:
                p, r, t, u = q
                fill(g, [at(core[k], 5.6) for k in (p, r, u, t)], "a" if c[2] > .75 else "b" if c[2] > .45 else "c")
                if c[2] > .4:
                    x, y = at(c, 5.6)
                    for dx, dy in ((0, -1), (-1, 0), (0, 0), (1, 1), (0, 2), (-1, 2)):
                        if 0 <= int(y + dy) < CRYSTAL_W:
                            g[int(y + dy)][int(x + dx)] = "r"
        for turn, size, near, far in ((two, 6.9, "g", "h"), (one, 8.6, "w", "f")):       # 玻璃框：靠前的棱亮，靠后的棱淡
            v = [turn(q) for q in corner]
            for i, j in sorted(edges, key=lambda e: v[e[0]][2] + v[e[1]][2]):
                line(g, at(v[i], size), at(v[j], size), near if v[i][2] + v[j][2] > 0 else far)
            for q in v:
                if q[2] > 0:
                    x, y = at(q, size)
                    g[int(y)][int(x)] = "W"
        out.append(["".join(r) for r in g])
    return out


def crystals(a, pillars, ground, phase, o=1.0):
    """柱顶的末影水晶，悬在基岩上方。"""
    a.raw(f'<g opacity="{o}">')
    spots = [(q, (ground - h - 1) * 16 - 16, i) for i, (x0, h, w) in enumerate(pillars) for q in [(x0 + w // 2) * 16 + 8 - 720 + d for d in (-1440, 0, 1440)] if abs(q) < W]
    soft(a, f"cg{phase}", "#f3a6ff", [(x, y, 64) for x, y, _ in spots])
    w = CRYSTAL_W
    if not phase:
        a.raw('<defs><g id="orb">' + sheet(crystal_frames(), 1, {"a": "#e07bff", "b": "#c743ff", "c": "#9a35cf", "r": "#e22181", "g": "#c6e7ff", "h": "#93d2ff88", "w": "#e0f2ff", "f": "#93d2ff70", "W": "#ffffff"}) + "</g></defs>")
    for x, y, i in spots:
        a.raw(f'<g class="c{(i + phase) % 2}"><svg x="{x - w // 2}" y="{y - w // 2}" width="{w}" height="{w}"><g class="orb" style="animation-delay:-{i * .75 + phase * .3:g}s"><use href="#orb"/></g></svg></g>')
    a.raw("</g>")


DRAGON_W, DRAGON_H, DRAGON_U, FRAMES = 112, 98, 3, 28


def bar(g, p, q, w, k, top=None):
    """一段有粗细的方条：翼骨、腿、吻部都用它。top 为上沿的亮色。"""
    n = math.hypot(q[0] - p[0], q[1] - p[1]) or 1
    dx, dy = -(q[1] - p[1]) / n * w / 2, (q[0] - p[0]) / n * w / 2
    fill(g, [(p[0] + dx, p[1] + dy), (q[0] + dx, q[1] + dy), (q[0] - dx, q[1] - dy), (p[0] - dx, p[1] - dy)], k)
    if top:
        s = 1 if dy < 0 else -1
        line(g, (p[0] + s * dx * .7, p[1] + s * dy * .7), (q[0] + s * dx * .7, q[1] + s * dy * .7), top)


def dragon(frame):
    """末影龙的一帧，朝右飞。比例和扇翅的节奏照原版的模型：方块拼的身体，翼骨粗而发灰，翼尖比翼根慢半拍。

    以肩部为原点搭骨架，在三维里转动翅膀再投影，所以扇动时有近大远小和翻面。
    """
    f = 2 * math.pi * frame / FRAMES
    lift = math.sin(f - 1) + 1
    lift = (lift * lift + lift * 2) * .05                                       # 下扇时身体被托起
    root, tip = (math.sin(f) + .125) * .8, -(math.sin(f + 2) + .5) * .75
    pitch = .16 - .22 * math.cos(f)
    g = [[" "] * DRAGON_W for _ in range(DRAGON_H)]
    ox, oy = 73, 54 - 5 * lift

    def wing(side, skin, fold, bone, shine, dark):
        def at(r, x):
            """r 为离身体的距离（21 处是腕关节），x 为前后位置。"""
            i, o = min(r, 21), max(0, r - 21)
            y, z = i * math.sin(root) + o * math.sin(root + tip), 3 + i * math.cos(root) + o * math.cos(root + tip)
            y -= -x * math.sin(pitch)
            return ox - 2 + x - z * .16 - .3 * z * side, oy - 3 - y + .36 * z * side

        wrist, end = at(21, 0), at(42, -1)
        spokes = [end, at(38, -13), at(30, -20), at(21, -21)]
        fill(g, [at(0, 0), wrist, end, at(37, -7), spokes[1], at(32, -14), spokes[2], at(25, -17), spokes[3], at(13, -16), at(5, -20), at(0, -15)], skin)
        for r in (5, 11, 16):                                                   # 翼膜上的褶皱
            line(g, at(r, -3), at(r - 1, -13), fold)
        area = lambda p, q: abs((p[0] - wrist[0]) * (q[1] - wrist[1]) - (p[1] - wrist[1]) * (q[0] - wrist[0])) / 2
        for q, near in ((spokes[3], spokes[1]), (spokes[2], end), (spokes[1], end)):
            if area(q, near) > 34:                                              # 翅膀侧对着人时，翼骨挤在一起，只留前缘那根
                line(g, wrist, q, dark)
                line(g, (wrist[0], wrist[1] - 1), (q[0], q[1] - 1), bone)
        bar(g, wrist, end, 2.2, bone, shine)
        bar(g, at(-1, 0), wrist, 3.6, dark), bar(g, (at(-1, 0)[0], at(-1, 0)[1] - .5), (wrist[0], wrist[1] - .5), 2.6, bone, shine)

    def spine(x):
        """脊柱高度：尾巴微微上扬、一节节甩动，脖子跟着点头。"""
        if x < -24:
            d = -24 - x
            return -d * .13 + d / 46 * 4.2 * math.sin(f + 1.6 - d * .1)
        return 0 if x < 1 else (x - 1) * .13 + (x - 1) / 20 * 1.7 * math.cos(f - .5 - x * .05)

    def leg(x, far):
        """收在身下的腿：前腿短，后腿粗大，往后拖着。"""
        k, sw = "D" if far else "b", 1.1 * math.sin(f - 1 + far)
        o = 4 if far else 0
        if x > -10:
            hip, knee, foot = (ox + x + o, oy + 3 - o * .5), (ox + x - 6 + o, oy + 8 + sw * .5 - o * .5), (ox + x - 4 + o, oy + 14 + sw - o * .5)
            bar(g, hip, knee, 3.2, k), bar(g, knee, foot, 2.6, k), bar(g, (foot[0] - 1, foot[1]), (foot[0] + 4, foot[1] + .5), 2, k)
            if not far:
                line(g, (knee[0] + 1, knee[1]), (foot[0] + 1, foot[1]), "B")
        else:
            hip, knee, foot = (ox + x + o, oy + 1 - o * .5), (ox + x - 10 + o, oy + 8 + sw * .6 - o * .5), (ox + x - 20 + o, oy + 6 + sw * 1.4 - o * .5)
            bar(g, hip, knee, 6, k), bar(g, knee, foot, 4, k), bar(g, foot, (foot[0] - 4, foot[1] + 4), 2.4, k)
            if not far:
                line(g, (hip[0], hip[1] - 1), (knee[0], knee[1] - 2), "B"), line(g, knee, (foot[0], foot[1] - 1), "B")

    def fins(x, y, w, h):
        """背鳍：一块块灰色的小板。"""
        for i in range(w):
            for j in range(h):
                g[y - 1 - j][x + i] = "S" if j == h - 1 or i == w - 1 else "s"

    wing(-1, "f", "F", "e", "E", "c")
    leg(-2, True), leg(-19, True)
    for x in range(-70, 23):                                                  # 尾巴和脖子：一节一节的方块
        if -25 < x < 0:
            continue
        seg = (x + 70) // 4 if x < 0 else x // 4
        top = round(oy - 3 + spine((-70 + seg * 4 + 2) if x < 0 else seg * 4 + 2))
        thick = 3 if x < -62 else 4 if x < -40 or x > 0 else 5
        for y in range(thick):
            g[top + y][ox + x] = "B" if y == 0 else "D" if (x + 70) % 4 == 0 or y == thick - 1 else "b"
        if (x + 70) % 4 == 1 and x < 20:
            fins(ox + x, top, 2, 2)
    leg(-19, False)
    for x in range(-25, 1):                                                   # 躯干
        for y in range(10):
            g[round(oy - 5) + y][ox + x] = "B" if y == 0 else "D" if y > 7 or x == -25 else "k" if (x * 5 + y * 3) % 17 == 0 else "b"
    for x in (-22, -14, -6):
        fins(ox + x, round(oy - 5), 5, 2)
    leg(-2, False)
    hx, hy = ox + 20, round(oy - 5 + spine(21))                               # 头：方颅、扁长的吻、会张合的下颌
    for y in range(8):
        for x in range(8):
            g[hy + y][hx + x] = "B" if y == 0 else "D" if y == 7 or x == 0 else "b"
    fins(hx + 1, hy, 2, 2), fins(hx + 5, hy, 2, 2)
    for y in range(3):
        for x in range(8):
            g[hy + 3 + y][hx + 8 + x] = "B" if y == 0 else "D" if y == 2 else "b"
    g[hy + 2][hx + 13] = g[hy + 2][hx + 14] = "b"                              # 鼻孔
    jaw = 1 + .9 * (1 + math.sin(f))
    bar(g, (hx + 6, hy + 7), (hx + 15, hy + 7 + jaw), 2.2, "D")
    for x, k in ((4, "p"), (5, "P"), (6, "p"), (7, "p")):
        g[hy + 3][hx + x] = k
    g[hy + 4][hx + 6] = g[hy + 4][hx + 7] = "P"
    wing(1, "w", "W", "v", "V", "n")
    return ["".join(row) for row in g]


@functools.lru_cache(1)
def dragon_frames():
    return [dragon(i) for i in range(FRAMES)]


def unseen(name, width):
    """窗口不超过 width 时，龙一飞出画面就隐藏。隐藏的动画不会触发重画，这段时间耗电降到约三分之一。"""
    q = (1300 - width / 2 - DRAGON_W * DRAGON_U / 2 - 8) / 5200 * 100                      # 从左边 -1300 处起飞，多久后进入画面
    show = lambda a: f"{a:.2f}%{{visibility:visible}}{50 - a:.2f}%{{visibility:hidden}}"
    return (f"@keyframes {name}{{0%{{visibility:hidden}}{show(q)}{50 + q:.2f}%{{visibility:visible}}{100 - q:.2f}%,100%{{visibility:hidden}}}}"
            f"@media(max-width:{width}px){{.away{{animation:{name} 130s step-end -24s infinite}}}}")


def end(mode):
    L = mode == "light"
    sky = "#0c0619 #4a2a80 #c99be0 #d9bfe8" if L else "#07040e #22123f #4a2f6b #1a1c21"
    fog, k = ("#9a6cc4", 1) if L else ("#38205c", .66)
    lit = lambda f, power=1.0, key="#fff0e2", c=fog, dark="#170a2b" if L else "#0a0618": dict(dark=dark, key=mix("#000000", key, k), glow="#d873ff", fog=c, f=f, power=power * (1 if L else .85))
    a, r = Art(), random.Random(12)
    for i in range(150):                                                      # 末地天空的杂纹
        a.r(r.randrange(-W, W), r.randrange(0, 170), r.choice((6, 10, 16, 24)), r.choice((2, 4)), r.choice(("#1b1036", "#25164a", "#321d5e") if L else ("#0d081a", "#150e29", "#1d1538")))
    a.raw(motes(12, 80, 6, 200, "#d8c4ff", (2, 2, 3, 4), 3))
    bloom(a, "b1", 40, 226, 560, 190, "#ffd0f4", .8 if L else .32)
    # 一、最远的浮岛，化在亮雾里
    a.raw(f'<g class="l1" opacity=".36"><use href="#end_far" transform="translate(-420 70) scale(.55)"/><use href="#end_far" transform="translate(372 70) scale(.55)"/></g>')
    # 二、远岛和末地城
    a.raw('<g class="l2">' + strip("end_far", 14, 1, **lit(.52, .6)) + "</g>")
    haze(a, "h1", 90, 250, "#f0b8ee", .6 if L else .24)
    # 三、远处一圈黑曜石柱
    a.raw('<g class="l3">' + strip("end_back", 0, 1, **lit(.36, .7, c="#7a4aa8" if L else "#2c1a4a")))
    crystals(a, PILLARS, 15, 0, .75)
    a.raw("</g>")
    haze(a, "h2", 170, 262, "#e8a8ec", .5 if L else .2)
    # 四、末影龙：飞在前后两排柱子之间
    tone = dict(zip("bBDksSpPwWvVnfFeEc", ("#15101d #342b45 #0a0711 #1e172a #6f697c #a29cae #ff8dff #c22bea #0d0915 #221a31 #918b9b #bdb7c6 #5b5567 #1c142c #30254a #6d6580 #8d859f #453d58" if L else
                                                "#0d0a13 #251e33 #050408 #14101d #4c4758 #77717f #ff9bff #b82be0 #07050c #171123 #6b6675 #928d9b #403b4a #120d1d #201832 #4b4559 #666072 #2f293d").split()))
    fw = DRAGON_W * DRAGON_U                                                        # 一帧的宽度
    a.raw(f'<g class="away"><g class="fly"><g class="turn"><g class="drift"><svg x="{-fw // 2}" y="-32" width="{fw}" height="{DRAGON_H * DRAGON_U}"><g class="flap">')
    a.raw(sheet(dragon_frames(), DRAGON_U, tone))
    a.raw("</g></svg></g></g></g></g>")
    # 五、主层：黑曜石柱和末地石地面
    a.raw('<g class="l4">' + strip("end_main", 0, 1, **lit(0)))
    crystals(a, FRONT, 16, 1)
    a.raw("</g>")
    haze(a, "h3", 236, 470, "#8a5cb8", .5 if L else .2)
    # 六、近坡和紫颂植物
    a.raw('<g class="l5">' + strip("end_near", 40, 2, **lit(0, dark="#1c0d33" if L else "#0a0618")) + "</g>")
    # 七、最前面的画框
    near = edge("end_nl", 0, -64, -40, 4, "l6", **lit(0, dark="#120824")) + edge("end_nr", 1, -320, -56, 4, "l6", **lit(0, dark="#120824"))
    css = (f"@keyframes orb{{to{{transform:translateX({-SPINS * CRYSTAL_W}px)}}}}.orb{{animation:orb {SPINS * .15:g}s steps({SPINS}) infinite}}"
           "@keyframes bob{50%{transform:translateY(-8px)}}.c0{animation:bob 6.4s steps(8) infinite}.c1{animation:bob 6.4s steps(8) -3.2s infinite}"
           f"@keyframes flap{{to{{transform:translateX({-FRAMES * fw}px)}}}}.flap{{animation:flap {FRAMES / 20}s steps({FRAMES}) infinite}}"
           # 每 0.05 秒走 2 像素，飞出窗外后掉头飞回；所有动画的节拍都是 0.05 秒的整数倍，凑在同一次重绘里
           "@keyframes fly{0%,100%{transform:translateX(-1300px)}50%{transform:translateX(1300px)}}.fly{animation:fly 130s steps(1300) -24s infinite}"
           + "".join(unseen(f"aw{i}", w) for i, w in enumerate((1500, 1080))) +
           "@keyframes turn{0%{transform:none}50%,100%{transform:scaleX(-1)}}.turn{animation:turn 130s step-end -24s infinite}"
           "@keyframes drift{50%{transform:translateY(24px)}}.drift{animation:drift 14.4s steps(24) infinite}"
           + drift("l1", 3, k=4) + drift("l2", 6, k=4) + drift("l3", 10) + drift("l4", 16) + drift("l5", 24) + drift("l6", 36)
           + "@keyframes w{50%{opacity:.3}}" + "".join(f".m{i}{{animation:w {s}s steps(4) infinite}}" for i, s in enumerate((4.8, 6.4, 11.2))))
    return sky, css, str(a), near


# ---------- 溶洞 ----------
# 以下地形数据与 tools/terrain/bake.py 共用。MINES 每格 16 像素，其余每格 32 像素
MINES, MINE_ROW = ((9, 26), (62, 79), (84, 90), (0, 4)), 12
DRIP_ROOF = (2, 2, 2, 1, 1, 2, 2, 1, 1, 1, 2, 1, 1, 1, 1, 1, 0, 0, 1, 1, 1, 1, 1, 0, 0, 1, 1, 1, 1, 2, 2, 1, 1, 1, 2, 2, 1, 1, 1, 1, 2, 2, 1, 2, 2)
DRIP_FLOOR = (7, 7, 7, 8, 8, 8, 8, 8, 8, 8, 8, 9, 9, 9, 10) + (10,) * 15 + (9, 9, 8, 8, 8, 8, 8, 8, 8, 9, 8, 8, 7, 7, 7)
# 石锥和石笋：(列, 先接几格滴水石块, 石锥几节)
STALACTITES = ((0, 1, 2), (2, 0, 2), (4, 0, 1), (5, 1, 2), (6, 0, 2), (8, 0, 2), (10, 1, 3), (11, 0, 2), (13, 0, 1), (15, 1, 2), (18, 0, 3), (19, 0, 1), (21, 0, 2), (25, 0, 2), (27, 1, 2), (28, 0, 2),
               (30, 0, 2), (31, 0, 1), (33, 1, 3), (34, 0, 2), (36, 0, 2), (38, 1, 2), (40, 0, 1), (43, 1, 1))
STALAGMITES = ((1, 1, 2), (4, 0, 2), (5, 0, 1), (7, 0, 1), (8, 1, 2), (9, 0, 2), (31, 0, 1), (32, 1, 2), (33, 0, 2), (37, 0, 2), (38, 0, 1), (41, 0, 2))
WEB = """
w.....w.w.....g.
.w....w.g....w..
..w..gwwwg..w...
...ww.w.w.ww.g..
.gw.w.wg.w.w..w.
w..w.wwwww.wggw.
gwwwww.w.wwwww.g
..w.gwwwwwg.w...
wwwwwww.wwwwwwww
..g.wgwwwwg.w...
gwwwww.w.wwwwwg.
.w.w..gwwg.w.w..
.g..ww.w.wwg..w.
..w.w.gw.g.ww...
.w...wgwwg...w..
w.....w.g.....w.""".split()
NAPS = ((-608, 32, 0), (-318, 32, 2.4), (4, 32, 4.8), (130, 32, 1.2), (480, 32, 3.6), (318, 32, 6))


def sink(c, deep, k):
    """往深处变暗：先掉蓝和绿，再掉红，熔岩才会越深越红而不发灰。"""
    q = [int(c[i:i + 2], 16) for i in (1, 3, 5)]
    e = [int(deep[i:i + 2], 16) for i in (1, 3, 5)]
    lose = (.55, 1, 1.15) if q[0] > q[2] else (1.1, 1, .8)
    return "#" + "".join(f"{round(max(0, v * (1 - min(1, k * w)) + d * min(1, k * w))):02x}" for v, d, w in zip(q, e, lose))


@functools.lru_cache(16)
def swell(i, kind, seed, tones, crest, deep, h=58, w=160):
    """一层液面的位图：上沿是一格一格的浪，浪头发亮；往下是液体的纹理，越深越暗。宽 160 格，首尾相接。"""
    g = lava_skin(seed + i, w, h) if kind == "lava" else water_skin(seed + i, w, h)
    top = [6 - round(1.4 * math.sin(2 * math.pi * (x // 4 / 40 * 1 + i * .37)) + 1.1 * math.sin(2 * math.pi * (x // 4) / 8 + i)) for x in range(w)]
    px = []
    for y in range(h):
        row = []
        for x in range(w):
            d = y - top[x]
            row.append(None if d < 0 else crest if d == 0 else sink(tones[min(len(tones) - 1, g[y][x] + (d == 1))], deep, round(min(.92, max(0, d - 2) / (h - 14)) * 9) / 9))
        px.append(row)
    return bitmap(px, 2)


def ripples(a, kind, seed, y0, bands, deep, inside=None):
    """水面或熔岩：几层叠在一起，越近越暗、流得越快。bands 为 (往下几像素, 各档颜色, 浪头)。inside 画水里的东西，隔着最前面那层半透明的水。"""
    for i, (dy, tones, crest) in enumerate(bands):
        last = inside and i == len(bands) - 1
        if last:
            inside()
        a.raw(f'<g class="v{i}"{" opacity=" + chr(34) + ".62" + chr(34) if last else ""}><g id="lv{i}">{swell(i, kind, seed, tuple(tones), crest, deep)}</g>'.replace('<image x="0" y="0"', f'<image x="0" y="{y0 + dy - 12}"')
              + "".join(f'<use href="#lv{i}" x="{320 * q}"/>' for q in range(-5, 5) if q) + "</g>")


def flow(speeds):
    return "".join(f"@keyframes v{i}{{to{{transform:translateX({d}px)}}}}.v{i}{{animation:v{i} {t}s steps({t * 5}) infinite}}" for i, (d, t) in enumerate(speeds))


def dripstone(mode):
    L = mode == "light"
    sky = "#26160f #8a5636 #eab67e #e2b286" if L else "#0f0907 #3a2216 #6e4a2e #1a1c21"
    fog, k = ("#c98a58", 1) if L else ("#4e3220", .66)
    lit = lambda f, power=1.0, key="#fff0e0", c=fog, dark="#22140f" if L else "#110a08": dict(dark=dark, key=mix("#000000", key, k), glow="#ffb04a", fog=c, f=f, power=power * (1 if L else .9))
    cast, a = mobs.Cast(), Art()
    fur = dict(zip("bBwhpke", ("#2f241d #150f0c #241b16 #5a4638 #6b4a72 #0a0707 #b9b3ae" if L else "#1f1813 #0d0908 #17110d #41332a #4d3555 #050303 #8f8a86").split()))
    cast.strip("bat", [mobs.bat(i, 6) for i in range(6)], 2, fur, .6)
    cast.strip("nap", mobs.bat_hang(), 2, fur, 6)
    glow = dict(zip("01234567K", ("#084e50 #10686a #1e7d7e #2f9f9f #3ab5b2 #54dd99 #85f1bc #b4ffd6 #033638" if L else "#063c3e #0d5456 #1a6869 #298686 #319c9a #48c486 #74dcaa #96f4c0 #022224").split()))
    cast.strip("squid", [mobs.squid(i) for i in range(24)], 2, glow, 2.4)
    cart = {k: shade(c, 1 if L else .62, "#2a1a14" if L else "#0c0705", "#fff0e0") for k, c in zip("DablLMmnoNk", "#33240f #a5742c #8e6224 #d0d0d0 #8a8a8a #b9bfc8 #a1a6ae #9599a1 #7e8188 #6a6c72 #1c1d1f".split())}
    cast.strip("cartw", [mobs.minecart(i) for i in range(10)], 2, cart, 1)
    cast.strip("carti", [mobs.minecart(0)], 2, cart, 1)
    cast.walker("cart", 40, 196)
    bloom(a, "b1", -40, 208, 520, 190, "#ffe0a6", .85 if L else .3)
    # 一、最远的洞壁；二、远处的石锥和石柱
    a.raw(f'<g class="l1" opacity=".4"><path fill="{mix(fog, "#5f443d", .3)}" d="M-1440 -20h2880v106h-2880z"/><use href="#drip_far" transform="translate(-180 84) scale(.62)"/></g>')
    a.raw('<g class="l2">' + strip("drip_far", 0, 1, **lit(.56, .5)) + "</g>")
    haze(a, "h1", 90, 250, "#ffd39a", .7 if L else .22)
    # 三、废弃矿井，矿车在轨道上来回跑
    a.raw('<g class="l3">')                                                     # 光晕在灯笼后面，不然会把铁链和外框洗没
    soft(a, "gs", "#ffcf6e", [((x * 16 + 8) - 720 + d, MINE_ROW * 16 + 34, 74) for x0, x1 in MINES for x in range(x0 + 4, x1, 6) for d in (-1440, 0, 1440) if abs(x * 16 - 720 + d) < W], .75)
    a.raw(strip("drip_mine", 0, 1, **lit(.14, .9, c="#8a5a38" if L else "#2e1c12")))
    for x, d in ((-516, 6), (318, 21)):
        a.raw(cast.walk("cart", x, MINE_ROW * 16 - 3, d))
    for x, y, flip in ((-448, 208, 1), (400, 208, 1), (-338, 208, -1), (510, 208, -1)):    # 木架角落的蜘蛛网
        a.raw(f'<g transform="translate({x} {y}) scale({flip} 1)" opacity="{.8 if L else .4}">').sprite(0, 0, 2, WEB, {"w": "#fff8ee", "g": "#d8d3cc"}).raw("</g>")
    a.raw("</g>")
    haze(a, "h2", 196, 262, "#ffc98a", .28 if L else .12)
    # 四、地下湖和发光鱿鱼
    dim = lambda k, c="#0a1838": [sink(q, c, k) for q in SEA]
    lap = mobs.SQUID_LAP
    cast.path("swim", lap, 96, mobs.squid_path, .1)
    cast.css.append(f"@keyframes swimF{{0%{{transform:none}}50%,100%{{transform:scaleX(-1)}}}}.swimF{{animation:swimF {lap}s step-end infinite}}")

    def school():
        """每只都踩着自己触手的节奏往前冲。"""
        soft(a, "gq", "#7dffe6", [], .5)
        for x, y, d in ((-318, 324, 0), (-60, 338, 31.2), (70, 322, 14.4), (-1000, 324, 7.2), (900, 322, 40.8)):
            a.raw(f'<g transform="translate({x} {y})">' + cast.along("swim", f'<g class="swimF" {cast.at(d, lap)}><ellipse cx="16" cy="-38" rx="66" ry="40" fill="url(#gq)"/>{cast.show("squid", d)}</g>', d) + "</g>")
    ripples(a, "water", 5, 244, ((0, [mix(q, "#6fb4ff", .2) for q in SEA] if L else dim(.34), "#dcecff" if L else "#8fb4ec"), (15, dim(.06 if L else .5), "#9cc4ff" if L else "#5f86c8"), (33, dim(.3 if L else .66), "#5f92e8" if L else "#38589a")), "#0a1838", school)
    # 五、主层：头顶的大石锥和两岸的石笋
    shine = "#d8fffb" if L else "#8fe0dc"
    a.raw('<g class="l4">' + strip("drip_main", 0, 2, **lit(0)))
    for i, (x, y) in enumerate(atlas()["drip_main"]["tips"][1::2]):           # 滴水：在石锥尖上攒一会儿，再落进湖里，溅开一圈水纹
        for q in (x * 2 - 720, x * 2 + 720 if x < 180 else x * 2 - 2160):
            a.raw(f'<rect class="d{i % 4}" style="--f:{246 - 2 * y}px" x="{q - 1}" y="{2 * y}" width="4" height="8" fill="{shine}"/><rect class="o{i % 4}" x="{q - 15}" y="246" width="32" height="3" fill="#ffffff"/>')
    for x, y, d in NAPS:
        a.raw(f'<g transform="translate({x} {y})">{cast.show("nap", d, True)}</g>')
    a.raw("</g>")
    cast.path("flit", 26, 52, lambda t: (128 * math.sin(mobs.TAU * t) + 34 * math.sin(mobs.TAU * 3 * t + 1), 26 * math.sin(mobs.TAU * 2 * t + .6) + 13 * math.sin(mobs.TAU * 5 * t)), .1)
    for x, y, d in ((-300, 150, 0), (330, 142, 11), (60, 172, 19), (-1000, 150, 7), (980, 152, 15)):
        a.raw(f'<g transform="translate({x} {y})">' + cast.along("flit", cast.show("bat", d), d) + "</g>")
    a.raw(motes(9, 60, 40, 330, "#ffe2a8", (2, 3, 3), 3))
    # 六、最前面的画框
    near = edge("drip_nl", 0, -52, -16, 4, "l5", **lit(0, .7, dark="#180d09")) + edge("drip_nr", 1, -244, -16, 4, "l5", **lit(0, .7, dark="#180d09"))
    css = ""
    for i, (s, o) in enumerate(((6, 0), (8, 2), (7, 4), (10, 5))):
        p = lambda q: f"{100 * (s + q) / s:.5g}%"                                # q：距离一轮结束还有几秒
        hold = "animation-timing-function:step-end"                             # 等待时不更新画面
        css += (f"@keyframes dr{i}{{0%{{opacity:0;transform:none;{hold}}}{p(-3.8)}{{opacity:0;transform:none}}{p(-2)}{{opacity:1;transform:none}}{p(-1.7)}{{opacity:1;transform:translateY(calc(var(--f)*.1))}}"
                f"{p(-1.4)}{{opacity:1;transform:translateY(calc(var(--f)*.42))}}{p(-1.1)}{{opacity:1;transform:translateY(var(--f));{hold}}}{p(-1)}{{opacity:0;transform:translateY(var(--f));{hold}}}100%{{opacity:0;transform:translateY(var(--f))}}}}"
                f"@keyframes ri{i}{{0%{{opacity:0;transform:scaleX(.1);{hold}}}{p(-1)}{{opacity:.9;transform:scaleX(.2)}}{p(-.1)}{{opacity:0;transform:none;{hold}}}100%{{opacity:0;transform:none}}}}"
                f".d{i}{{animation:dr{i} {s}s steps(3) -{o}s infinite}}.o{i}{{transform-box:fill-box;transform-origin:center;opacity:0;animation:ri{i} {s}s steps(3) -{o}s infinite}}")
    css += (drift("l1", 3, k=4) + drift("l2", 6, k=4) + drift("l3", 11) + drift("l4", 20) + drift("l5", 34) + flow(((320, 80), (-320, 64), (320, 40)))
            + "@keyframes w{50%{opacity:.2}}" + "".join(f".m{i}{{animation:w {t}s steps(4) infinite}}" for i, t in enumerate((4.8, 6.4, 9.6))))
    return sky, css + "".join(cast.css), "<defs>" + "".join(cast.defs) + "</defs>" + str(a), near


# ---------- 远古城市 ----------
CITY_ROOF = (3, 3, 2, 2, 1, 1, 2, 2, 2, 1, 1, 1, 1, 1, 1, 0, 0, 0, 1, 1, 1, 1, 0, 0, 0, 1, 1, 1, 0, 0, 1, 1, 1, 1, 2, 2, 1, 1, 1, 2, 2, 2, 2, 3, 3)
CITY_FLOOR = (7, 7, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 9, 9) + (9,) * 15 + (9, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 7, 7, 7)
FIRES = (14, 30, 1, 43)                                                        # 灵魂火所在的列，脚下是灵魂沙
CATALYSTS = (2, 12)                                                            # 催发体所在的列
SCULK = ((-588, "shriek", 1.1), (-508, "sense", .4), (-428, "shriek", 0), (-364, "sense", 1), (548, "shriek", .7), (590, "sense", 1.7))      # 尖啸体和感测体
CANDLES = ((-552, 1), (-402, 0), (276, 0), (300, 1))                           # 蜡烛：左缘、第几种摆法
LAMPS = ((-466, 118), (-322, 150), (302, 128), (420, 96), (556, 140), (-640, 128))         # 中景的灵魂灯笼，像素坐标


CHAIN_TOP = 0                                                                  # 铁链从洞顶岩层里面开始画，不管图层怎么漂移都连得上
LANTERN = ["..mmmm..", ".mlmmdm.", "mllmmmdm", "dbaaaabd", "dabcccad", "dacwwcad", "dacwwcad", "dabcccad", "dbaaaabd", "mllmmmdm", ".dddddd."]


def city(mode):
    L = mode == "light"
    sky = "#03131a #0e4a58 #63c3c6 #9ad9d8" if L else "#020a0e #08262f #1b5560 #1a1c21"
    fog, k = ("#3f9aa4", 1) if L else ("#123c46", .7)
    lit = lambda f, power=1.0, key="#eefbff", c=fog, dark="#081d25" if L else "#041015": dict(dark=dark, key=mix("#000000", key, k), glow="#2fe0f0", fog=c, f=f, power=power * (1 if L else .9))
    glow, core = "#25cfe2", "#c9fbff"
    cast, a, r = mobs.Cast(), Art(), random.Random(6)
    dull = lambda c, k=1: shade(c, k if L else .72 * k, "#0a1e26" if L else "#040c10", "#e6fbff")
    skin = {k: c if k in "TS" else dull(c) for k, c in zip("wWhgscbdTSeuv", "#d1d6b6 #bbc39b #a2af86 #819988 #40576c #074857 #062e37 #0d1217 #12b4b6 #5ff2fb #06262d #164a57 #1d7589".split())}
    hide = dict(zip("BbAucCSPlmgqrR0123nedtT", ("#05090d #0a1217 #13242b #0a3341 #07505a #0c6a70 #25b9b7 #56607a #0c4350 #010208 #39465f #69745f #939675 #b9ba95 #08262c #0b6e72 #18bcb8 #8ff9ff #0a3944 #0b6268 #0a7a80 #0d9ca0 #45e6ea" if L else
                                                "#04080b #0a1419 #152a32 #0a303c #06464f #0a5c62 #1da3a2 #4a546c #0b3b47 #010207 #303c52 #57614f #7d8064 #a0a180 #07222a #0a6368 #16b0ad #8ff9ff #09323c #0a565c #096c72 #0c8b8f #3cd6da").split()))
    cast.strip("wardenw", [mobs.warden(i) for i in range(20)], 2, hide, 2)
    cast.strip("wardeni", [mobs.warden(i, False) for i in range(40)], 2, hide, 4)
    cast.walker("warden", 16, 60)                                               # 走 4 秒、嗅 4 秒；1026 宽的窗口里不会走到画框后面
    cast.strip("shriek", [mobs.shrieker(i) for i in range(8)], 2, skin, 1.6)
    cast.strip("sense", [mobs.sensor(i) for i in range(12)], 2, skin, 2.4)
    cast.strip("fire", [mobs.flame(i) for i in range(16)], 2, {"a": "#0aa2ae", "b": "#23c6d0", "c": "#74f1f5", "d": "#effeff"}, 1.6)
    bloom(a, "b1", 0, 190, 520, 200, "#a8fff4", .75 if L else .34)
    # 一、二：洞顶、巨柱和天际线
    a.raw(f'<g class="l1" opacity=".34"><path fill="{mix(fog, "#34343b", .3)}" d="M-1440 -20h2880v118h-2880z"/><use href="#city_far" transform="translate(240 96) scale(.6)"/></g>')
    a.raw('<g class="l2">' + strip("city_far", 0, 1, **lit(.6, .5)) + "</g>")
    haze(a, "h1", 80, 260, "#8ff0ea", .6 if L else .2)
    # 三、两侧的城楼和灵魂灯笼
    a.raw('<g class="l3">' + strip("city_mid", 0, 1, **lit(.2, 1, c="#1f6672" if L else "#0a2a33")))
    lamps = [(x + d, y) for x, y in LAMPS for d in (-1440, 0, 1440) if abs(x + d) < W]
    soft(a, "gs", "#58ecf6", [(x, y + 10, 70) for x, y in lamps], .8)
    metal = {k: dull(c, .8) for k, c in zip("lmd", ("#59617a", "#495065", "#252c3d"))}
    links = "".join(f"M{x - 1} {q}h2v8h-2z" + (f"M{x - 3} {q + 2}h6v4h-6z" if q % 16 else "") for x, y in lamps for q in range(CHAIN_TOP, y - 4, 8))
    a.raw(f'<path fill="{metal["d"]}" d="{links}"/>')                           # 铁链一直接进洞顶里
    a.raw(f'<path fill="{metal["l"]}" d="' + "".join(f"M{x - 1} {q}h1v8h-1z" for x, y in lamps for q in range(CHAIN_TOP, y - 4, 8)) + '"/>')
    for x, y in lamps:
        a.map(x - 8, y - 4, 2, LANTERN, metal | {"a": "#2ac9cf", "b": "#1aa8b4", "c": "#8ff5f8", "w": "#f4feff"})
    a.raw("</g>")
    haze(a, "h2", 170, 290, "#6fe2e2", .42 if L else .16)
    a.raw(f'<rect class="gate" x="-176" y="96" width="352" height="224" fill="{glow}" opacity=".2"/>')
    # 四、主层：传送门框架、幽匿地面、监守者
    a.raw('<g class="l4">' + strip("city_main", 0, 2, **lit(0)))
    fires = [(x * 32 + 16 - 720 + d, CITY_FLOOR[x] * 32) for x in FIRES for d in (-1440, 0, 1440) if abs(x * 32 + 16 - 720 + d) < 1300]      # 宽窗口两侧地形会重复，火也跟着重复
    soft(a, "gf", "#5ef2fb", [(x, y - 22, 84) for x, y in fires], .62)
    for i, (x, y) in enumerate(fires):
        a.raw(f'<g transform="translate({x} {y + 2})">{cast.show("fire", i * .3)}</g>')
    for x, t, d in SCULK:
        a.raw(f'<g transform="translate({x} 258)">{cast.show(t, d)}</g>')
    wax = {k: dull(c) for k, c in {"a": "#fff7d5", "b": "#fadaa3", "c": "#e6b98d", "k": "#212035"}.items()}
    for x, n in CANDLES:                                                        # 一簇米白色的蜡烛，高低不一
        y = 256
        soft(a, f"gc{n}{abs(x)}", "#ffd890", [(x + 10, y - 16, 40)], .6)
        for i, h in (((0, 5), (7, 8), (14, 4)), ((0, 7), (7, 4)))[n]:
            a.map(x + i, y + 2 - 2 * h, 2, ["ab"] + ["bc"] * (h - 1), wax).r(x + i + 1, y - 2 * h, 2, 2, wax["k"])
            a.raw(f'<g class="cf{i // 7 % 2}">').map(x + i, y - 8 - 2 * h, 2, [" y ", "yw ", "oy "], {"w": "#fffbe0", "y": "#ffd54a", "o": "#ff9a2a"}).raw("</g>")
    a.raw(cast.walk("warden", 342, 258, 3)).raw(cast.walk("warden", 850, 258, 17)).raw("</g>")
    for i in range(3):
        g = "".join(f'<rect x="{r.randrange(-W // 4, W // 4) * 4}" y="{r.randrange(80, 90) * 4}" width="{s}" height="4"/>' for s in (4, 4, 8, 4) * 6)
        a.raw(f'<g class="m{i}" fill="{(glow, core, "#4fe3f2")[i]}">{g}</g>')
    a.raw(motes(8, 60, 50, 330, "#9ffbff", (2, 3, 4), 2).replace('class="m', 'class="p'))
    # 五、最前面的画框
    near = edge("city_nl", 0, -50, -14, 4, "l5", **lit(0, .8, dark="#04141a")) + edge("city_nr", 1, -210, -14, 4, "l5", **lit(0, .8, dark="#04141a"))
    css = ("@keyframes w{50%{opacity:.25}}" + "".join(f".m{i}{{animation:w {s}s steps(4) infinite}}" for i, s in enumerate((4, 6.4, 9.6)))
           + drift("l1", 3, k=4) + drift("l2", 6, k=4) + drift("l3", 11) + drift("l4", 20) + drift("l5", 34)
           + "@keyframes fl{50%{transform:translateY(-2px)}}.cf0{animation:fl 1.2s step-end infinite}.cf1{animation:fl .8s step-end infinite}"
           "@keyframes up{to{transform:translateY(-60px);opacity:0}}.p0{animation:up 12s steps(60) infinite}.p1{animation:up 16s steps(80) infinite}"
           "@keyframes gt{50%{opacity:.08}}.gate{animation:gt 8s steps(10) infinite}" + "".join(cast.css))
    return sky, css, "<defs>" + "".join(cast.defs) + "</defs>" + str(a), near


SCENES = {"nether": nether, "end": end, "dripstone": dripstone, "city": city}


def draw(name, mode):
    sky, css, art, near = (*SCENES[name](mode), "")[:4]
    stops = "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in zip((0, .24, .5, 1), sky.split()))
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="100%" height="100%" shape-rendering="crispEdges"><defs>'
            f'<linearGradient id="s" x2="0" y2="1">{stops}</linearGradient><style>{css}@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style></defs>'
            f'<rect width="100%" height="100%" fill="url(#s)"/><svg x="50%" overflow="visible">{art}</svg>{near}'
            + floor(mode) + "</svg>")


def tint(sky, opacity):
    """对话页：只在顶部留一点场景的颜色，不放图案。"""
    stops = "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in zip((0, .26, .5, 1), sky))
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="100%" height="100%"><defs>'
            f'<linearGradient id="s" x2="0" y2="1">{stops}</linearGradient><linearGradient id="f" x2="0" y2="1"><stop stop-color="#fff"/>'
            '<stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient><mask id="m"><rect width="100%" height="140" fill="url(#f)"/></mask></defs>'
            f'<rect width="100%" height="140" fill="url(#s)" mask="url(#m)" opacity="{opacity:.2f}"/></svg>')
