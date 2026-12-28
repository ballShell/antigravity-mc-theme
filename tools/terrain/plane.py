"""把方块地图画成纯平面的图层：正侧面、没有顶面。纵深来自图层叠放，不来自立体。

每一层的明暗只看离边缘多远：边缘受光、露出方块纹理，越往里越沉进黑暗；边缘有缺口和凸起，不是笔直的格子。
画布上每个像素记的是（原色，明暗，灯光，是否自发光），颜色到运行时才按场景和时间算出来。
"""
import base64
import math
import random
import zlib

import blocks

# 游戏里会随机翻转的方块，这里也翻转，避免一眼看出重复；有受光方向的只左右翻
FREE = {"netherrack", "dirt", "end_stone", "deepslate", "stone", "sculk", "obsidian", "snow", "bedrock"}
FLIPX = {"nylium", "grass", "snow_top", "quartz_ore", "gold_ore", "coal_ore", "copper_ore", "iron_ore", "basalt", "glowstone", "shroomlight", "magma", "wart", "cobble", "cobbled_deepslate", "blackstone", "oak_leaves", "spruce_leaves", "soul_sand"}
ROCK = {"netherrack", "dirt", "end_stone", "deepslate", "stone", "tuff", "blackstone", "basalt", "sculk", "dripstone", "cobbled_deepslate", "quartz_ore", "gold_ore", "coal_ore", "copper_ore", "iron_ore"}      # 只有天然岩土的边缘会有缺口，其余方块都是笔直的
VARIED = ROCK | {"grass", "nylium", "obsidian", "cobble", "snow", "wart", "oak_leaves", "spruce_leaves"}           # 大片连着用的方块，每块从三个变体里挑一个，不会像墙纸
GLOW = {"glowstone": 1, "shroomlight": 1, "magenta_glass": 1}                                       # 整块自发光；窗玻璃（2）只在天黑后亮
LEAF = {"oak_leaves": "#1f3310", "spruce_leaves": "#12251a"}                    # 树叶空隙里露出的深处
PANE = ("#ffd98a", "#fff4d0")                                                   # 玻璃和玻璃上的反光
LQ, GQ, FAR = 16, 7, 99


