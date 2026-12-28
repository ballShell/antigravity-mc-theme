"""校验主题：字段、颜色格式、保留名称、文件大小和对比度。用法：python3 tools/check.py"""
import json, re, sys
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORE = {"background", "foreground", "primary", "primaryForeground", "codeForeground"}
EXTRA = {"sidebar", "card", "homeGlow", "border", "cardBorder", "link", "success", "warning", "error",
         "sidebarStrong", "cardStrong", "borderStrong", "cardBorderStrong"}
SYNTAX = {"comment", "punctuation", "property", "deleted", "inserted", "tag", "constant", "number", "string",
          "attrName", "builtin", "operator", "variable", "attrValue", "keyword", "function", "className", "regex"}
RESERVED = {"Default", "Catppuccin", "Everforest", "Gruvbox Material", "Default Light", "Legacy Light", "One Light",
            "Solarized Light", "Default Dark", "Legacy Dark", "Dracula", "Monokai", "Nord", "One Dark Pro",
            "Solarized Dark", "Tokyo Night", "Vesper"}
bad = []


def lum(h):
    v = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return sum(w * (c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4) for w, c in zip((.2126, .7152, .0722), v))


def cr(a, b):
    lo, hi = sorted((lum(a), lum(b)))
    return (hi + .05) / (lo + .05)


def need(ok, msg):
    if not ok:
        bad.append(msg)


sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT / "sidecars" / "sky"), str(Path(__file__).resolve().parent / "terrain")]
import bake, blocks, mobs, scenes, sky, terrain, world  # noqa: E402
from datetime import datetime, timedelta  # noqa: E402

manifest = json.loads((ROOT / "plugin.json").read_text("utf-8"))
need((ROOT / manifest["logo"]).is_file(), "logo 文件不存在")
seen = set()
for f in sorted((ROOT / "themes").glob("*.json")):
    need(f.stat().st_size <= 64 * 1024, f"{f.name} 超过 64 KiB")
    t = json.loads(re.sub(r"^\s*//.*$", "", f.read_text("utf-8"), flags=re.M))
    s, x, n = t["seeds"], t["syntax"], f.name
    need(t["id"] == f.stem and t["id"] not in seen, f"{n} id 重复或与文件名不符"); seen.add(t["id"])
    need(t["label"] not in RESERVED, f"{n} 名称被保留"); need(t["mode"] in ("light", "dark"), f"{n} mode 错误")
    need(CORE <= set(s) <= CORE | EXTRA, f"{n} seeds 字段不对"); need(set(x) == SYNTAX, f"{n} syntax 字段不全")
    for k, v in {**s, **x}.items():
        pat = r"#[0-9a-f]{6}([0-9a-f]{2})?" if k in EXTRA else r"#[0-9a-f]{6}"
        need(re.fullmatch(pat, v), f"{n} {k} 颜色格式错误：{v}")
    for w, v in t.get("wallpapers", {}).items():
        a = ROOT / v["src"]
        need(w in ("home", "chat", "chatColumn") and a.is_file(), f"{n} 壁纸 {w} 无效")
        svg = a.read_text("utf-8"); ET.fromstring(svg)
        need(a.stat().st_size <= 512 * 1024 and "<script" not in svg and "http" not in svg.replace("http://www.w3.org/2000/svg", ""), f"{a.name} 过大或引用了外部资源")
    need((s["background"], s["foreground"]) == world.BASE[t["mode"]], f"{n} 底色或文字颜色与 world.py 不一致")
    low = None
    for scene in world.NAMES:
        q = json.loads(re.sub(r"^\s*//.*$", "", world.themed(f.read_text("utf-8"), scene, t["mode"]), flags=re.M))
        s, x = q["seeds"], q["syntax"]
        need(all(re.fullmatch(r"#[0-9a-f]{6}([0-9a-f]{2})?", v) for v in {**s, **x}.values()), f"{n} {scene} 颜色格式错误")
        surfaces = {k: s[k] for k in ("background", "card", "cardStrong", "sidebar", "sidebarStrong")}
        rows = [("主按钮文字", cr(s["primaryForeground"], s["primary"]), 4.5)]
        rows += [(f"{k} / {b}", cr(s[k], c), 3 if k == "primary" else 4.5) for b, c in surfaces.items()
                 for k in ("foreground", "codeForeground", "link", "success", "warning", "error", "primary")
                 if not (k == "primary" and b.startswith("sidebar"))]
        rows += [(f"代码 {k} / {b}", cr(v, surfaces[b]), 4.5) for k, v in x.items() for b in ("background", "card", "cardStrong")]
        for name, r, m in rows:
            need(r >= m, f"{n} {world.NAMES[scene]} {name} 对比度 {r:.2f}，要求 {m}")
        w = min(rows, key=lambda v: v[1] / v[2])
        low = min(low or (99, ""), (w[1] / w[2], f"{world.NAMES[scene]} {w[0]} {w[1]:.2f}（要求 {w[2]}）"))
    print(f"{n}：5 个场景各 {len(rows)} 组对比度，最接近下限的是 {low[1]}")

