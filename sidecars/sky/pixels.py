"""画方块图的基础工具：取色、合并方块、地形轮廓、多边形和关键帧。"""
import math
import random

W = 1440


def mix(a, b, t):
    return "#" + "".join(f"{round(int(a[i:i + 2], 16) * (1 - t) + int(b[i:i + 2], 16) * t):02x}" for i in (1, 3, 5))


def contrast(a, b):
    lum = [sum(w * (v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4)
               for w, v in zip((.2126, .7152, .0722), (int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)))) for c in (a, b)]
    return (max(lum) + .05) / (min(lum) + .05)


def num(v):
    return f"{v:.1f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)


class Art:
    """按顺序收集方块；相邻的同色方块合并成一条路径，减小体积。"""

    def __init__(self):
        self.out, self.color, self.d = [], None, []

    def r(self, x, y, w, h, c):
        if c != self.color:
            self.flush()
            self.color = c
        self.d.append(f"M{num(x)} {num(y)}h{num(w)}v{num(h)}h{num(-w)}z")
        return self

    def raw(self, text):
        self.flush()
        self.out.append(text)
        return self

    def map(self, x, y, u, rows, colors):
        """字符画：每个字符一格，空格和点为透明。"""
        for j, row in enumerate(rows):
            i = 0
            while i < len(row):
                n = i
                while n < len(row) and row[n] == row[i]:
                    n += 1
                if row[i] in colors:
                    self.r(x + i * u, y + j * u, (n - i) * u, u, colors[row[i]])
                i = n
        return self

    def sprite(self, x, y, u, rows, colors):
        """同 map，但每种颜色只用一条路径，适合帧数多的动画。colors 可以是 (字符, 颜色) 列表；颜色为 None 时沿用外层的 fill。"""
        self.flush()
        for k, c in colors.items() if isinstance(colors, dict) else colors:
            d = []
            for j, row in enumerate(rows):
                i = row.find(k)
                while i >= 0:
                    n = i
                    while n < len(row) and row[n] == k:
                        n += 1
                    d.append(f"M{x + i * u} {y + j * u}h{(n - i) * u}v{u}H{x + i * u}")
                    i = row.find(k, n)
            if d:
                self.out.append(f'<path{f" fill={chr(34)}{c}{chr(34)}" if c else ""} d="{"".join(d)}"/>')
        return self

    def flush(self):
        if self.d:
            self.out.append(f'<path fill="{self.color}" d="{"".join(self.d)}"/>')
        self.d, self.color = [], None

    def __str__(self):
        self.flush()
        return "".join(self.out)


def runs(hs):
    i = 0
    while i < len(hs):
        n = i
        while n < len(hs) and hs[n] == hs[i]:
            n += 1
        yield i, n - i, hs[i]
        i = n


def ridge(seed, cell, base, amp):
    """平缓的台地轮廓，返回每一格的高度（格数）。"""
    r = random.Random(seed)
    ph, out, hold, h = [r.uniform(0, 6.28) for _ in range(2)], [], 0, 0
    for i in range(2 * W // cell):
        if hold <= 0:
            x = i * cell / (2 * W) * 6.28
            h = round((base + amp * (.6 * math.sin(5 * x + ph[0]) + .4 * math.sin(13 * x + ph[1]))) / cell)
            hold = r.choice((2, 3, 4, 5))
        hold -= 1
        out.append(max(1, h))
    return out


def peaks(seed, cell, lo, hi, gap, slope):
    """一格一格台阶坡的山峰；倒过来画就是洞顶。"""
    r = random.Random(seed)
    ps, x, out = [], -W, []
    while x < W + 60:
        ps.append((x, r.uniform(lo, hi), r.uniform(*slope), r.randrange(0, 3) * cell / 2))
        x += r.uniform(*gap)
    for i in range(2 * W // cell):
        cx = -W + (i + .5) * cell
        out.append(max(1, round(max(H - max(0, abs(cx - p) - f) * k for p, H, k, f in ps) / cell)))
    return out


def ground(a, hs, cell, y0, fill, cap, lip, gid, fade):
    """从 y0 往上长的地形，向下渐隐。"""
    d = f"M{-W} {y0 + fade}" + "".join(f"V{y0 - h * cell}h{n * cell}" for _, n, h in runs(hs)) + f"V{y0 + fade}z"
    a.raw(f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="0" x2="0" y1="{y0 - 14}" y2="{y0 + fade}"><stop stop-color="{fill}"/>'
          f'<stop offset="1" stop-color="{fill}" stop-opacity="0"/></linearGradient><path fill="url(#{gid})" d="{d}"/>')
    for i, n, h in runs(hs):
        a.r(-W + i * cell, y0 - h * cell, n * cell, lip, cap)


def ceiling(a, hs, cell, fill, edge, lip):
    a.raw(f'<path fill="{fill}" d="M{-W} -20' + "".join(f"V{h * cell}h{n * cell}" for _, n, h in runs(hs)) + 'V-20z"/>')
    for i, n, h in runs(hs):
        a.r(-W + i * cell, h * cell - lip, n * cell, lip, edge)


def halo(a, x, y, w, h, c, k=1.0):
    """方形光晕。"""
    a.raw(f'<g fill="{c}">' + "".join(f'<rect x="{x - p}" y="{y - p}" width="{w + 2 * p}" height="{h + 2 * p}" opacity="{o * k:.2f}"/>'
                                    for p, o in ((30, .10), (18, .15), (8, .26))) + "</g>")


def motes(seed, n, y0, y1, c, sizes, classes):
    r, g = random.Random(seed), [""] * classes
    for i in range(n):
        s = r.choice(sizes)
        g[i % classes] += f'<rect x="{r.randrange(-W, W)}" y="{r.randrange(y0, y1)}" width="{s}" height="{s}" opacity="{r.uniform(.4, 1):.2f}"/>'
    return "".join(f'<g class="m{i}" fill="{c}">{s}</g>' for i, s in enumerate(g))


def fill(cells, pts, k):
    """把多边形填进格子：逐行求交点，格子中心落在里面才填。"""
    ys, w = [q[1] for q in pts], len(cells[0])
    for y in range(max(0, int(min(ys))), min(len(cells), int(max(ys)) + 1)):
        py = y + .5
        cut = sorted((x2 - x1) * (py - y1) / (y2 - y1) + x1 for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]) if (y1 > py) != (y2 > py))
        for l, r in zip(cut[::2], cut[1::2]):
            for x in range(max(0, math.ceil(l - .5)), min(w, math.ceil(r - .5))):
                cells[y][x] = k


def line(cells, p, q, k):
    n = max(1, round(max(abs(q[0] - p[0]), abs(q[1] - p[1]))))
    for i in range(n + 1):
        x, y = int(p[0] + (q[0] - p[0]) * i / n), int(p[1] + (q[1] - p[1]) * i / n)
        if 0 <= y < len(cells) and 0 <= x < len(cells[0]):
            cells[y][x] = k


def curve(keys, x):
    for (a, p), (b, q) in zip(keys, keys[1:]):
        if x <= b:
            t = max(0, (x - a) / (b - a))
            return p + (q - p) * t * t * (3 - 2 * t)
    return keys[-1][1]


def keyframes(name, n, fn):
    """把一条闭合曲线取 n 个点写成关键帧，点与点之间由 steps 匀速补上。"""
    return f"@keyframes {name}{{" + "".join(f"{100 * i / n:.4g}%{{transform:translate({fn(i / n)[0]:.1f}px,{fn(i / n)[1]:.1f}px)}}" for i in range(n + 1)) + "}"