class Canvas:
    def __init__(self, w, h, wrap=True):
        self.w, self.h, self.wrap = w, h, wrap
        self.px, self.glow = [None] * (w * h), {}
        self.lights = []                                                        # (x, y, 半径, 强度)，单位为像素格

    def light(self, x, y, r, k=1.0):
        self.lights.append((x, y, r, k))

    def put(self, x, y, c, lum=1.0, em=0):
        x, y = round(x), round(y)
        if self.wrap:
            x %= self.w
        if c and 0 <= x < self.w and 0 <= y < self.h:
            self.px[y * self.w + x] = (c, lum, em or (1 if c in blocks.EMIT else 0))

    def art(self, x, y, rows, pal, lum=1.0, em=()):
        """小图案，左下角对齐 (x, y)，y 为图案底边的下一行。em 里的字符自己发光。"""
        for j, row in enumerate(rows):
            for i, k in enumerate(row):
                if k in pal:
                    self.put(x + i, y - len(rows) + j, pal[k], lum, 1 if k in em else 0)

    def tiles(self, cells, x0=0, y0=0, base=.1, rim=.55, depth=11, sky=.35, under=0.0, chip=2, seed=1, line=.22, dim=1.0, extra=None):
        """cells 为 {(列, 行): 材质}，行向下。材质可写成 (名称, 明暗倍数, 缺角)，缺角为 tl、tr 时少掉左上、右上四分之一（楼梯），为 t 时少掉上半块（台阶）。
        base 内部亮度；rim、depth 边缘亮度和深入的格数；sky 上沿额外受光；under 下沿被灯光映亮的程度。extra 为额外的像素 {(x, y): 颜色}，例如石锥。"""
        w, h, n = self.w, self.h, 16
        raw, r, gaps = {}, random.Random(seed), set()
        cells = {k: (v, 1, "") if isinstance(v, str) else (*v, "")[:3] for k, v in cells.items()}
        for (cx, cy), (m, dark, cut) in cells.items():
            q = random.Random((cx * 73856093) ^ (cy * 19349663) ^ seed)
            t = blocks.tile(f"{m}:{q.randrange(3)}" if m in VARIED else m)
            fx, fy = m in FREE | FLIPX and q.random() < .5, m in FREE and q.random() < .5
            v = q.uniform(.95, 1.05) * dark
            seam = .92 if m in ROCK else 1                                      # 天然方块之间留一道很淡的缝，远看仍认得出是方块
            for ty in range(n):
                y = y0 + cy * n + ty
                if 0 <= y < h:
                    row = t[15 - ty if fy else ty]
                    for tx in range(n):
                        c = row[15 - tx if fx else tx]
                        if c and not (cut and ty < 8 and (cut == "t" or (tx < 8) == (cut == "tl"))):
                            x = x0 + cx * n + tx
                            if self.wrap or 0 <= x < w:
                                if c == "-":
                                    gaps.add(y * w + x % w)
                                    raw[y * w + x % w] = (LEAF[m], .8, m)
                                else:
                                    raw[y * w + x % w] = (c, v * (seam if tx == 15 or ty == 15 else 1), m)
        has = lambda cx, cy: (cx, cy) in cells or (self.wrap and ((cx + w // n, cy) in cells or (cx - w // n, cy) in cells))
        for (cx, cy), (m, _, _) in cells.items():                                # 边缘缺口和凸起
            k = chip if m in ROCK else 0
            if not k:
                continue
            for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
                if has(cx + dx, cy + dy):
                    continue
                i = 0
                while i < n:
                    run, d = r.randrange(2, 6), r.choice((-k, -1, 0, 0, 0, 1))
                    for j in range(i, min(n, i + run)):
                        for e in range(abs(d)):
                            a = (15 - e if d < 0 else 16 + e) if dx + dy > 0 else (e if d < 0 else -1 - e)
                            x, y = (x0 + cx * n + (a if dx else j)), (y0 + cy * n + (j if dx else a))
                            if 0 <= y < h and (self.wrap or 0 <= x < w):
                                p = y * w + x % w
                                if d < 0:
                                    raw.pop(p, None)
                                elif p not in raw:
                                    raw[p] = (blocks.tile(m)[(a if dy else j) % 16][(j if dy else a) % 16], 1, m)
                    i += run
        for (x, y), c in (extra or {}).items():
            if 0 <= y < h and (self.wrap or 0 <= x < w):
                raw.setdefault(y * w + x % w, (c, 1, "extra"))
        dist = self._dist(raw)
        up, dn = {}, {}
        for x in range(w):
            k = FAR if x >= 0 and x in raw else 0
            for y in range(h):
                p = y * w + x
                k = k + 1 if p in raw else 0
                if k:
                    up[p] = k
            k = FAR if (h - 1) * w + x in raw else 0
            for y in range(h - 1, -1, -1):
                p = y * w + x
                k = k + 1 if p in raw else 0
                if k:
                    dn[p] = k
        for p, (c, v, m) in raw.items():
            if p in gaps and dist[p] <= 5:                                      # 树冠边上的空隙透出背景，里面的空隙是暗处的叶子
                continue
            em = GLOW.get(m, 0) or (2 if m == "window" and c in PANE else 1 if c in blocks.EMIT else 0)
            lum = base + rim * math.exp(-(dist[p] - 1) / depth) + sky * math.exp(-(up[p] - 1) / (depth * .8))
            if up[p] == 1:
                lum += line * 2
            elif dist[p] <= 1:
                lum += line
            self.px[p] = (c, max(.02, lum * v * dim), em)
            if under:
                self.glow[p] = under * math.exp(-(dn[p] - 1) / (depth * .7))
            else:
                self.glow.pop(p, None)
        return self

    def _dist(self, raw):
        """每个像素离空处多远（两遍扫描，横向首尾相接）。"""
        w, h = self.w, self.h
        d = {p: FAR for p in raw}
        for flip in (0, 1):
            ys = range(h - 1, -1, -1) if flip else range(h)
            s = 1 if flip else -1
            for y in ys:
                for turn in (0, 1):
                    for x in (range(w - 1, -1, -1) if flip else range(w)):
                        p = y * w + x
                        v = d.get(p)
                        if v is None or v == 1:
                            continue
                        edge = not self.wrap and not 0 <= x + s < w
                        a = FAR if edge else d.get(y * w + (x + s) % w, 0)
                        if 0 <= y + s < h:
                            b = d.get((y + s) * w + x, 0)
                            c1 = FAR if not self.wrap and x == 0 else d.get((y + s) * w + (x - 1) % w, 0)
                            c2 = FAR if not self.wrap and x == w - 1 else d.get((y + s) * w + (x + 1) % w, 0)
                        else:
                            b = c1 = c2 = FAR
                        d[p] = min(v, a + 1, b + 1, c1 + 1.4, c2 + 1.4)
                    if not self.wrap:
                        break
        return d

    def pack(self, limit=255):
        """压成带调色板的 PNG 数据；颜色超出上限时，把用得少的并入最接近的。"""
        cells, count = [], {}
        for i, q in enumerate(self.px):
            if q is None:
                cells.append(None)
                continue
            c, lum, em = q
            x, y, g = i % self.w, i // self.w, self.glow.get(i, 0)
            if em != 1:
                for lx, ly, rad, k in self.lights:
                    dx = abs(x - lx)
                    if self.wrap:
                        dx = min(dx, self.w - dx)
                    if dx < rad and abs(y - ly) < rad:
                        g = max(g, k * (1 - math.hypot(dx, y - ly) / rad))
            j = ((x + 2 * y) % 4 / 4 - .375) * .3                                # 错开取整，明暗过渡不出硬边
            key = (c, max(0, min(LQ * 1.3, round(lum * LQ + j))) if em != 1 else LQ, round(max(0, g) * GQ + j * .8) if g > .02 else 0, em)
            cells.append(key)
            count[key] = count.get(key, 0) + 1
        vec = {}
        for (c, l, g, em) in count:
            rgb = [int(c[i:i + 2], 16) for i in (1, 3, 5)]
            vec[c, l, g, em] = [v * (.1 + l / LQ) + g * 9 * (.2 + v / 255) for v in rgb] + [g * 6, em * 400]
        near = lambda a, b: sum((p - q) ** 2 for p, q in zip(vec[a], vec[b]))
        keys = sorted(count, key=count.get, reverse=True)
        if len(keys) > limit:
            keep, rest = keys[:limit // 2], keys[limit // 2:]
            d = {k: min(near(k, q) for q in keep) for k in rest}
            while len(keep) < limit:
                k = max(d, key=lambda q: d[q] * count[q] ** .7)
                keep.append(k)
                del d[k]
                for q in d:
                    d[q] = min(d[q], near(q, k))
            to = {k: k for k in keep} | {k: min(keep, key=lambda q: near(k, q)) for k in d}
        else:
            keep, to = keys, {k: k for k in keys}
        keep.sort(key=lambda k: sum(vec[k][:3]))
        idx = {k: i + 1 for i, k in enumerate(keep)}
        ids = [0 if k is None else idx[to[k]] for k in cells]
        raw = b"".join(b"\0" + bytes(ids[y * self.w:(y + 1) * self.w]) for y in range(self.h))
        return {"w": self.w, "h": self.h, "idat": base64.b64encode(zlib.compress(raw, 9)).decode(),
                "pal": [[int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16), l / LQ, g / GQ, em] for c, l, g, em in keep]}
