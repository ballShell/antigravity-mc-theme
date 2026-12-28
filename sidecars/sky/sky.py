"""主世界：按北京时间画天空、远山和村庄。云的飘动、星星的闪烁由图里的 CSS 动画完成；
动画起点按绝对时间计算，每次更新后会接着原来的位置继续。
"""
import functools
import math
import random
from datetime import datetime, timedelta, timezone

import mobs
import terrain
from pixels import W, Art, mix

BEIJING, LAT, LON = timezone(timedelta(hours=8)), 39.90, 116.40
SPAN = 2880         # 云层图案宽度，超过常见窗口宽度，首尾相接循环

# 太阳高度角 -> 天空四个色标、近云、近云底面、远云
PALETTE = {
    "light": [
        (-14, "#141d48 #2f3f7c #6f80bd #a9b5df #8f9bcb #6a76ac #5463a0"),
        (-7,  "#2c3a80 #636db6 #b3a4d6 #d9cbe6 #a9a8d8 #8387c0 #7f86c4"),
        (-1,  "#4560b4 #b088c6 #f9b48c #fbd0b0 #f7c3bc #c98fae #cf9cbc"),
        (6,   "#5792de #a6c9ee #fbdcac #fce8cc #fff4e6 #eecbb8 #ecdcd8"),
        (15,  "#3f8de4 #7db9f3 #bfe0fb #d6ebfb #ffffff #c9dff5 #b9d8f6"),
    ],
    "dark": [
        (-14, "#070c1e #0f1733 #1b2850 #1a1c21 #2f3c59 #232e47 #1f2a45"),
        (-7,  "#121a3c #27315c #45407a #1b1d23 #3d4a78 #303b62 #2d3864"),
        (-1,  "#1f2d5c #563f62 #96584a #1e1d21 #8b6878 #674f68 #604a68"),
        (6,   "#234074 #41628e #8a7668 #1c1d22 #a18f95 #7b6c7f #5f688a"),
        (15,  "#214e88 #2f5d92 #3f6c98 #1a1c21 #7493bb #5a779d #456a9b"),
    ],
}
# 太阳高度角 -> 暗部底色、主光、雾色
LIGHT = {
    "light": [
        (-14, "#0f1738 #8392c8 #4f60a2"),
        (-7,  "#1b1c44 #a99fce #8584c4"),
        (-1,  "#2e1b36 #ffbb9a #ee9f8c"),
        (6,   "#262633 #ffe6bc #edcda6"),
        (15,  "#16222c #fffaf0 #93c1ee"),
    ],
    "dark": [
        (-14, "#090f22 #4c5884 #18244a"),
        (-7,  "#121430 #6a638f #30376a"),
        (-1,  "#22162a #aa7560 #6e4450"),
        (6,   "#1a202e #b09a7a #5c6272"),
        (15,  "#142230 #aaa692 #35608c"),
    ],
}
# 地形数据，与 tools/terrain/bake.py 共用。HILL 每格 16 像素，MEADOW 每格 32 像素，数值为地面所在的行
HILL = (13, 13, 13, 13, 12, 12, 12, 12, 12, 12, 13, 13, 13, 13, 13, 14, 14, 13, 13, 13, 13, 13, 13, 13, 13, 12, 12, 12, 12, 12, 12, 12, 13, 13, 13, 12, 12, 11, 11, 11, 11, 11, 11, 11, 12, 12, 12, 12, 13, 13,
        13, 13, 13, 13, 13, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 14, 14, 13, 13, 13, 13, 13, 13, 13, 12, 12, 13, 13, 13)
