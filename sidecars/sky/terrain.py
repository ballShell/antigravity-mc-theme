"""地形贴图：terrain.json 里存的是方块的原色、明暗和灯光，这里按场景与时间算出颜色，拼成 PNG 嵌进壁纸。

贴图由 tools/terrain 离线生成，全部为原创像素画。
"""
import base64
import functools
import json
import math
import struct
import zlib
from pathlib import Path

from pixels import W, keyframes


@functools.lru_cache(1)
def atlas():
    return json.loads((Path(__file__).parent / "terrain.json").read_text())


def rgb(c):
    return [int(c[i:i + 2], 16) for i in (1, 3, 5)]


def shade(c, lum=1.0, dark="#101010", key="#ffffff", **_):
    """单个颜色在同样光线下的样子，给生物和小物件用。"""
    return "#" + "".join(f"{max(0, min(255, round(d + (255 - d) / 255 * v * k / 255 * lum))):02x}" for v, d, k in zip(rgb(c), rgb(dark), rgb(key)))


def encode(w, h, pal, idat, alpha=b"\0"):
    """拼一张带调色板的 PNG，0 号色透明。pal 为连续的 RGB 字节，idat 为压缩好的像素，alpha 依次为前几号色的不透明度。"""
    chunk = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    return base64.b64encode(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 3, 0, 0, 0)) + chunk(b"PLTE", pal)
                            + chunk(b"tRNS", alpha) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")).decode()


def sheet(frames, u, colors, x=0, y=0):
    """把一串字符画帧横向拼成一张位图。比矢量方块省电得多：每次重画只贴一张图，不用逐条算路径。颜色写成八位时，最后两位是不透明度。"""
    keys = [k for k in colors if k != " "]
    lut = {ord(k): i + 1 for i, k in enumerate(keys)}
    table = bytes(lut.get(i, 0) for i in range(256))
    rows = [b"\0" + "".join(f[r] for f in frames).encode("latin1").translate(table) for r in range(len(frames[0]))]
    w, h = len(rows[0]) - 1, len(rows)
    data = encode(w, h, bytes(3) + bytes(v for k in keys for v in rgb(colors[k])), zlib.compress(b"".join(rows), 9), b"\0" + bytes(int(colors[k][7:] or "ff", 16) for k in keys))
    return f'<image x="{x}" y="{y}" width="{w * u}" height="{h * u}" style="image-rendering:pixelated" href="data:image/png;base64,{data}"/>'


def bitmap(px, u, x=0, y=0):
    """把一格一格的颜色（None 为透明）拼成位图，不超过 255 色。"""
    pal = {}
    rows = b"".join(b"\0" + bytes(0 if c is None else pal.setdefault(c, len(pal) + 1) for c in row) for row in px)
    data = encode(len(px[0]), len(px), bytes(3) + bytes(v for c in pal for v in rgb(c)), zlib.compress(rows, 9))
    return f'<image x="{x}" y="{y}" width="{len(px[0]) * u}" height="{len(px) * u}" style="image-rendering:pixelated" href="data:image/png;base64,{data}"/>'


PANE = (.56, .74, .82)                                                          # 白天窗玻璃的颜色，天黑后换成屋里的灯光色


def png(name, dark="#101010", key="#ffffff", glow="#ff9a4a", fog="#000000", f=0.0, lamp=1.0, power=1.0):
    """dark 暗部的底色、key 主光、glow 灯光颜色；fog 与 f 为雾色和浓度；lamp 为窗户亮灯的程度。"""
    t = atlas()[name]
    dark, key, glow, fog = ([v / 255 for v in rgb(c)] for c in (dark, key, glow, fog))
    pal = bytearray(3)
    for r, g, b, lum, gl, em in t["pal"]:
        lit = lamp if em == 2 else em
        for i, v in enumerate((r, g, b)):
            v /= 255
            c = dark[i] + (1 - dark[i]) * (min(1, PANE[i] * (1 + 3 * (g / 255 - .85))) if em == 2 else v) * key[i] * lum + power * gl * glow[i] * (.18 + .95 * v)
            c = c * (1 - lit) + (v * 1.1 + .13 * glow[i] * power) * lit          # 自发光的方块比贴图略亮，带一点灯光色
            k = f * (1 - .45 * lit)
            pal.append(max(0, min(255, round(255 * (min(1, c) * (1 - k) + fog[i] * k)))))
    return encode(t["w"], t["h"], bytes(pal), base64.b64decode(t["idat"]))


