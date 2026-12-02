# 龙娘桌宠（Dragon Pet）

按你那张效果图做的 Windows 桌面程序：银白长发龙娘常驻桌面，**敲哪个键，键盘上对应的键就发光**，
右上角是真正可点的控制面板（状态 / 聊天模式 / 键盘监听开关），双击角色可以和她说句话。

```
dragon-pet/
├─ main.py                 程序入口（无控制台运行）
├─ pet/
│  ├─ core.py              按键轮询、键盘标定、画面合成（Pillow 离屏绘制）
│  ├─ chat.py              本地离线对话 + DeepSeek 在线对话（带记忆）
│  └─ tray.py              系统托盘（纯 ctypes，不依赖 pywin32）
├─ assets/
│  ├─ scene.png            场景底图（就是那张效果图，可替换）
│  └─ scene_source.png     原图备份
├─ tools/
│  ├─ preview.py           不开窗口，直接把一帧渲染成 preview.png，用来检查排版
│  ├─ crop_grid.py         标定工具：放大 + 网格，量按键坐标
│  └─ make_grid.py         整图网格
└─ config.json             自动生成：聊天模式、API Key、热键、开机自启
```

## 一、跑起来

需要 Python 3.10+ 和 Pillow：

```powershell
pip install pillow
python main.py
```

嫌有黑框就用 `启动桌宠.bat`（内部用 `pythonw`），或者直接双击 `dragon-pet.pyw`。

**操作**

| 动作 | 效果 |
|---|---|
| 左键拖动 | 挪动到桌面任意位置 |
| 双击角色 | 弹出输入框，和她聊天 |
| 点「聊天模式」 | 本地互动（离线） ↔ DeepSeek（在线） |
| 点「键盘监听」开关 | 开/关按键发光 |
| 右键 | 菜单：聊天、模式、监听、开机自启、隐藏、退出 |
| 双击托盘图标 | 显示 / 隐藏 |
| `F8` | 全局显示 / 隐藏（`config.json` 里可改 `hotkey_hide`） |

## 二、接入 DeepSeek

`config.json` 里填 key（也可以放环境变量 `DEEPSEEK_API_KEY`）：

```json
{
  "mode": "deepseek",
  "deepseek": {
    "api_key": "sk-你的key",
    "model": "deepseek-chat",
    "base_url": "https://api.deepseek.com"
  }
}
```

聊天记录存在 `memory.json`，最多保留最近 60 条，在线模式会自动带上最近 8 轮上下文。

## 三、按键为什么会亮

1. `pet/core.py` 里 `KeyPoller` 用 `GetAsyncKeyState` 每 16ms 轮询一次（**不需要管理员权限、不装钩子**）；
2. 键盘按键在画面上的位置，用 `KeyMap` 的四个角点（Esc / F12 / 左 Ctrl / 右 Ctrl）做**双线性插值**算出来，所以斜视角的键盘也能对上；
3. 每个键发光是一张预渲染的径向渐变贴图，按下时 `intensity=1.0`，每 45ms 乘 0.8 衰减，形成"按下亮、松手淡出"。

**如果某些键的发光位置偏了**（换了底图、缩放变了都会偏），改 `KeyMap` 里这四个角点即可：

```python
KeyMap(tl=(903, 545), tr=(1600, 540), bl=(858, 720), br=(1578, 715))
```

配合 `tools/crop_grid.py` 放大看网格，能精确到像素：

```powershell
python tools/crop_grid.py assets/scene.png tools/crop.png 820 540 1220 941 2
```

## 四、换成自己的素材

现在用的是整张场景图当底图，面板和气泡的位置是"盖住原图再重画"。想更自由，按下面替换即可：

| 想改的东西 | 怎么做 |
|---|---|
| 整个场景 | 换 `assets/scene.png`（尺寸变了要同步改 `panel_box` / `bubble_box` / `KeyMap`） |
| 面板位置 | `Scene(panel_box=(x0, y0, x1, y1))` |
| 气泡位置 | `Scene(bubble_box=(x0, y0, x1, y1))` |
| 角色立绘（带透明通道） | 放一张 `assets/character.png`，把 `Scene.__init__` 里 `self.base` 换成"场景图 + 角色图层"，就能做呼吸/眨眼/甩尾巴的逐帧动画 |

> 说明：效果图是一张合成好的整图（角色、键盘、面板是一张画），所以**角色本身的呼吸/眨眼/尾巴动画**
> 做不了——那必须有透明通道的角色素材或逐帧序列图。现在的做法是：场景静态 + 键盘/面板/气泡/对话全动态。
> 想要角色动起来，补一张 `character.webp`（或帧序列），我加个 `SpritePlayer` 就能接上。

## 五、打包成 exe（可选）

```powershell
pip install pyinstaller
pyinstaller -F -w -n 龙娘桌宠 --add-data "assets;assets" main.py
```

生成的 `dist\龙娘桌宠.exe` 双击即用；`config.json` 会生成在 exe 同目录。

## 六、已知限制

- 只支持 Windows（`GetAsyncKeyState` / 托盘都是 Win32 API）；
- 键盘监听是轮询：极快的连按（>60 次/秒）可能漏一次，正常打字无感；
- 全局键盘监听涉及隐私，代码里只做了"按键名 → 发光"，**不记录内容、不落盘**；
- 底图是别人画的/生成的图，自己用没问题，公开发布请注意素材版权。
