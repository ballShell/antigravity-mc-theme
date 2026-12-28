"""会动的生物和物件。每个动作先逐帧画成一条“胶片”，播放时一次走一帧。

动作和外观参考 minecraft.wiki 的描述，图形全部为程序绘制的原创像素画：羊会低头吃草；铁傀儡在村里巡逻，会举着虞美人；
蝙蝠乱飞，歇着时倒挂；发光鱿鱼张开触手再并拢，一冲一滑地游；监守者平静时心跳每分钟 30 下，走一段会停下来嗅探。
"""
import math

import terrain
from pixels import Art, fill, keyframes, line

TAU = 2 * math.pi


class Cast:
    """收集一个场景里的胶片、样式和关键帧。t 为起始时刻：定时重画的场景传当前时间，动作就能接上。

    省电的关键：所有动作都踩在同一个 0.1 秒的节拍上，画面每次更新能一起重画。周期、延迟都要是 0.1 的整数倍。
    """

    def __init__(self, t=0.0):
        self.t, self.css, self.defs, self.size = t, [], [], {}

    def at(self, delay, period):
        return f'style="animation-delay:-{(self.t + delay) % period:.2f}s"'

    def strip(self, name, frames, u, tone, sec):
        w, h = len(frames[0][0]) * u, len(frames[0]) * u
        tone = dict(tone)
        own = {k: None for k, c in tone.items() if c is None or c[0] == "+"}
        if own:                                                                 # 有的颜色由每只自己定（羊毛），这部分用矢量；加号开头的是叠在上面的半透明明暗
            a, base = Art(), str.maketrans({k: "\1" for k in own})
            for i, rows in enumerate(frames):
                a.sprite(i * w, 0, u, [r.translate(base) for r in rows], {"\1": None})
            a.raw(terrain.sheet(frames, u, {k: c.lstrip("+") for k, c in tone.items() if c}))
        else:
            a = terrain.sheet(frames, u, tone)
        self.defs.append(f'<g id="{name}">{a}</g>')
        self.css.append(f"@keyframes {name}{{to{{transform:translateX({-len(frames) * w}px)}}}}.{name}{{animation:{name} {sec:g}s steps({len(frames)}) infinite}}")
        self.size[name] = (w, h, sec)

    def show(self, name, delay=0.0, top=False):
        """底边中点对齐原点；top 为真时顶边中点对齐（倒挂用）。"""
        w, h, sec = self.size[name]
        return (f'<svg x="{-w // 2}" y="{0 if top else -h}" width="{w}" height="{h}"><g class="{name}" {self.at(delay, sec)}><use href="#{name}"/></g></svg>')

    def path(self, name, period, n, fn, tick):
        """沿闭合曲线移动。"""
        self.css.append(keyframes(name, n, fn) + f".{name}{{animation:{name} {period}s steps({round(period / n / tick)}) infinite}}")
        self.size[name] = (0, 0, period)

    def along(self, name, inner, delay=0.0):
        return f'<g class="{name}" {self.at(delay, self.size[name][2])}>{inner}</g>'

    def walker(self, name, period, dist, tick=.1):
        """走过去、停一会儿、走回来、再停一会儿，各占四分之一。需要先有 name+w（走）和 name+i（停）两条胶片。"""
        self.css.append(
            f"@keyframes {name}M{{0%{{transform:none}}25%,50%{{transform:translateX({dist}px)}}75%,100%{{transform:none}}}}"
            f"@keyframes {name}F{{0%{{transform:none}}50%,100%{{transform:scaleX(-1)}}}}"
            f"@keyframes {name}W{{0%{{opacity:1}}25%{{opacity:0}}50%{{opacity:1}}75%,100%{{opacity:0}}}}"
            f"@keyframes {name}I{{0%{{opacity:0}}25%{{opacity:1}}50%{{opacity:0}}75%,100%{{opacity:1}}}}.{name}I{{opacity:0}}"
            f".{name}M{{animation:{name}M {period}s steps({round(period / 4 / tick)}) infinite}}"
            + "".join(f".{name}{k}{{animation:{name}{k} {period}s step-end infinite}}" for k in "FWI"))
        self.size[name] = (dist, 0, period)

    def walk(self, name, x, y, delay=0.0, color=None, extra=""):
        s = self.at(delay, self.size[name][2])
        return (f'<g transform="translate({x} {y})"{f" fill={chr(34)}{color}{chr(34)}" if color else ""}><g class="{name}M" {s}><g class="{name}F" {s}>'
                f'<g class="{name}W" {s}>{self.show(name + "w", delay)}</g><g class="{name}I" {s}>{self.show(name + "i", delay)}</g>{extra}</g></g></g>')


