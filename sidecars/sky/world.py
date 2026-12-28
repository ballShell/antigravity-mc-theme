"""方块世界：每次打开 Antigravity 随机换一个场景，壁纸和界面配色一起换。只用 Python 标准库，不联网。

  python3 world.py                         常驻运行（由 Antigravity 启动）
  python3 world.py --scene nether          马上换成指定场景，保持到下次打开
  python3 world.py --refresh               按当前场景重新生成一次
  python3 world.py --scene end --out DIR   只把图生成到 DIR，不影响正在用的主题（主世界可加 --at 2026-12-27T07:30）

场景：overworld 主世界、nether 下界、end 末地、dripstone 溶洞、city 远古城市。

“打开”指重新启动 App，或关掉所有窗口后再打开。窗口一关就提前换好下一个场景，下次打开不会先闪一下旧画面。
底色、主文字和主按钮颜色只在用户点 Apply 时被 App 记下，之后改文件不生效，所以这里只换其余颜色。
"""
import argparse
import json
import os
import random
import re
import signal
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

sys.dont_write_bytecode = True          # 不在插件目录里留缓存文件夹
import scenes  # noqa: E402
import sky  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = Path(os.environ.get("ANTIGRAVITY_EXECUTABLE_DATA_DIR") or Path.home() / ".gemini/antigravity/sidecar_data/grass-block/sky/data")
NAMES = {"overworld": "主世界", "nether": "下界", "end": "末地", "dripstone": "溶洞", "city": "远古城市"}
STEP, POLL = 300, 3          # 主世界天空的更新间隔、检查窗口的间隔（秒）
BASE = {"light": ("#fcfdfe", "#1d242c"), "dark": ("#1a1c21", "#e8ebf1")}      # 固定的底色和文字颜色

# 侧边栏、强对比侧边栏、卡片、强对比卡片、边框基色、首页光晕
UI = {
    "light": {
        "overworld": "#e8eff6 #e4ecf4 #f3f7fa #f1f5f9 #3a516b #8fbcee",
        "nether":    "#f6e8e2 #f3e2db #fbf4f1 #f9efea #6b3a30 #ff9a4a",
        "end":       "#ece6f5 #e8e1f3 #f6f3fb #f3eff9 #4d4270 #c98bff",
        "dripstone": "#f1e9e0 #ede4da #f9f5f0 #f6f1eb #6a5242 #5cc9d4",
        "city":      "#deebee #d8e7eb #eff6f8 #eaf3f5 #2b5866 #25cfe2",
    },
    "dark": {
        "overworld": "#141824 #131722 #22252d #23262e #c4d4f0 #9fb4e0",
        "nether":    "#1f1213 #1d1012 #291c1d #2b1d1e #f0c4b4 #ff9a4a",
        "end":       "#181428 #161226 #232036 #252139 #cdc0f0 #c98bff",
        "dripstone": "#1e1815 #1c1613 #28221f #2a2420 #e6cfb8 #5cc9d4",
        "city":      "#0d1a20 #0b181e #162429 #17272d #b4dfe6 #25cfe2",
    },
}
# 代码颜色取自场景里的材料：关键字、字符串、函数、数字、类名、属性、注释、标点；最后是链接
CODE = {
    "light": {
        "overworld": "#a8261d #22691a #1d57b0 #8a5700 #7a3fa8 #0f6670 #5a6572 #4d5763 #1b509f",
        "nether":    "#a3201c #875000 #0a6660 #a83805 #8a2a63 #7a4a3a #6e5a55 #63504b #96330f",
        "end":       "#8a2b9e #666510 #4b47b8 #a23a6e #6a3fb0 #2f6470 #645c78 #58506c #6236a8",
        "dripstone": "#9a3d1c #5c6112 #126475 #8a5200 #7b4a8c #3a664c #695d52 #5d5147 #0f6072",
        "city":      "#0d6275 #1f684a #1f57a0 #765510 #5a4aa0 #0a6464 #4b616a #42565f #0a5f74",
    },
    "dark": {
        "overworld": "#ff8f84 #8fd67b #8fc4ff #f5cd6b #cda6ff #7fdde0 #939baa #a9b0bd #8fc4ff",
        "nether":    "#ff8f7a #ffcf7d #6fdcc8 #ff9f5a #f59ac0 #e0b090 #a8958f #bcaaa4 #ffb27a",
        "end":       "#e09cff #e6e8a6 #a9b4ff #ff9fd0 #c7a6ff #9fd6dd #9c94b2 #b2aac6 #c9b0ff",
        "dripstone": "#ffa27e #d3d68a #7fd6e2 #ffc870 #d9b0e6 #a5d6b4 #a3988c #b8ada1 #7fd6e2",
        "city":      "#6fe3f0 #8be0b4 #8fc4ff #f0cf85 #b9b0ff #7fe0d8 #8aa3aa #a2b8be #6fe3f0",
    },
}


