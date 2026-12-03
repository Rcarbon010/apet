<img width="279" height="295" alt="ac789b7b-ca0c-47fc-88cc-e15f5ae0badf" src="https://github.com/user-attachments/assets/b21a0d9e-529a-481e-8385-ca7d4ecfc899" /><img width="347" height="341" alt="image" src="https://github.com/user-attachments/assets/9f232565-015f-4908-9e2f-d12d107dc72b" /># 龙娘桌宠（Dragon Pet）
银白长发龙娘常驻桌面，**敲哪个键，键盘上对应的键就发光**，
右上角是真正可点的控制面板（状态 / 聊天模式 / 键盘监听开关），右键角色可以和她说句话。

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
└─ config.json             自动生成：聊天模式、API Key、热键、开机自启//在此接入自己的kpi实现智慧聊天
```

## 跑起来

需要 Python 3.10+ 和 Pillow：

**操作**

| 动作 | 效果 |
|---|---|
| 左键拖动 | 挪动到桌面任意位置 |
| 右键角色 | 弹出输入框，和她聊天 |
| 点「聊天模式」 | 本地互动（离线） ↔ DeepSeek（在线） |
| 点「键盘监听」开关 | 开/关按键发光 |
| 右键 | 菜单：聊天、模式、监听、开机自启、隐藏、退出 |
| 双击托盘图标 | 显示 / 隐藏 |
| `F8` | 全局显示 / 隐藏（`config.json` 里可改 `hotkey_hide`） |


 




#

打包成 exe

```powershell
pip install pyinstaller
pyinstaller -F -w -n 龙娘桌宠 --add-data "assets;assets" main.py
```
目前只有exe即windows版