HOUSES = ((17, "plains"), (26, "tall"), (60, "taiga"), (70, "tall"), (4, "plains"))      # 左缘、样式，都是五格宽
BELL, FIELD = 33, (49, 54)                                                    # 村口的钟、麦田
MEADOW = (7, 7, 7, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 9, 9, 9) + (9,) * 11 + (9, 9, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 7, 7, 7)
SUN = {"light": ("#fffbe6", "#fff6c9"), "dark": ("#ffe9b0", "#e8c98a")}
SHAPES = [[(3, 4), (1, 8), (0, 13)], [(7, 3), (3, 8), (0, 15)], [(1, 4), (0, 7)], [(2, 3), (0, 8)], [(5, 6), (1, 12), (0, 17)], [(0, 5)]]
# (形状, x, y)：大小、高度、间距都错开，避免看起来有规律
NEAR = [(1, 180, 44), (3, 760, 14), (4, 1190, 58), (0, 1830, 28), (3, 2290, 70), (2, 2600, 12)]
FAR = [(2, 60, 34), (5, 420, 88), (3, 690, 132), (5, 980, 22), (0, 1130, 64), (5, 1560, 140), (2, 1700, 40), (3, 2130, 102), (5, 2480, 72), (2, 2740, 138)]


def ramp(x, lo, hi):
    return max(0.0, min(1.0, (x - lo) / (hi - lo)))


def lerp(keys, alt):
    keys = [(a, c.split()) for a, c in keys]
    if alt <= keys[0][0]:
        return keys[0][1]
    for (a, c), (b, d) in zip(keys, keys[1:]):
        if alt <= b:
            return [mix(p, q, (alt - a) / (b - a)) for p, q in zip(c, d)]
    return keys[-1][1]


def colors(mode, alt):
    return lerp(PALETTE[mode], alt)


def sun(now):
    """返回太阳高度角、当天日出和日落（北京时间的小时数）。NOAA 近似公式，误差约 1 至 2 分钟。"""
    g = 2 * math.pi / 365 * (now.timetuple().tm_yday - 1 + (now.hour - 12) / 24)
    eq = 229.18 * (.000075 + .001868 * math.cos(g) - .032077 * math.sin(g) - .014615 * math.cos(2 * g) - .040849 * math.sin(2 * g))
    dec = (.006918 - .399912 * math.cos(g) + .070257 * math.sin(g) - .006758 * math.cos(2 * g)
           + .000907 * math.sin(2 * g) - .002697 * math.cos(3 * g) + .00148 * math.sin(3 * g))
    noon = 12 - (eq + 4 * (LON - 120)) / 60
    lat, hour = math.radians(LAT), now.hour + now.minute / 60 + now.second / 3600
    ha = math.radians(15 * (hour - noon))
    alt = math.degrees(math.asin(math.sin(lat) * math.sin(dec) + math.cos(lat) * math.cos(dec) * math.cos(ha)))
    half = math.degrees(math.acos(math.cos(math.radians(90.833)) / (math.cos(lat) * math.cos(dec)) - math.tan(lat) * math.tan(dec))) / 15
    return alt, noon - half, noon + half


def moon_phase(now):
    """0 为新月，0.5 为满月。"""
    return ((now - datetime(2000, 1, 6, 18, 14, tzinfo=timezone.utc)).total_seconds() / 86400 / 29.530588853) % 1


def cloud(shape, x, y, u, near, under):
    top = "".join(f"M{x + a * u} {y + i * u}h{n * u}v{u}h-{n * u}z" for i, (a, n) in enumerate(shape))
    if not under:
        return f'<path d="{top}"/>'
    a, n = shape[-1]
    return f'<path fill="{under}" d="M{x + a * u} {y + len(shape) * u}h{n * u}v8h-{n * u}z"/><path fill="{near}" d="{top}"/>'