# 日出日落与公开历表对照（北京，允许 4 分钟误差）
for day, rise, sset in (("2026-12-27", 7 + 35 / 60, 16 + 56 / 60), ("2026-06-21", 4 + 46 / 60, 19 + 46 / 60)):
    _, r, s = sky.sun(datetime.fromisoformat(day + "T12:00").replace(tzinfo=sky.BEIJING))
    need(abs(r - rise) * 60 <= 4 and abs(s - sset) * 60 <= 4, f"{day} 日出日落偏差过大：{r:.2f} / {s:.2f}")
# 主世界冬夏各取一整天，每 20 分钟一次；其余场景各一次。确认图都有效，对话页文字清楚
count, worst = 0, 99
times = [datetime.fromisoformat(d).replace(tzinfo=sky.BEIJING) + timedelta(minutes=20 * i) for d in ("2026-12-27", "2026-06-21") for i in range(72)]


def look(job):
    """查一个时刻的四张壁纸，返回（张数, 对话页顶边文字的对比度, 问题）。"""
    scene, now, out, low = *job, [], 99
    for mode in world.UI:
        for home in (True, False):
            svg = world.wallpaper(scene, mode, home, now); ET.fromstring(svg)
            if len(svg) >= 512 * 1024 or "<script" in svg or svg.count("http") != 1:
                out.append(f"{scene} {now} {mode} 壁纸无效")
            if scene == "overworld" and home:
                if 9 <= now.hour < 16 and sky.SUN[mode][0] not in svg:
                    out.append(f"{now} 白天没有太阳")
                if (now.hour >= 22 or now.hour < 3) and "#eef2fb" not in svg:
                    out.append(f"{now} 夜里没有月亮")
        stops, o = world.chat_tint(scene, mode, now); bg, fg = world.BASE[mode]
        low = min(low, cr(scenes.mix(bg, stops[0], o), fg))
    return 4, low, out


jobs = [(scene, now) for scene in world.NAMES for now in (times if scene == "overworld" else times[:1])]
with ProcessPoolExecutor(5, mp_context=get_context("fork")) as pool:
    for n, low, out in pool.map(look, jobs, chunksize=8):
        count, worst = count + n, min(worst, low)
        bad += out
need(worst >= 4.5, f"对话页顶边文字对比度只有 {worst:.2f}")
print(f"壁纸：{count} 张检查完毕，对话页顶边文字对比度最低 {worst:.2f}（要求 4.5）")

# 末影龙：每帧等宽，胶片每次正好走一帧，首尾两帧接得上
svg = scenes.draw("end", "light"); step = int(re.search(r"@keyframes flap\{to\{transform:translateX\(-(\d+)px", svg)[1])
need(step == scenes.FRAMES * scenes.DRAGON_W * scenes.DRAGON_U and f"steps({scenes.FRAMES}) infinite" in svg, "末影龙的动画没有按整帧走")
shape = [{(x, y) for y, r in enumerate(scenes.dragon(i)) for x, k in enumerate(r) if k != " "} for i in range(scenes.FRAMES)]
jump = [len(p ^ q) / len(p | q) for p, q in zip(shape, shape[1:] + shape[:1])]
need(max(jump) < .4, f"末影龙第 {jump.index(max(jump))} 帧跳变过大：{max(jump):.2f}")
need(all(0 < x < scenes.DRAGON_W - 1 and 0 < y < scenes.DRAGON_H - 1 for s in shape for x, y in s), "末影龙有一帧画到了边框外")
print(f"末影龙：{scenes.FRAMES} 帧，相邻帧最大变化 {max(jump):.0%}")

