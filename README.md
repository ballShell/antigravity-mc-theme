# antigravity-mc-theme

给 Google Antigravity 桌面 App 用的方块世界主题。每次打开 App，随机进入一个会动的像素场景，侧边栏、卡片和代码高亮跟着换色。

*Animated pixel-art block-world theme for the Google Antigravity desktop app: five scenes, picked at random each time you open it.*

<sub>NOT AN OFFICIAL MINECRAFT PRODUCT. NOT APPROVED BY OR ASSOCIATED WITH MOJANG OR MICROSOFT.</sub>

![主世界](docs/images/overworld.png)

| 场景 | 预览 |
|---|---|
| 下界 | ![下界](docs/images/nether.png) |
| 末地 | ![末地](docs/images/end.png) |
| 溶洞 | ![溶洞](docs/images/dripstone.png) |
| 远古城市 | ![远古城市](docs/images/city.png) |

## 特点

- **五个场景轮着来**：都出现过一遍才会重复。
- **主世界跟随北京时间**：日出、日落、星空和月相按当天实际时间变化，天黑后村庄亮灯。
- **画面会动**：末影龙扇翅，恶魂漂浮，铁傀儡巡逻，羊低头吃草，鱿鱼一冲一滑，监守者走走停停。
- **只用官方主题功能**：不注入，不修改 App。后台任务只用 Python 标准库，不联网。

## 安装

需要 macOS、Antigravity App 和 Python 3.9 以上。在 App 2.43.1 上测试过。

```bash
git clone https://github.com/ballShell/antigravity-mc-theme.git
cd antigravity-mc-theme
tools/install.sh
```

第一次安装后，打开 Antigravity 的插件页，进入「草方块主题」，在 Themes 下的卡片上点 **Apply**。浅色和深色是两张卡片，各点一次。

插件就在仓库根目录，按官方文档也可以用 `agy plugin install https://github.com/ballShell/antigravity-mc-theme` 安装，这种方式还没有测试过。

## 切换场景

重新启动 App，或关掉所有窗口再打开，都会换一个场景。想马上换到指定场景：

```bash
python3 ~/.gemini/config/plugins/grass-block/sidecars/sky/world.py --scene nether
```

可选：`overworld` 主世界、`nether` 下界、`end` 末地、`dripstone` 溶洞、`city` 远古城市。

## 已知限制

- App 会让首页壁纸从上往下淡出，浅色模式下，画面下半截会变白。深色模式气氛更好。
- 底色和主文字颜色只在点 **Apply** 时记下，所以五个场景共用一套。
- 动画会一直播放，切到其他 App 也不暂停，会多占一些处理器。
- 换场景靠 macOS 自带的命令判断窗口开关，其他系统没有测试过。

## 卸载

先在 **Settings > Appearance > Preset** 换回其他主题，再删除插件文件夹：

```bash
rm -r ~/.gemini/config/plugins/grass-block
```

想改画面或加场景，看 [开发说明](docs/DEVELOPING.md)。

## 许可证

MIT