class Grid(list):
    """画布。ox、oy 是四周留的空白，动作幅度大时不会画出框。"""
    ox = oy = 0


def grid(w, h, ox=0, oy=0):
    g = Grid([" "] * (w + 2 * ox) for _ in range(h + oy))
    g.ox, g.oy = ox, oy
    return g


def box(g, x, y, w, h, k):
    x, y = x + g.ox, y + g.oy
    for j in range(max(0, round(y)), min(len(g), round(y) + h)):
        for i in range(max(0, round(x)), min(len(g[0]), round(x) + w)):
            g[j][i] = k


def dots(g, pts, k):
    for x, y in pts:
        box(g, x, y, 1, 1, k)


def rows(g):
    return ["".join(r) for r in g]


def limb(g, x, y, w, n, swing, k):
    """从 (x, y) 往下垂的一条手臂，越往下摆得越开。"""
    for d in range(n):
        box(g, x + swing * (d / n) ** 1.1, y + d, w, 1, k)


def turned(g, px, py, ang, w, n, paint, ax=None):
    """绕支点转动的一节肢体：从 (px, py) 往下长 n、宽 w，ang 为正时下端往右摆。paint(列, 行) 返回颜色。"""
    ax, s, c, m = w / 2 if ax is None else ax, math.sin(ang), math.cos(ang), w + n + 1
    for y in range(math.floor(py) - w, math.ceil(py) + n + 2):
        for x in range(math.floor(px) - m, math.ceil(px) + m):
            u, v = x + .5 - px, y + .5 - py
            d, q = u * s + v * c, u * c - v * s + ax
            if 0 <= d < n and 0 <= q < w:
                k = paint(int(q), int(d))
                if k:
                    box(g, x, y, 1, 1, k)


def saw(t):
    """原版铁傀儡用的三角波：匀速来回，走起来才显得又硬又沉。t 走 1 为一圈，值在 -1 到 1。"""
    t = (t + .25) % 1
    return 4 * t - 1 if t < .5 else 3 - 4 * t


# ---------- 主世界 ----------
# 羊头：w 羊毛（h、s 为毛的明暗），f、F 脸，K、W 眼睛，p 耳朵，m 鼻子。抬头和低头各一张
S_HEAD = """
.hhhwwwww
hhwwwwwws
wwwwwFfff
wwswpfKWf
wwwwppfff
wwwwffffm
swwFffffm
.ssFFfff.""".split()
S_DOWN = """
..hhwww..
.hhwwwwww
hwwwwwwws
wwwwspFff
swwwppfff
.swwffKWf
..sFfffff
...Ffffmm
....Ffmm.""".split()


