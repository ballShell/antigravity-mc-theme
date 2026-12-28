# 开发说明

## 目录

| 路径 | 内容 |
|---|---|
| `plugin.json` | 插件信息 |
| `themes/` | 浅色和深色主题，共用名称「草方块」 |
| `assets/` | 图标和壁纸。壁纸由后台任务生成，仓库里放的是主世界中午的一份 |
| `sidecars/sky/world.py` | 后台任务：随机换场景和配色，随 App 启停 |
| `sidecars/sky/sky.py` | 主世界的画法，天空每 5 分钟更新 |
| `sidecars/sky/scenes.py` | 下界、末地、溶洞、远古城市的画法 |
| `sidecars/sky/mobs.py` | 会动的生物和物件 |
| `sidecars/sky/pixels.py`、`terrain.py` | 画方块图、给地形上色和叠图层的工具 |
| `sidecars/sky/terrain.json` | 地形贴图数据，由 `tools/terrain/bake.py` 生成，不要手改 |
| `tools/terrain/` | 地形贴图的来源：`blocks.py` 方块纹理、`plane.py` 图层渲染、`bake.py` 各场景的地形和建筑 |
| `tools/check.py` | 校验主题字段、壁纸、对比度、方块纹理、动画帧和节拍 |

## 修改和预览

只生成图片看效果，不影响正在用的主题：

```bash
python3 sidecars/sky/world.py --scene overworld --at 2026-12-27T16:47 --out /tmp/preview
```

改了 `tools/terrain/` 后，重新生成地形贴图：

```bash
python3 tools/terrain/bake.py
```

改完运行 `tools/install.sh`，App 会在几秒内自动刷新。

## 画面

- 纯 2D，纵深来自图层叠放：远景是化进亮雾的剪影；主层是一整块暗色，受光的边缘露出方块纹理；最前面压一圈近黑的画框。各层缓慢漂移，近的幅度大、远的幅度小。不画方块的顶面。
- App 会让首页壁纸从上往下淡出（顶部 12% 完整，35% 处剩六成，55% 处剩四分之一），所以主体放在上方 290 像素以内。
- 方块纹理用规则重新画，平均色和明暗起伏接近游戏里的同一种方块。目标值记在 `blocks.py` 的 `LOOK` 里，检查时逐个核对。
- 只有天然岩土的边缘可以有缺口，建筑、石柱、树木的边缘都是笔直的。
- 贴图只存原色和明暗，时间、深浅色模式和雾色在运行时上色。

## 耗电

耗电主要取决于每秒重画几次，和画面有多复杂关系不大。

- 周期和延迟都要是 0.1 秒的整数倍（末地是 0.05 秒），让所有动作在同一次重画里更新。节拍错开时，重画次数会翻几倍，`tools/check.py` 会检查。
- 看不见的动作用 `visibility:hidden` 隐藏，不会触发重画。
- 测耗电要开着显卡，否则结果会高很多，不能代表 App 里的情况。