# 恶魂：触手不越界、不断开、首尾相接；漂浮路线闭合、每 0.05 秒移动不超过 2 像素，也不压到问候语
sway = [scenes.tentacles(i) for i in range(scenes.SWAYS)]
need(f"translateX({-scenes.SWAYS * scenes.GHAST_W * scenes.GHAST_U}px)" in scenes.draw("nether", "light"), "恶魂的触手动画没有按整帧走")
need(all(r[0] == r[-1] == " " for g in sway for r in g), "恶魂的触手画到了边框外")
cells = [{(x, y) for y, r in enumerate(g) for x, k in enumerate(r) if k != " "} for g in sway]
need(all(y == 0 or {(x - 1, y - 1), (x, y - 1), (x + 1, y - 1)} & s for s in cells for x, y in s), "恶魂的触手有断开的地方")
need(max(len(p ^ q) / len(p | q) for p, q in zip(cells, cells[1:] + cells[:1])) < .45, "恶魂的触手有跳变")
way = [scenes.ghast_path(i / 480) for i in range(481)]
speed = max(abs(a - b) for p, q in zip(way, way[1:]) for a, b in zip(p, q))
need(speed <= 4 and all(abs(a - b) < .01 for a, b in zip(way[0], way[-1])), f"恶魂移动太快或路线没闭合：{speed:.1f}")
need(max(y for _, y in way) + 5 + (16 + max(q[1] for q in scenes.LIMBS)) * scenes.GHAST_U < 300, "恶魂会压到问候语")
print(f"恶魂：触手 {scenes.SWAYS} 帧，每 0.1 秒最多移动 {speed:.1f} 像素")

# 其他生物：不画出框、首尾相接、没有跳变；走动的周期是动作周期的整数倍，换动作时才不会闪
cut, box0 = [], mobs.box


def watched(g, x, y, w, h, k):
    """替换画方块的函数，记下被画布边缘裁掉的部分。"""
    i, j = round(x + g.ox), round(y + g.oy)
    if i < 0 or j < 0 or i + w > len(g[0]) or j + h > len(g):
        cut.append((x, y, w, h))
    box0(g, x, y, w, h, k)


mobs.box = watched
MOBS = {"羊走路": (mobs.sheep_walk(), .3), "羊吃草": (mobs.sheep_graze(), .3), "铁傀儡走路": (mobs.golem_walk(), .25), "铁傀儡举花": (mobs.golem_idle(), .45),
        "苦力怕走路": (mobs.creeper_walk(), .3), "苦力怕张望": (mobs.creeper_look(), .3), "蝙蝠": ([mobs.bat(i, 6) for i in range(6)], .85), "倒挂的蝙蝠": (mobs.bat_hang(), .45),
        "发光鱿鱼": ([mobs.squid(i) for i in range(24)], .5), "监守者走路": ([mobs.warden(i) for i in range(20)], .45), "监守者嗅探": ([mobs.warden(i, False) for i in range(40)], .45),
        "尖啸体": ([mobs.shrieker(i) for i in range(8)], .45), "感测体": ([mobs.sensor(i) for i in range(12)], .45), "矿车": ([mobs.minecart(i) for i in range(10)], .45), "鹦鹉": ([mobs.parrot(i) for i in range(6)], .75), "灵魂火": ([mobs.flame(i) for i in range(16)], .45)}