# ---------- 生成 ----------
def seeds(scene, mode):
    """这个场景要换掉的全部颜色。增删行的红绿、成功和出错的颜色各场景通用，不在这里改。"""
    side, side2, card, card2, edge, glow = UI[mode][scene].split()
    kw, st, fn, nu, cl, pr, co, pu, link = CODE[mode][scene].split()
    a = ("2e", "38", "73", "80") if mode == "light" else ("26", "33", "61", "70")
    return {"sidebar": side, "sidebarStrong": side2, "card": card, "cardStrong": card2, "homeGlow": glow + "30",
            "border": edge + a[0], "cardBorder": edge + a[1], "borderStrong": edge + a[2], "cardBorderStrong": edge + a[3], "link": link,
            "keyword": kw, "tag": kw, "string": st, "attrValue": st, "regex": st, "function": fn, "builtin": fn, "number": nu, "constant": nu,
            "className": cl, "attrName": cl, "property": pr, "comment": co, "punctuation": pu, "operator": pu}


def themed(text, scene, mode):
    for k, v in seeds(scene, mode).items():
        text, n = re.subn(rf'("{k}"\s*:\s*)"#[0-9a-fA-F]+"', rf'\g<1>"{v}"', text)
        if n != 1:
            raise ValueError(f"主题文件里找不到唯一的 {k}")
    return text


def chat_tint(scene, mode, now):
    """对话页顶部那一点天色：颜色和浓度，保证正文对比度不低于 6。"""
    stops = sky.colors(mode, sky.sun(now)[0])[:4] if scene == "overworld" else scenes.SCENES[scene](mode)[0].split()
    bg, fg = BASE[mode]
    o = 1.0
    while o > .1 and scenes.contrast(scenes.mix(bg, stops[0], o), fg) < 6:
        o -= .02
    return stops, o


def wallpaper(scene, mode, home, now):
    if not home:
        stops, o = chat_tint(scene, mode, now)
        return scenes.tint(stops, o)
    return sky.build(mode, now) if scene == "overworld" else scenes.draw(scene, mode)


def put(target, data):
    """内容有变化才写，并整体替换，App 不会读到写了一半的文件。"""
    if target.exists() and target.read_text("utf-8") == data:
        return
    fd, name = tempfile.mkstemp(dir=DATA if DATA.is_dir() else None)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(data)
    os.chmod(name, 0o644)
    try:
        os.replace(name, target)
    except OSError:
        target.write_text(data, "utf-8")
        os.unlink(name)


def render(scene, now, out=None):
    for mode in UI:
        for home in (True, False):
            put((out or ROOT / "assets") / f"{'home' if home else 'chat'}-{mode}.svg", wallpaper(scene, mode, home, now))
        if not out:
            f = ROOT / "themes" / f"grass-block-{mode}.json"
            put(f, themed(f.read_text("utf-8"), scene, mode))