def image(name, x, y, u, **env):
    """u 为一个像素格的边长。"""
    t = atlas()[name]
    return (f'<image x="{x}" y="{y}" width="{t["w"] * u}" height="{t["h"] * u}" style="image-rendering:pixelated" '
            f'href="data:image/png;base64,{png(name, **env)}"/>')


def strip(name, y, u, **env):
    """横向首尾相接的一层，中间那份居中，左右各补一份。"""
    w = atlas()[name]["w"] * u
    return (f'<g id="{name}">{image(name, -w // 2, y, u, **env)}</g><use href="#{name}" x="{-w}"/><use href="#{name}" x="{w}"/>')


def drift(name, amp, sec=48, n=24, k=10, t=0.0):
    """图层缓慢左右漂移：近的幅度大、远的幅度小，平面图层就有了纵深。"""
    return keyframes(name, n, lambda t: (amp * math.sin(2 * math.pi * t), 0)) + f".{name}{{animation:{name} {sec}s steps({k}) -{t % sec:.1f}s infinite}}"


def haze(a, gid, y0, y1, c, o):
    """层与层之间的亮雾：越往下越浓，过了 y1 很快散掉，不留横线。"""
    a.raw(f'<linearGradient id="{gid}" x2="0" y2="1"><stop stop-color="{c}" stop-opacity="0"/><stop offset=".72" stop-color="{c}" stop-opacity="{o}"/><stop offset="1" stop-color="{c}" stop-opacity="0"/></linearGradient>'
          f'<rect x="{-W}" y="{y0}" width="{2 * W}" height="{round((y1 - y0) / .72)}" fill="url(#{gid})"/>')


def bloom(a, gid, x, y, rx, ry, c, o):
    """一团柔光，放在剪影后面当主光源。"""
    a.raw(f'<radialGradient id="{gid}"><stop stop-color="{c}" stop-opacity="{o}"/><stop offset=".45" stop-color="{c}" stop-opacity="{o * .45:.2f}"/><stop offset="1" stop-color="{c}" stop-opacity="0"/></radialGradient>'
          f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="url(#{gid})"/>')


def soft(a, gid, c, spots, o=.8):
    """同一种颜色的一组小光晕，共用一个渐变。spots 为 (x, y, 半径)。"""
    a.raw(f'<radialGradient id="{gid}"><stop stop-color="{c}" stop-opacity="{o}"/><stop offset=".4" stop-color="{c}" stop-opacity="{o * .38:.2f}"/><stop offset="1" stop-color="{c}" stop-opacity="0"/></radialGradient>'
          + "".join(f'<circle cx="{x}" cy="{y}" r="{r}" fill="url(#{gid})"/>' for x, y, r in spots))


def edge(name, right, x, y, u, cls, **env):
    """贴着窗口左上角或右上角的画框层。"""
    return f'<svg x="{"100%" if right else 0}" overflow="visible"><g class="{cls}">{image(name, x, y, u, **env)}</g></svg>'


BG = {"light": "#fcfdfe", "dark": "#1a1c21"}                                    # 页面底色，与 world.BASE 一致


def floor(mode):
    """画面往下收进页面底色，不挡输入框附近的文字。"""
    c = BG[mode]
    return (f'<linearGradient id="fl" x2="0" y2="1"><stop stop-color="{c}" stop-opacity="0"/><stop offset="1" stop-color="{c}"/></linearGradient>'
            f'<rect y="290" width="100%" height="128" fill="url(#fl)"/><rect y="418" width="100%" height="100%" fill="{c}"/>')