def body(kind, frac, opacity, mode, phase):
    """太阳或月亮：沿弧线从左到右走过天空。"""
    if opacity <= 0:
        return ""
    y = round(214 - 168 * math.sin(math.pi * frac))
    face, halo = SUN[mode] if kind == "sun" else ("#eef2fb", "#b9c8ee")
    out = (f'<radialGradient id="hl"><stop stop-color="{halo}" stop-opacity=".85"/><stop offset=".35" stop-color="{halo}" stop-opacity=".4"/><stop offset="1" stop-color="{halo}" stop-opacity="0"/></radialGradient>'
           '<circle cy="32" r="170" fill="url(#hl)"/>')
    if kind == "sun":                                                           # 太阳外面有几圈方形的光
        out += "".join(f'<rect x="{-32 - q}" y="{-q}" width="{64 + 2 * q}" height="{64 + 2 * q}" fill="{halo}" opacity="{o}"/>' for q, o in ((24, .16), (16, .2), (8, .3)))
    out += f'<rect x="-32" width="64" height="64" fill="{face}"/>'
    if kind == "sun":
        out += f'<path fill="#ffffff" d="M-24 8h48v48h-48z"/>'
    if kind == "moon":
        out += "".join(f'<rect x="{-32 + a * 8}" y="{b * 8}" width="{w * 8}" height="{h * 8}" fill="#c6d0e6"/>'
                       for a, b, w, h in ((1, 1, 2, 2), (5, 2, 1, 1), (4, 4, 3, 2), (2, 6, 1, 1)))
        dark = min(6, round((1 - math.cos(2 * math.pi * (phase - .5))) / 2 * 8))      # 不亮的列数，至少留两列
        x = -32 if phase < .5 else 32 - dark * 8
        out += f'<rect x="{x}" width="{dark * 8}" height="64" fill="#5d6a93" opacity=".78"/>' if dark else ""
    return f'<svg x="{12 + 76 * frac:.2f}%" y="{y}" overflow="visible"><g opacity="{opacity:.2f}">{out}</g></svg>'


@functools.lru_cache(1)
def golem_frames():
    """铁傀儡的动作帧。每 5 分钟重画一次天空，帧不变，画一次就够。"""
    return mobs.golem_walk(), mobs.golem_idle()


@functools.lru_cache(1)
def flock_frames():
    return mobs.sheep_walk(), mobs.sheep_graze(), mobs.creeper_walk(), mobs.creeper_look()


def life(alt, env, cast):
    """羊、巡逻的铁傀儡；天黑后有苦力怕和萤火虫。t 之后的动作按绝对时间接续。"""
    a, r = Art(), random.Random(12)
    tone = lambda d: {k: terrain.shade(c, 1, **env) if c and c[0] == "#" else c for k, c in d.items()}
    walk, graze, creep, peer = flock_frames()
    wool = tone({"w": None, "h": "+#ffffff5c", "s": "+#1c1a2420", "S": "+#1c1a2448", "f": "#b2947c", "F": "#9c7b62", "D": "#83654f", "H": "#5a463a", "K": "#121010", "W": "#ffffff", "p": "#ce9191", "m": "#ffb5b5"})
    cast.strip("sheepw", walk, 2, wool, 1.5)
    cast.strip("sheepi", graze, 2, wool, 6)
    cast.walker("sheep", 24, 88)                                                # 走 6 秒、吃草 6 秒
    for x, y, d, c in ((-424, 258, 0, "#efece8"), (-588, 258, 13, "#8f9394"), (96, 290, 21, "#efece8"), (498, 258, 27, "#efa9c0"), (1000, 258, 8, "#efece8"), (-1130, 258, 18, "#7a5236")):
        a.raw(cast.walk("sheep", x, y, d, terrain.shade(c, 1, **env)))
    iron = tone(dict(zip("lbqspdDSvVyYkrnNf", "#e2dcd3 #c4b6a8 #927f71 #b4bfc2 #cba58d #8d6f5d #57432f #83898b #5a8a2c #3b611f #f0c526 #a8871b #1a0d12 #9e1030 #a08a7c #5e4c42 #e03226".split())))
    cast.strip("golemw", golem_frames()[0], 2, iron, 2.4)
    cast.strip("golemi", golem_frames()[1], 2, iron, 7.2)
    cast.walker("golem", 28.8, 84)
    a.raw(cast.walk("golem", 300, 258, 4))
    if alt < -6:
        skin = tone(dict(zip("abcdefFk", "#58a84e #79c86a #3f8a3a #a3c79c #17a312 #2f6b2c #214f1f #0b0f0a".split())))
        cast.strip("creepw", creep, 2, skin, .8)
        cast.strip("creepi", peer, 2, skin, 8)
        cast.walker("creep", 32, 74)
        a.raw(cast.walk("creep", -206, 290, 11)).raw(cast.walk("creep", 900, 258, 24))
        for i in range(64):                                                   # 萤火虫各闪各的
            s = (5, 10, 5, 15)[i % 4]
            a.raw(f'<rect class="z{i % 4}" {cast.at(i * 1.7, s)} x="{r.randrange(-W, W)}" y="{r.randrange(190, 300)}" width="4" height="4" fill="#f2ff9c"/>')
        cast.css.append("@keyframes z{0%,100%{opacity:0;transform:none}30%{opacity:1}60%{opacity:.2}80%{opacity:1;transform:translate(14px,-12px)}}"
                        + "".join(f".z{i}{{animation:z {s}s steps(5) infinite}}" for i, s in enumerate((5, 10, 5, 15))))
    return str(a)