mobs.box = box0
need(not cut, f"有生物被画布裁掉了一部分：{cut[:4]}")
for name, (frames, limit) in MOBS.items():
    need(len({(len(g), len(r)) for g in frames for r in g}) == 1, f"{name} 各帧大小不一")
    need(name != "蝙蝠" or all(r[0] == r[-1] == " " for g in frames for r in g), f"{name} 画到了边框外")
    cells = [{(x, y) for y, r in enumerate(g) for x, k in enumerate(r) if k != " "} for g in frames]
    far = max(len(p ^ q) / len(p | q) for p, q in zip(cells, cells[1:] + cells[:1]))
    need(far < limit, f"{name} 有跳变：{far:.2f}")
strips = 0
for scene, now in [("overworld", times[i]) for i in (39, 50, 63)] + [(k, times[0]) for k in ("dripstone", "city", "end")]:
    for mode in world.UI:
        svg = world.wallpaper(scene, mode, True, now)
        ids, used = set(re.findall(r'<g id="(\w+)"', svg)), set(re.findall(r'<use href="#(\w+)"', svg))
        need(ids == used, f"{scene} 有没用到或缺少的动画：{ids ^ used}")
        sec = {k: float(v) for k, v in re.findall(r"\.(\w+)\{animation:\w+ ([\d.]+)s", svg)}
        for k in {q for q in ids - set(terrain.atlas()) if not q.startswith("lv")}:
            strips += 1
            wide = int(re.search(rf"@keyframes {k}\{{to\{{transform:translateX\(-(\d+)px", svg)[1])
            n = int(re.search(rf"\.{k}\{{animation:{k} [\d.]+s steps\((\d+)\)", svg)[1])
            box = int(re.search(rf'width="(\d+)" height="\d+"><g class="{k}"', svg)[1])
            need(wide == n * box, f"{scene} {k} 没有按整帧走")
            if k[-1] in "wi" and k[:-1] + "M" in sec:
                q = sec[k[:-1] + "M"] / 4 / sec[k]
                need(abs(q - round(q)) < 1e-6, f"{scene} {k} 走停切换时会跳一下")
print(f"其他生物：{len(MOBS)} 组动作、{strips} 条动画检查完毕")

# 节拍：主世界、下界、溶洞、远古城市每次更新间隔都要是 0.1 秒的整数倍，末地是 0.05 秒。错拍会让画面重画很多次，耗电翻几倍
for scene, now in [("overworld", times[i]) for i in (39, 50, 63)] + [(k, times[0]) for k in ("dripstone", "city", "nether", "end")]:
    svg, beat = world.wallpaper(scene, "light", True, now), .05 if scene == "end" else .1
    stop = {}
    for name, body in re.findall(r"@keyframes (\w+)\{((?:[^{}]*\{[^{}]*\})*)\}", svg):
        at = {0: "", 100: ""}
        for sel, rule in re.findall(r"([^{}]+)\{([^{}]*)\}", body):
            at.update({0 if q == "from" else 100 if q == "to" else float(q.rstrip("%")): rule for q in sel.split(",")})
        stop[name] = sorted(at.items())
    for name, sec, n in re.findall(r"animation:(\w+) ([\d.]+)s steps\((\d+)\)", svg):
        for (p, rule), (q, _) in zip(stop[name], stop[name][1:]):
            if "step-end" in rule:
                continue
            tick = float(sec) * (q - p) / 100 / int(n) / beat
            need(abs(tick - round(tick)) < .02 and tick > .9, f"{scene} {name} 没踩在 {beat} 秒的节拍上：{tick * beat:.3f}")

# 地形贴图：像素数对得上、颜色不超限；共用的地形数据里，房子和走动的生物都落在平地上，倒挂的蝙蝠贴着洞顶
import base64, zlib  # noqa: E402
for k, v in terrain.atlas().items():
    raw = zlib.decompress(base64.b64decode(v["idat"]))
    need(len(raw) == (v["w"] + 1) * v["h"] and len(v["pal"]) <= 255 and max(raw) <= len(v["pal"]), f"贴图 {k} 的数据不对")