def sheep(t=0.0, moving=True, down=0.0, chew=0):
    """朝右的羊，比例照原版：四条腿一前一后摆，腿的上半截裹着羊毛。t 为步子走到第几分之几圈，down 为低头程度。"""
    g = grid(33, 25)
    swing = .3 * math.sin(TAU * t) if moving else 0

    def leg(far):
        wool, skin = ("S", "D") if far else ("s", "f")
        return lambda x, y: ("S" if far or x == 0 else "w" if y < 5 else "s") if y < 6 else "H" if y > 9 else "D" if x == 0 or far else "F" if (x + y) % 5 == 0 else skin

    for x, a, far in ((19.5, -swing, 1), (7.5, swing, 1), (18.5, swing, 0), (6.5, -swing, 0)):
        turned(g, x, 12.8, a, 4 if far else 5, 12, leg(far), 2.2)
    for y in range(10):                                                        # 蓬松的羊毛身子
        for x in range(20):
            if (x in (0, 19)) and y in (0, 9):
                continue
            q = (x // 3 * 7 + y // 2 * 5 + x // 3 * (y // 2)) % 11
            box(g, 3 + x, 5 + y, 1, 1, "S" if y == 9 else "s" if y > 7 or x == 0 or q in (3, 7) else "h" if y == 0 or q == 5 and y < 6 else "w")
    art = S_DOWN if down > .55 else S_HEAD
    hx, hy = 20 + round(down), 2 + round(12 * down) - chew
    for y, row in enumerate(art):
        for x, k in enumerate(row):
            if k != ".":
                box(g, hx + x, hy + y, 1, 1, k)
    return rows(g)


def sheep_walk(n=15):
    return [sheep(i / n) for i in range(n)]


def sheep_graze(n=60):
    """停下来吃草：低头，一口一口地嚼，再抬起头看看。"""
    out = []
    for i in range(n):
        d = max(0, min(1, (i - 6) / 6, (50 - i) / 6))
        d = d * d * (3 - 2 * d)
        out.append(sheep(0, False, d, 1 if d == 1 and i // 3 % 2 else 0))
    return out


G_HEAD = """
lllllllll
qllsslllb
qbllbbssb
qpbbbllbp
DDDDDDDDD
qbkkbnnkk
qpkrbnNkr
qbbpbnNpb
qpbbbnNbb
qdbpbnNbd
qqdbbNNdd""".split()
G_DIM = {"l": "b", "b": "q", "s": "S", "p": "d", "d": "D", "v": "V", "y": "Y"}


def stone(x, y, seed):
    """铁块的纹理：一道道长短不一的横纹，米灰、蓝灰、浅褐交错。"""
    q = (x + (y * 5 + seed * 3) % 7) // 4
    return "bslbpsbbl"[(q * 4 + y * 2 + seed) % 9]


def vine(x, y, mid, seed):
    """爬在身上的藤蔓，隔一段开一朵小黄花。"""
    c = mid + round(1.3 * math.sin(y * .52 + seed))
    if x == c:
        return "y" if y % 8 == seed % 8 else "v"
    return "V" if x == c + 1 and y % 3 != 1 or x == c - 1 and y % 5 == 2 else None


def golem(t=0.0, moving=True, offer=0.0, look=0):
    """铁傀儡，朝右侧身。t 为步子走到第几分之几圈；offer 为举起虞美人的程度。"""
    g = grid(80, 48, 0, 1)
    s = saw(t) if moving else 0
    roll = saw(t + .22) if moving else 0
    lean = lambda y: 40 + 3.4 * roll * (46 - y) / 46                           # 走路时整个身子左右摇，越高晃得越多
    dy = round(.6 * abs(s))
    dim = lambda f: lambda x, y: G_DIM.get(f(x, y), f(x, y))

    def arm(seed, leafy):
        return lambda x, y: ("d" if y in (0, 30) else "D" if y > 30 else None) or (vine(x, y, 2, seed) if leafy else None) or ("q" if x == 0 else stone(x, y, seed))

    def leg(seed, leafy):
        return lambda x, y: "D" if y > 15 else "d" if y > 14 else (vine(x, y, 3, seed) if leafy and y > 1 else None) or ("q" if x == 0 else stone(x, y, seed))

    a = offer * 1.02
    if offer:                                                                 # 手臂斜着举起，手里一朵虞美人
        n = round(32 - 7 * offer)
        fx, fy = lean(12) + 10.5 + (n + 1) * math.sin(a), 13 + dy + (n + 1) * math.cos(a)
        if offer > .3:
            box(g, fx, fy - 7, 1, 7, "v"), box(g, fx - 1, fy - 5, 1, 1, "v")
            box(g, fx - 1, fy - 10, 3, 3, "f"), box(g, fx, fy - 9, 1, 1, "k")
        turned(g, lean(12) + 9, 13.5 + dy, a, 5, n + 1, dim(arm(5, False)))
    else:
        turned(g, lean(12) + 11.5, 11 + dy, .05 + .24 * s, 5, 32, dim(arm(5, False)))
    for x, d, far in ((4.5, -s, True), (-4.5, s, False)):
        up = 1.4 * max(0, 1 - abs(d)) if moving and (saw(t + .25) > 0) == (x < 0) else 0
        turned(g, lean(28) + x, 30 - up, .235 * d, 7, 17, dim(leg(3, False)) if far else leg(6, True))
    for y in range(6):                                                        # 腰
        for x in range(11):
            box(g, round(lean(24 + y) - 5) + x, 24 + y + dy, 1, 1, "D" if x == 0 else "d" if y == 0 or x == 1 else vine(x, y, 4, 2) or stone(x, y, 4))
    for y in range(14):                                                       # 躯干：又宽又厚，下沿和角上发褐
        for x in range(21):
            k = "D" if y == 13 and (x < 5 or x > 17) else "d" if y > 11 or x == 20 or y == 0 and x % 5 == 1 else (vine(x, y, 15, 4) if y > 1 else None) or stone(x, y, 1)
            box(g, round(lean(11 + y) - 10) + x, 11 + y + dy, 1, 1, G_DIM.get(k, k) if x < 3 else k)
    hx = round(lean(6)) - 3 + look
    for y, row in enumerate(G_HEAD):
        for x, k in enumerate(row):
            box(g, hx + x, 1 + y + dy, 1, 1, k)
    box(g, hx + 5, 12 + dy, 2, 1, "N")                                        # 鼻子垂到胸前
    turned(g, lean(12) - 11.5, 11 + dy, .05 - .24 * s, 5, 32, arm(11, True))
    return rows(g)


def golem_walk(n=24):
    return [golem(i / n) for i in range(n)]


def golem_idle(n=72):
    """停下来：左右看看，然后慢慢举起一朵虞美人，过一会儿再放下。"""
    ease = lambda q: (lambda v: v * v * (3 - 2 * v))(min(1, max(0, q)))
    return [golem(0, False, ease((i - 18) / 10) * ease((62 - i) / 10) * (1 + .03 * math.sin(i * .5)), 1 if 5 < i < 14 or 30 < i < 50 else 0) for i in range(n)]


C_FACE = "........ ........ .kk..kk. .kk..kk. ...kk... ..kkkk.. ..kkkk.. ..k..k..".split()


def camo(x, y, seed):
    """苦力怕身上深浅不一的绿斑。"""
    q = (x * 7 + y * 13 + x * y * 3 + seed * 5 + (x * x + y * 2) % 7) % 23
    return "aaaaaaabbbbbccccddeffac"[q]


def creeper(t=0.0, moving=True, look=0):
    """苦力怕，微微侧身：方头、长身子、四只短脚。look 为转头的幅度。"""
    g, s = grid(18, 27), saw(t) if moving else 0
    dark = {"a": "c", "b": "a", "c": "f", "d": "a", "e": "c", "f": "F", "F": "F"}

    def foot(x, y0, shift, up, far):
        for y in range(6):
            for i in range(4):
                k = camo(i + x, y, 9)
                box(g, x + i + round(shift), y0 + y - up, 1, 1, "k" if y == 5 and i % 2 == 0 else "F" if y == 5 else dark[k] if far else k)

    foot(2, 21, -1.4 * s, 1 if moving and s > .35 else 0, True)
    foot(6, 21, 1.4 * s, 1 if moving and s < -.35 else 0, True)
    for y in range(12):                                                        # 身子
        for x in range(10):
            k = camo(x + 3, y + 4, 2)
            box(g, 4 + x, 9 + y, 1, 1, dark[dark[k]] if x < 2 and y == 0 else dark[k] if x < 2 or y == 0 else k)
    foot(5, 21, 1.4 * s, 1 if moving and s < -.35 else 0, False)
    foot(9, 21, -1.4 * s, 1 if moving and s > .35 else 0, False)
    side = 4 - look                                                            # 转头时露出的侧面变宽或变窄
    for y in range(8):
        for x in range(side + 8):
            k = camo(x + 1, y, 5)
            f = C_FACE[y][x - side] if x >= side else "."
            box(g, 2 + look + x, 1 + y, 1, 1, "k" if f == "k" else dark[k] if x < side else k)
    return rows(g)


def creeper_walk(n=8):
    return [creeper(i / n) for i in range(n)]


def creeper_look(n=40):
    """站住时左右张望。"""
    return [creeper(0, False, 1 if 6 <= i < 16 else -1 if 22 <= i < 33 else 0) for i in range(n)]


PARROT = """
........bbb....
.......bbkb....
.......bbbyY...
......bbbb.Y...
tt..bbbbbb.....
.tTbbbBBb......
...TTBBb.......""".split()


def parrot(i, n=6):
    """鹦鹉：短圆的身子、弯嘴、长尾羽，翅膀上下扑扇。"""
    g, lift = grid(17, 17), (0, -1, -1, 0, 1, 1)[i % n]
    for y, row in enumerate(PARROT):
        for x, k in enumerate(row):
            if k != ".":
                box(g, 1 + x, 6 + y + lift, 1, 1, k)
    tip = (-6, -5, -1, 4, 5, -1)[i % n]                                        # 翅尖的高低
    for d in range(7):
        x, y = 8 - d * .75, 10 + lift + tip * (d / 6) ** .9
        for j in range(4 if d < 5 else 2):
            box(g, x, y + (j if tip < 0 else -j) * .8, 1, 1, "w" if j < 2 else "W")
    return rows(g)


def cycle(fn, n):
    return [fn(TAU * i / n) for i in range(n)]


def bird(i):
    g = grid(13, 9)
    tip = (-4, -2, 1, 3, 1, -2)[i]
    for d in range(1, 7):
        y = 4 + round(tip * (d / 6) ** .8 - (1 if d < 4 and tip < 0 else 0))
        for x in (6 - d, 6 + d):
            g[max(0, min(8, y))][x] = "b"
    box(g, 6, 3, 1, 3, "b")
    return rows(g)


# ---------- 溶洞 ----------
# 蝙蝠的头：一对大耳朵，内侧是紫色；h 亮毛，p 紫，k 眼睛，e 眼角的反光
B_HEAD = """
bb.....bb
bpb...bpb
bppb.bppb
bppb.bppb
bbpbbbpbb
.bhhhhhb.
.ekpppke.
.bkpppkb.
..bhhhb..""".split()


def bat_wing(g, cx, y, s, root, tip, reach=1.0):
    """一侧翅膀：两节，边缘是一格一格的阶梯。root、tip 为两节抬起的角度，reach 为伸展程度。"""
    px, py, k = cx + s * 2.5, y, 0
    for seg, n, a in ((0, 6, root), (1, 7, tip)):
        for d in range(n):
            x, q = px + s * d * math.cos(a) * reach, py - d * math.sin(a)
            h = (7, 7, 8, 7, 7, 6)[d] if seg == 0 else (6, 7, 6, 5, 5, 3, 2)[d]
            box(g, x, q, 1, h, "w")
            box(g, x, q, 1, 2, "h" if (d + seg) % 3 == 0 else "b")            # 翼骨
            box(g, x, q + h - 1, 1, 1, "B")
            if (d + 2 * seg) % 4 == 2:
                box(g, x, q + 2, 1, h - 3, "B")                               # 膜上的褶
        px, py = px + s * n * math.cos(a) * reach, py - n * math.sin(a)


BAT_BEAT = ((1.0, .75, .8), (.45, .5, 1), (-.25, .1, 1), (-.85, -.75, .95), (-.7, -1.25, .75), (.25, -.7, .7))    # 上举、下扇、扇到底、收着抬回


def bat(i, n=6):
    """飞行：下扇时翅膀张开，抬起时收拢，身体跟着一起一伏。"""
    root, tip, reach = BAT_BEAT[i % n]
    g, y = grid(35, 32), 12 + (1, 0, -1, -2, -1, 1)[i % n]
    for s in (-1, 1):
        bat_wing(g, 17 if s > 0 else 17, y + 3, s, root, tip, reach)
    box(g, 15, y + 2, 5, 7, "b")
    box(g, 16, y + 4, 3, 4, "h")
    for x in (15, 18):                                                        # 脚
        box(g, x, y + 9, 2, 1 + (i % n in (3, 4)), "B")
    for j, row in enumerate(B_HEAD):
        for x, k in enumerate(row):
            if k != ".":
                box(g, 13 + x, y - 6 + j, 1, 1, k)
    return rows(g)


def bat_hang(n=60):
    """倒挂着睡：翅膀像斗篷一样裹住身子，耳朵朝下。偶尔睁眼、抖耳朵、紧一紧翅膀。"""
    out = []
    for i in range(n):
        g, wake = grid(17, 24), 34 <= i < 52
        j = (0, 1, 0, -1, 0, 1, 0)[i - 38] if 38 <= i < 45 else 0
        breath = 1 if i % 30 < 14 else 0
        for x in (6, 9):
            box(g, x, 0, 2, 2, "B")
        box(g, 5, 2, 7, 3, "b")
        for y in range(3, 14):                                                # 裹着的翅膀，中间留一条缝
            half = (3, 3, 4, 4, 4, 4, 4, 4, 4, 3, 3)[y - 3] + (breath if 5 < y < 11 else 0) + (abs(j) if 6 < y < 12 else 0)
            box(g, 8 - half, y, 2 * half + 1, 1, "w")
            box(g, 8 - half, y, 1, 1, "h"), box(g, 8 + half, y, 1, 1, "h")
            box(g, 8 - (y % 3 == 0), y, 1, 1, "B")
            if y % 4 == 1:
                box(g, 8 - half + 2, y, 1, 2, "B"), box(g, 8 + half - 2, y, 1, 2, "B")
        for y, row in enumerate(B_HEAD[::-1]):
            for x, k in enumerate(row):
                if k != ".":
                    twitch = j if y > 5 and (x < 4) == (i % 2 == 0) else 0
                    box(g, 4 + x + twitch, 13 + y, 1, 1, "h" if k in "ke" and not wake else k)
        out.append(rows(g))
    return out


def squid(i, n=24):
    """发光鱿鱼，朝右横着游：触手先慢慢张开，再猛地并拢，把自己往前一推，然后滑行一段。"""
    g, f = grid(46, 42, 0, 2), i / n * 2
    spread = math.sin(f * f * math.pi) * .78 if f < 1 else .05 * math.sin((f - 1) * TAU)
    for y0, k, far in ((13, -.72, 1), (24, .72, 1), (11, -1, 0), (16, -.34, 0), (20, .34, 0), (25, 1, 0)):
        a = k * spread + .04 * math.sin(f * math.pi + y0)
        for d in range(18):
            bend = a * (.55 + .45 * d / 17)                                    # 触手尖比根部滞后一点
            x, y = 27 - d * math.cos(bend), y0 + d * math.sin(bend)
            c = "0" if d < 5 else "1" if d < 9 else "2" if d < 12 else "4" if d < 14 else "6" if d < 16 else "7"
            box(g, x, y, 2, 2, {"1": "0", "2": "1", "4": "2", "6": "4", "7": "6"}.get(c, c) if far else c)
    for y in range(13):                                                        # 身子：四周深青，中间渐亮
        for x in range(17):
            e = min(x, 16 - x, y, 12 - y)
            if e == 0 and (x in (0, 16)) and (y in (0, 12)):
                continue
            q = (x * 5 + y * 3 + x * y) % 13
            box(g, 26 + x, 13 + y, 1, 1, "0" if e == 0 else "1" if e == 1 or e == 2 and q < 5 else "2" if e < 4 or q < 6 else "3")
    for x, y, w, h, k in ((29, 14, 2, 3, "7"), (28, 14, 1, 3, "K"), (33, 19, 2, 2, "6"), (37, 13, 1, 1, "6"), (39, 17, 2, 1, "5"), (35, 15, 1, 1, "5"), (32, 13, 1, 1, "4"), (38, 21, 1, 1, "6")):    # 眼睛和发光的斑点
        box(g, x, y + 2, w, h, k)
    return rows(g)


SQUID_LAP, SQUID_RUN = 57.6, 250                                               # 游一个来回的秒数、单程的距离


def squid_path(t):
    """跟着触手的节奏一冲一滑：并拢的那一下最快。来回各 10 次，两头各停 2 次。"""
    beat = t * 24
    side = 0 if beat < 12 else 1
    k = min(10, beat - 12 * side)
    f = k % 1
    go = (math.floor(k) + (0 if f < .4 else 1 - (1 - (f - .4) / .6) ** 2.2)) / 10
    return SQUID_RUN * (min(1, go) if not side else 1 - min(1, go)), 5 * math.sin(TAU * 3 * t)


CART = """
......DDDDDDDDDDDD......
......DaabaaaabaaD......
......DbaaallaabaD......
......DDDDDlLDDDDD......
......DabaaLLaabaD......
......DaaabaabaaaD......
......DbaabaaaabaD......
MMMMMMMMMMMMMMMMMMMMMMMM
MmmmmmmmmmmmmmmmmmmmmmmN
MmomomomomomomomomomommN
MmmmmmmnmmmmmmmmmnmmmmmN
MmmomomomomomomomomomomN
MmmmmnmmmmmmmmnmmmmmmmmN
MmomomomomomomomomomommN
MnmmmmmmmnnmmmmmmmmnmmmN
NkkkkmmNNNNNNNNNNmmkkkkN
.kkkk..............kkkk.""".split()


def minecart(i):
    """运输矿车：灰铁皮的车斗，侧面满是小凹点，里面放着箱子。压过铁轨接缝时颠一下。"""
    g, up = grid(24, 20), 1 if i in (2, 7) else 0
    for y, row in enumerate(CART):
        for x, k in enumerate(row):
            if k != ".":
                box(g, x, 3 + y - (up if y < 14 else 0) - (1 if y < 7 and i == 3 else 0), 1, 1, k)
    return rows(g)


# ---------- 远古城市 ----------
BEAT = "3210321"          # 一次心跳：咚、嗒
# 监守者的零件。没有眼睛，只有一道向下弯的嘴；头顶长着幽匿，两侧是带分叉的卷须
W_HEAD = """
cCccScccCccPccccCcc
ucPccuCcccucccSccPc
BucuuccuucccuucucuC
BBuBuuBuubuuBuubuub
BBBBubbubbbubbbubbb
BBBBbbAbbbbbbbbbAbb
BBBBbbbbbullluubbbb
BBBBbbbuulllllluubb
BBBBbbulmmmmmmmlubb
BBBBbulmmmmmmmmmlub
BBBBbummmmbbbmmmmub
BBBBblmmbbbbAbbmmlb
BBBBbmmbbbbbbbbbmmb
BBBBbbbuullulllubbb
BBBBbbAbbubbuubbbbb
BBBBbbbbbbbbbbbbbAb
BBBBBbbbbAbbbbbbbbb
BBBBBBBbBBbBBBbBBbB""".split()
W_HORN = """
......t..T.
.....T.tt..
......dttt.
.......ntTt
......n.ttt
..n..nttttd
.nn.ntttt.T
nnnnedte..T
nneT..d....
nn.....T...
.......T...""".split()
W_LEG = "bbbbbbbb bbbAbbbb bbbbbbbb bAbbbbBb bbbbbbbb bbbbbAbb bbbbbbbb ubbbubbu ubBuuBbu guBguBug ggBggBgg rqBrrBqr RrBRRBrR".split()
W_RIBS = ((4, "gqrRRR", ".gqrrR"), (8, "gqRRRr", "ugqrRr"), (12, "gqrRRR", "ugqrrR"), (16, ".gqrRr", "..gqqr"))
W_SOULS = ((12, 5, 2), (11, 6, 3), (12, 6, 3), (12, 7, 2), (13, 8, 1), (11, 9, 1), (15, 4, 1), (14, 6, 1), (15, 8, 1), (12, 11, 1), (14, 11, 2), (15, 12, 2), (14, 13, 3), (15, 14, 1), (14, 15, 2), (12, 14, 1), (12, 16, 1), (15, 17, 1))
W_BONE = ((6, 13, 3, 4), (3, 16, 4, 3), (2, 18, 3, 4), (2, 15, 5, 3), (3, 17, 3, 5), (2, 19, 3, 3), (2, 18, 4, 4), (4, 15, 4, 3), (3, 17, 3, 4), (2, 14, 4, 4), (5, 12, 3, 4))


def warden_arm(g, x, y, swing, lean, far=False, n=30):
    """又宽又长的手臂：上半截是骨白色，参差地过渡到灰蓝、深青，再到近黑。"""
    dim = {"R": "r", "r": "q", "q": "g", "A": "b", "b": "B"} if far else {}
    for c in range(8 if far else 11):
        b0, b1, g1, u1 = W_BONE[c]
        for d in range(n):
            q = (c * 7 + d * 5 + c * d) % 11
            k = ("A" if q == 3 else "b") if d < b0 or d >= b1 + g1 + u1 else "u" if d >= b1 + g1 else "g" if d >= b1 else \
                "q" if d >= b1 - 2 or c in (0, 10) else "r" if (c in (3, 7)) != (q < 3) else "R"
            if d >= n - 1 - (c * 5 % 3 == 1):
                k = "c" if q < 3 else "u"
            box(g, x + c + lean(y + d) + round(swing * (d / n) ** 1.1), y + d, 1, 1, dim.get(k, k))


def warden(i, moving=True, n=20):
    """监守者，朝右侧身。每 0.1 秒一帧；胸口每 2 秒跳一次，也就是每分钟 30 下。"""
    g, p = grid(56, 57, 0, 4), TAU * i / n
    s = math.sin(p) if moving else 0
    sniff = 0 if moving else math.sin(math.pi * min(1, max(0, (i - 6) / 26))) ** .7          # 停下来时抬头左右嗅
    dy = round(abs(math.cos(p)) if moving else 0)
    lean = lambda y: round(1.8 * s * max(0, 46 - y) / 46)                      # 走路时上身左右摇晃，越高晃得越多

    def stamp(art, x, y, bend=lambda c: 0):
        for j, row in enumerate(art):
            for c, k in enumerate(row):
                if k != ".":
                    box(g, x + c + lean(y + j), y + j + bend(c), 1, 1, k)

    warden_arm(g, 38, 22 + dy - (s > .5), 2.6 * s, lean, far=True)            # 摆到前面的手臂略微抬起
    for x, d in ((29, -s), (18, s)):
        up = 2 if moving and math.cos(p) * (1 if x == 18 else -1) > .45 else 0
        for j, row in enumerate(W_LEG):
            for c, k in enumerate(row):
                box(g, x + c + round(3.6 * d * j / 12), 44 + j - up, 1, 1, "B" if x == 29 and k == "b" else k)
    for y in range(25):                                                        # 躯干
        for x in range(22):
            q = (x * 5 + y * 7 + x * y) % 23
            box(g, 17 + x + lean(21 + y), 21 + y + dy, 1, 1, "B" if x < 4 or 10 < x < 16 and 3 < y < 19 else "A" if q == 4 else "u" if y > 22 and q < 7 else "b")
    for y, *pair in W_RIBS:
        for j, row in enumerate(pair):
            stamp([row], 22, 21 + y + j + dy)
            stamp([row[::-1]], 33, 21 + y + j + dy)
    beat = int(BEAT[i % 20]) if i % 20 < len(BEAT) else 0
    for x, y, v in W_SOULS:
        box(g, 17 + x + lean(21 + y), 21 + y + dy, 1, 1, str(max(0, min(3, v + beat - 2))))
    hx, hy = 18 + round(1.6 * sniff * math.sin(i * .8)), 5 + dy - round(2 * sniff)
    box(g, 21 + lean(20), 19 + dy, 15, 4, "B")
    w = 1.4 * math.sin(p * 2) if moving else 1.8 * math.sin(i * 1.5) * sniff                  # 触须，嗅探时抖得更快
    stamp(W_HORN, hx + 19, hy - 2, lambda c: round(w * c / 10))
    stamp([r[::-1] for r in W_HORN], hx - 11, hy - 2, lambda c: round(-w * (10 - c) / 10))
    stamp(W_HEAD, hx, hy)
    warden_arm(g, 7, 22 + dy - (s < -.5), -3.4 * s, lean)
    return rows(g)


SHRIEK = """
.wwh........hww.
.wWg........gWw.
..wWg......gWw..
..wWg......gWw..
..WWg......gWW..
..Whg......ghW..
..Whg......ghW..
.wWhgbbbbbbghWw.
wWWhsbbwwbbshWWw
gsscbbwddwbbcssg
cccTcbwddwbcccTc
ccbccbgwwgbccbcc
bcdbbcsggscbbdbc
bddcbddssddbTddb
ddbdddddddddbddd
ddddbddddddddbdd""".split()


def shrieker(i, n=8):
    """幽匿尖啸体：四角是骨白色的弯角，中间的洞口有灵魂在打转。"""
    g = grid(16, 16)
    for y, row in enumerate(SHRIEK):
        for x, k in enumerate(row):
            if k != ".":
                box(g, x, y, 1, 1, k)
    for q in range(3):                                                         # 洞口上方的灵魂
        a = TAU * (i / n + q / 3)
        box(g, round(7 + 2.4 * math.cos(a)), 5 + (math.sin(a) > 0), 2, 1, "T" if q else "S")
    return rows(g)


def sensor(i, n=12):
    """幽匿感测体：半格高的幽匿底座，四角的触须像火苗一样轻轻摆。"""
    g = grid(18, 16)
    for y in range(8):
        for x in range(16):
            q = (x * 7 + y * 11 + x * y) % 17
            box(g, 1 + x, 8 + y, 1, 1, "T" if (x, y) in ((3, 2), (10, 5), (13, 1), (6, 6)) else "c" if y < 2 + (q % 3 == 0) else "e" if y < 4 and q < 9 else "d" if q < 11 else "b")
    for x0, ph, far in ((4.2, 1.2, 1), (12.2, 2.9, 1), (3.5, 0, 0), (11.5, 1.9, 0)):
        for d in range(8 if not far else 7):
            w = (5, 4, 4, 3, 3, 2, 2, 1)[d]
            x = x0 + 1.5 * math.sin(TAU * i / n + ph - d * .55) * (d / 7)
            box(g, 1 + x - w / 2 + .5, 7 - d, w, 1, ("u" if d < 2 else "e") if far else "v" if d == 0 else "u" if d == 1 else "e")
    return rows(g)


def flame(i, n=16, w=16, h=22):
    """灵魂火：几条火舌此起彼伏，外沿深青，往里变亮，根部发白。"""
    g, f = grid(w, h), TAU * i / n
    tongues = ((2.5, 13, 0), (6, 21, 2.1), (10, 17, 4.0), (13.5, 13, 5.3))      # 每条火舌的位置、高度、起伏的先后
    for x in range(w):
        for y in range(h):
            up, heat = h - y, -9.0
            for x0, tall, ph in tongues:
                t = tall * (.82 + .2 * math.sin(f + ph) + .08 * math.sin(2 * f + ph * 2))
                sway = 1.5 * math.sin(f + ph + up * .32) * up / 14
                heat = max(heat, (t - up) - 1.5 * abs(x + .5 - x0 - sway) ** 1.5 * (1 + up / 22) + min(3, max(0, 7 - up)))
            if heat > 0:
                g[y][x] = "a" if heat < 2.4 else "b" if heat < 6 else "c" if heat < 11.5 else "d"
    return rows(g)