def land(mode, alt, cast, t):
    """由远到近：天边的山影、雪山、有村庄的丘陵、草地；天黑后屋里亮灯。返回（景物, 画框）。"""
    dark, key, fog = lerp(LIGHT[mode], alt)
    L, lamp, a = mode == "light", ramp(-alt, -4, 2), Art()
    lit = lambda f, c=fog, d=dark: dict(dark=d, key=key, glow="#ffb84e", fog=c, f=f, lamp=lamp, power=lamp)
    day = ramp(alt, -8, 10)
    a.raw('<g class="l1" opacity=".5"><use href="#ow_far" transform="translate(260 96) scale(.62)"/></g>')
    a.raw('<g class="l2">' + terrain.strip("ow_far", 6, 1, **lit(.4)) + "</g>")
    terrain.haze(a, "h1", 110, 244, mix(fog, "#ffffff", .45 if L else .1), (.56 if L else .3) * (.55 + .45 * day))
    a.raw('<g class="l3">' + terrain.strip("ow_hill", 16, 1, **lit(.06)))
    spots = terrain.atlas()["ow_hill"]
    if lamp:
        terrain.soft(a, "gs", "#ffc862", [(x + d - 720, 16 + y, 2 * r) for x, y, r in spots["lamps"] for d in (-1440, 0, 1440) if abs(x + d - 720) < W], round(.7 * lamp, 2))
    smoke = mix(fog, "#ffffff", .6 if L else .25)
    for n, (x, y) in enumerate(spots["smoke"]):                                # 炊烟
        for i in range(3):
            a.raw(f'<rect class="u" {cast.at(i * 2.4 + n * .6, 7.2)} x="{x - 720}" y="{6 + y}" width="8" height="8" fill="{smoke}"/>')
    a.raw("</g>")
    terrain.haze(a, "h2", 176, 256, mix(fog, "#ffffff", .3 if L else 0), (.2 if L else .14) * (.55 + .45 * day))
    a.raw('<g class="l4">' + terrain.strip("ow_main", 0, 2, **lit(0)) + life(alt, lit(0), cast) + "</g>")
    cast.css.append("@keyframes u{0%{opacity:.75;transform:none}100%{opacity:0;transform:translate(16px,-44px)}}.u{opacity:0;animation:u 7.2s steps(12) infinite}"
                    + "".join(terrain.drift(f"l{i}", amp, k=k, t=t) for i, amp, k in ((1, 3, 4), (2, 6, 4), (3, 11, 10), (4, 20, 10), (5, 34, 10))))
    shadow = lit(0, d=mix(dark, "#04080c", .62))
    return f'<svg x="50%" overflow="visible">{a}</svg>', terrain.edge("ow_nl", 0, -50, -14, 4, "l5", **shadow) + terrain.edge("ow_nr", 1, -262, -14, 4, "l5", **shadow)


# 鹦鹉的五种毛色：身子、身子暗处、翅膀、翅膀尖、尾羽
PARROTS = ("#d8281c #a81a12 #f2c51e #2b58c8 #2b58c8", "#2b62d8 #1c449c #f2c51e #1c449c #1c449c", "#5fbf2a #3f8f1c #a6dc3c #3f8f1c #2f7a1a", "#35b6d8 #2388a8 #f4e04c #2388a8 #2388a8", "#a9a9a9 #858585 #d0d0d0 #858585 #c8342a")