used = {k for scene in world.NAMES for k in re.findall(r'id="((?:ow|nether|end|drip|city)_\w+)"', world.wallpaper(scene, "light", True, times[39]))}
need({k for k in terrain.atlas() if not k.endswith(("_nl", "_nr"))} == used, "有没用到或缺少的地形贴图")
for x0, _ in sky.HOUSES:
    need(len(set(sky.HILL[x0:x0 + 5])) == 1, f"第 {x0} 格的房子没有落在平地上")
need(len(set(sky.HILL[sky.FIELD[0] - 1:sky.FIELD[1] + 1])) == 1 and sky.HILL[sky.BELL] == sky.HILL[sky.BELL + 1], "麦田或钟没有落在平地上")
need(len(terrain.atlas()["ow_hill"]["smoke"]) == len(sky.HOUSES), "有的房子没有炊烟")
row = lambda floor, x: floor[int((x + 720) // 32) % 45]
for name, scene, now, floor, half in (("sheep", "overworld", times[39], sky.MEADOW, 33), ("golem", "overworld", times[39], sky.MEADOW, 24), ("creep", "overworld", times[63], sky.MEADOW, 12), ("warden", "city", times[0], scenes.CITY_FLOOR, 45)):
    svg = world.wallpaper(scene, "light", True, now)
    dist = int(re.search(rf"@keyframes {name}M\{{0%\{{transform:none\}}25%,50%\{{transform:translateX\((\d+)px", svg)[1])
    for x, y in re.findall(rf'<g transform="translate\((-?\d+) (\d+)\)"[^>]*><g class="{name}M"', svg):
        rows = {row(floor, q) for q in range(int(x) - half, int(x) + dist + half, 8)}
        need(len(rows) == 1 and abs(min(rows) * 32 - int(y)) <= 4, f"{name} 在 x={x} 处会走出平地或悬空")
for x, y, _ in scenes.NAPS:
    need({row(scenes.DRIP_ROOF, x + d) * 32 for d in (-8, 0, 8)} == {y}, f"x={x} 的蝙蝠没有贴住洞顶")
    need(all(abs(col * 32 + 16 - 720 - x) >= 28 for col, _, _ in scenes.STALACTITES), f"x={x} 的蝙蝠和石锥叠在一起了")
for col in scenes.FIRES:
    need(scenes.CITY_FLOOR[col - 1] >= scenes.CITY_FLOOR[col] <= scenes.CITY_FLOOR[(col + 1) % 45] or col in (14, 30), f"第 {col} 列的灵魂火被旁边的地面挡住了")
for x, _ in scenes.CANDLES:
    need(row(scenes.CITY_FLOOR, x) == row(scenes.CITY_FLOOR, x + 18) == 8, f"x={x} 的蜡烛没有落在平地上")
for x, _, _ in scenes.SCULK:
    need(row(scenes.CITY_FLOOR, x - 16) == row(scenes.CITY_FLOOR, x + 16) == 8, f"x={x} 的幽匿方块没有落在平地上")
span = sorted([(x - 16, x + 16) for x, _, _ in scenes.SCULK] + [(x, x + 18) for x, _ in scenes.CANDLES] + [(c * 32 - 720, c * 32 - 688) for c in (*scenes.CATALYSTS, *scenes.FIRES)])
need(all(a[1] <= b[0] for a, b in zip(span, span[1:])), "古城地面上有两样东西叠在一起")
for k, plant in enumerate(bake.CHORUS):                                         # 紫颂植物：每一截都连着地上的主茎
    cell = {(i, j) for j, r in enumerate(plant) for i, q in enumerate(r) if q != " "}
    seen_, todo = set(), [q for q in cell if q[1] == len(plant) - 1]
    while todo:
        q = todo.pop()
        if q not in seen_:
            seen_.add(q); todo += [(q[0] + i, q[1] + j) for i, j in ((0, 1), (0, -1), (1, 0), (-1, 0)) if (q[0] + i, q[1] + j) in cell]
    need(seen_ == cell, f"第 {k} 种紫颂植物有悬空的枝条")
# 发光鱿鱼：路线闭合，两头掉头时停住，不会突然跳一下
way = [mobs.squid_path(i / 576) for i in range(577)]
need(abs(way[0][0] - way[-1][0]) < .5 and max(abs(a[0] - b[0]) for a, b in zip(way, way[1:])) < 9, "发光鱿鱼的路线有跳变")
need(abs(mobs.squid_path(.49)[0] - mobs.squid_path(.5)[0]) < .5 and abs(mobs.squid_path(.99)[0] - mobs.squid_path(0)[0]) < .5, "发光鱿鱼掉头时没有停稳")
# 方块纹理：和游戏里同一种方块的平均色、明暗起伏对得上
far, off = 0, []
for k, (c, sd) in blocks.LOOK.items():
    px = [terrain.rgb(q) for r in blocks.tile(k) for q in r if q and q != "-"]
    mean = [sum(p[i] for p in px) / len(px) for i in range(3)]
    light = [.299 * r + .587 * g + .114 * b for r, g, b in px]
    m = sum(light) / len(light)
    dev = (sum((v - m) ** 2 for v in light) / len(light)) ** .5
    gap = max(abs(a - b) for a, b in zip(mean, terrain.rgb(c)))
    far = max(far, gap)
    if gap > 14 or not .72 <= dev / sd <= 1.32:
        off.append(f"{k}（色差 {gap:.0f}，起伏 {dev:.0f}/{sd:.0f}）")
need(not off, "这些方块和原版差得较多：" + "、".join(off))
print(f"方块纹理：{len(blocks.LOOK)} 种，平均色与原版最多相差 {far:.0f}（满分 255）")
svg = world.wallpaper("city", "light", True, times[0])
for x, y in scenes.LAMPS:                                                       # 灵魂灯笼：铁链从洞顶岩层里一路连到灯笼，图层漂移时也不脱开
    links = sorted(int(q) for q in re.findall(rf"M{x - 1} (-?\d+)h2v8h-2z", svg))
    need(links and links[-1] + 8 >= y - 4 and all(b - a == 8 for a, b in zip(links, links[1:])), f"x={x} 的灯笼铁链断开了")
    need(links and all(scenes.CITY_ROOF[int((x + d + 720) // 32) % 45] * 32 >= links[0] + 16 for d in range(-31, 32)), f"x={x} 的灯笼悬空，铁链没有接到洞顶")
print(f"地形贴图：{len(terrain.atlas())} 张，{len(sky.HOUSES)} 座房子和所有走动的生物都在平地上")

# 随机切换的规则
def fresh(**k): return {"scene": "end", "bag": ["city", "nether"], "launch": "1", "fresh": False, **k}
st = {}; seen = []
for _ in range(200): world.roll(st); seen.append(st["scene"])
need(all(set(seen[i:i + 5]) == set(world.NAMES) for i in range(0, 200, 5)), "没有轮完五个场景就重复了")
need(all(a != b for a, b in zip(seen, seen[1:])), "连着两次抽到同一个场景")
st = fresh(); world.on_start(st, "1"); need(st["scene"] == "end", "主题更新时不该换场景")
st = fresh(); world.on_start(st, "2"); need(st["scene"] == "city", "重新启动 App 应该换场景")
st = fresh(fresh=True); world.on_start(st, "2"); need(st["scene"] == "end" and not st["fresh"], "关窗时已换好，启动时不该再换")
st = fresh(); need(world.on_windows(st, {"7", "8"}, set()) and st["scene"] == "city" and st["fresh"], "关掉所有窗口应该提前换好")
need(not world.on_windows(st, set(), {"9"}) and st["scene"] == "city" and not st["fresh"], "重新打开窗口时不该再换")
st = fresh(); need(not world.on_windows(st, {"7", "8"}, {"8"}) and st["scene"] == "end", "还有窗口开着时不该换")
st = fresh(); need(world.on_windows(st, {"7"}, {"9"}) and st["scene"] == "city", "关掉又马上打开应该换")
st = fresh(); need(not world.on_windows(st, {"7"}, None) and not world.on_windows(st, None, {"7"}) and st["scene"] == "end", "查不到窗口时不该换")
print("随机切换：9 条规则检查完毕")
print("\n".join("失败：" + b for b in bad) or "全部通过")
sys.exit(bool(bad))