# ---------- 抽场景 ----------
def roll(state, rng=random):
    """像洗牌一样抽：五个场景都出现过一遍才重新洗，也不会连着两次一样。"""
    bag = [s for s in state.get("bag", []) if s in NAMES]
    if not bag:
        bag = list(NAMES)
        rng.shuffle(bag)
        if bag[0] == state.get("scene"):
            bag.append(bag.pop(0))
    state["scene"], state["bag"] = bag[0], bag[1:]


def on_start(state, launch):
    """后台任务启动时调用。App 重新启动才换场景；主题更新引起的重启不换。"""
    if state.get("launch") != launch:
        if not state.get("fresh") or state.get("scene") not in NAMES:
            roll(state)
        state["launch"], state["fresh"] = launch, False


def on_windows(state, before, after):
    """窗口有变化时调用，返回是否换了场景。before 和 after 是界面进程编号的集合，None 表示查不到。"""
    if not before or after is None:
        if after and state.get("fresh"):
            state["fresh"] = False
        return False
    if after & before:
        return False
    roll(state)
    state["fresh"] = not after           # 窗口都关了：先换好，等下次打开
    return True


def load():
    try:
        return json.loads((DATA / "state.json").read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def save(state):
    DATA.mkdir(parents=True, exist_ok=True)
    put(DATA / "state.json", json.dumps(state))


def run(*cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=5, env={**os.environ, "TZ": "UTC", "LC_ALL": "C"})
    except (OSError, subprocess.SubprocessError):
        return None


def windows(app):
    r = run("/usr/bin/pgrep", "-P", app, "-f", "type=renderer") if app else None
    return set(r.stdout.split()) if r and r.returncode in (0, 1) else None


def serve():
    parent = os.getppid()
    info = run("/bin/ps", "-o", "ppid=,lstart=", "-p", str(parent))
    app, _, started = (info.stdout.strip() if info else "").partition(" ")
    code = lambda: max((f.stat().st_mtime_ns for f in (*HERE.glob("*.py"), HERE / "terrain.json")), default=0)
    version, shown, open_now = code(), None, windows(app)
    state = load()
    on_start(state, f"{parent} {started.strip()}")
    save(state)

    def leave(*_):
        """退出 App 时窗口先关、任务后停：来不及察觉的话在这里补上。"""
        s = load()
        if on_windows(s, open_now, windows(app)):
            save(s)
            render(s["scene"], datetime.now(sky.BEIJING))
        sys.exit(0)

    signal.signal(signal.SIGTERM, leave)
    while os.getppid() == parent:
        if HERE.is_dir() and code() != version:
            os.execv(sys.executable, [sys.executable, *sys.argv])      # 主题更新后换用新代码
        state, before = load(), windows(app)
        old = dict(state)
        on_windows(state, open_now, before)
        open_now = before
        if state != old:
            save(state)
        now = (state.get("scene"), int(time.time() // STEP) if state.get("scene") == "overworld" else 0)
        if now != shown and now[0] in NAMES:
            render(now[0], datetime.now(sky.BEIJING))
            shown = now
        time.sleep(POLL)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--scene", choices=NAMES)
    p.add_argument("--refresh", action="store_true")
    p.add_argument("--at")
    p.add_argument("--out")
    a = p.parse_args()
    now = datetime.fromisoformat(a.at).replace(tzinfo=sky.BEIJING) if a.at else datetime.now(sky.BEIJING)
    if not (a.scene or a.refresh):
        return serve()
    state = load()
    scene = a.scene or state.get("scene") or "overworld"
    if a.out:
        Path(a.out).mkdir(parents=True, exist_ok=True)
        return render(scene, now, Path(a.out))
    if a.scene:
        state["scene"] = scene
        state["bag"] = [s for s in state.get("bag", []) if s != scene]
        save(state)
    render(scene, now)
    print(f"当前场景：{NAMES[scene]}")


if __name__ == "__main__":
    main()