def parrots(alt, cast, key):
    """日出和日落前后各有一小群鹦鹉飞过。"""
    if not -3 < alt < 7:
        return ""
    a, wings = Art(), [mobs.parrot(i) for i in range(6)]
    for n, c in enumerate(PARROTS):
        b, B, w, W1, t = c.split()
        lit = lambda q: terrain.shade(q, 1, "#2a1e38", key)
        cast.strip(f"parrot{n}", wings, 2, {k: lit(q) for k, q in {"b": b, "B": B, "w": w, "W": W1, "t": t, "T": B, "k": "#101010", "y": "#e8d8a8", "Y": "#3a3230"}.items()}, .6)
    for i, (x, y, d) in enumerate(((-60, 12, 0), (-24, 34, .3), (-104, 40, .5), (12, 58, .1), (-146, 70, .2))):      # 排成人字，各扇各的
        a.raw(f'<g transform="translate({x} {y})">{cast.show(f"parrot{i}", d)}</g>')
    return f'<svg x="50%" y="70" overflow="visible"><g class="b">{a}</g></svg>'


def build(mode, now):
    alt, rise, sset = sun(now)
    c0, c1, c2, c3, puff, under, far = colors(mode, alt)
    stops = "".join(f'<stop offset="{o}" stop-color="{k}"/>' for o, k in ((0, c0), (.26, c1), (.5, c2), (1, c3)))
    head = '<svg xmlns="http://www.w3.org/2000/svg" width="100%" height="100%" shape-rendering="crispEdges"><defs>'
    grad = f'<linearGradient id="s" x2="0" y2="1">{stops}</linearGradient>'
    hour, t = now.hour + now.minute / 60, round(now.timestamp(), 1)
    cast = mobs.Cast(t)
    (scenery, near), flock = land(mode, alt, cast, t), parrots(alt, cast, lerp(LIGHT[mode], alt)[1])
    night = (hour - sset) % 24 / ((rise - sset) % 24)
    sky = body("sun", (hour - rise) / (sset - rise), ramp(alt, -4, 0), mode, 0) if alt > -4 else ""
    sky += body("moon", night, ramp(-alt, 3, 8), mode, moon_phase(now)) if alt < -3 else ""
    glow, r, stars = ramp(-alt, 4, 12), random.Random(4), ["", "", ""]
    if glow:
        for i in range(110):
            w = r.choice((2, 2, 3))
            stars[i % 3] += f'<rect x="{r.uniform(0, 100):.1f}%" y="{r.randrange(8, 320)}" width="{w}" height="{w}" opacity="{r.uniform(.35, .95):.2f}"/>'
    css = (f'@keyframes d{{to{{transform:translateX({SPAN}px)}}}}@keyframes w{{50%{{opacity:.35}}}}'
           # steps：每次只移动半个像素，画面不用每帧重绘，省电
           f'.n{{animation:d {SPAN * .4:g}s steps({SPAN * 2}) -{t % (SPAN * .4):.1f}s infinite}}.f{{animation:d {SPAN * .8:g}s steps({SPAN * 2}) -{t % (SPAN * .8):.1f}s infinite}}'
           + "".join(f'.t{i}{{animation:w {s}s steps(4) -{t % s:.1f}s infinite}}' for i, s in enumerate((4.8, 6.4, 11.2)))
           + f'@keyframes b{{from{{transform:translate(-1300px,40px)}}to{{transform:translate(1300px,-20px)}}}}.b{{animation:b 260s steps(2600) -{(t + 118) % 260:.1f}s infinite}}'
           + "".join(cast.css) + '@media(prefers-reduced-motion:reduce){*{animation:none!important}}')
    layer = lambda items, u, a, b: "".join(cloud(SHAPES[i], x + k, y, u, a, b) for k in (-SPAN, 0) for i, x, y in items)
    return (head + grad + f'<style>{css}</style>{"".join(cast.defs)}</defs><rect width="100%" height="100%" fill="url(#s)"/>'
            + (f'<g fill="#eef2ff" opacity="{glow:.2f}">' + "".join(f'<g class="t{i}">{s}</g>' for i, s in enumerate(stars)) + "</g>" if glow else "")
            + f'<g class="f" fill="{far}">{layer(FAR, 10, "", "")}</g>' + sky     # 由远到近：远云、日月、近云、山和村庄、鸟、画框
            + f'<g class="n">{layer(NEAR, 20, puff, under)}</g>' + scenery + flock + f'{near}{terrain.floor(mode)}</svg>')
