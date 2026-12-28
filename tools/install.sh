#!/bin/zsh
# 把主题复制到 Antigravity 的插件目录。必须是真实文件夹，用链接的话改动不会自动刷新。
set -e
src="${0:A:h:h}"; dst="$HOME/.gemini/config/plugins/grass-block"
python3 "${0:A:h}/check.py"
if [[ -L "$dst" ]]; then rm "$dst"; fi
if [[ -e "$dst" ]] && ! grep -q '"name": "grass-block"' "$dst/plugin.json"; then echo "目标目录不是本主题，已停止：$dst"; exit 1; fi
mkdir -p "$dst"
cp -p "$src/sidecars/sky/terrain.json" "$dst/sidecars/sky/" 2>/dev/null || true      # 先放地形数据，后台任务换用新代码时才读得到
rsync -a --delete --delete-excluded --include='/plugin.json' --include='/LICENSE' --include='/assets/***' --include='/themes/***' --include='/sidecars/' --include='/sidecars/sky/' --exclude='__pycache__' --include='/sidecars/sky/*' --exclude='*' "$src/" "$dst/"
PYTHONDONTWRITEBYTECODE=1 python3 "$dst/sidecars/sky/world.py" --refresh   # 保持当前场景
echo "已安装到 $dst"
echo "首次安装：打开 Antigravity 的插件页，进入「草方块主题」，在 Themes 下的卡片上点 Apply。"
