# 白龙桌宠增强版
图示
<img width="231" height="370" alt="屏幕截图 2026-12-30 222020" src="https://github.com/user-attachments/assets/ec7da39f-3606-460d-841f-166342e70548" />
<img width="284" height="752" alt="屏幕截图 2026-12-30 222101" src="https://github.com/user-attachments/assets/dd19c5d9-cea9-4ad6-8bb9-6e3c0ca5faf4" />
<img width="180" height="222" alt="屏幕截图 2026-12-30 222128" src="https://github.com/user-attachments/assets/ab8daef8-1871-4c71-bffd-f8d4efe197b1" />
###新版较于旧版聊天可离线可连api，额度更清晰

> 在桌面陪你工作的白龙，也是 Codex 任务状态、额度与 Token 数据面板。

![白龙桌宠增强版](./docs/media/cover.png)

当前主分支整理的是 **v1.11.0** 版源码，主要面向 **Windows x64**。

旧版“龙娘桌宠”的代码与说明完整保留在 [`previous-version`](https://github.com/Rcarbon010/apet/tree/previous-version) 分支，可随时查看、下载或切换。

## 主要功能

- **Codex 任务联动**：在桌面显示思考、编辑、执行命令、回复和等待协作等状态，支持完成提醒、未读计数、会话跳转、上下文压缩提示与 WSL 数据来源。
- **额度与 Token 统计**：展示额度环、重置倒计时、Token 柱线图、实时速率、日报、模型用量和项目成本估算。
- **桌宠与卡片**：支持胶囊、正常卡片和大卡片，内置 35 个动作、贴边收纳、四种走动方式与八套主题；也可以只显示卡片，人物动画按需下载。
- **日常使用**：托盘找回、全屏时自动让位、闲聊、连接诊断、应用内更新与版本回退。
- **数据面板**：日报、模型、额度、成本和日历等页面集中查看，支持历史周期与明细筛选。

> Token 与速率统计读取本机可读取的 Codex 记录；项目成本是按 API 价格估算的等价成本，不代表订阅的实际扣费。

## 快速开始

### 直接使用

本仓库只保存源码、文档和必要的品牌资源，不提交 `.exe`、安装包、完整动画包或用户数据。

Windows 安装器与程序更新包请前往上游发布页获取：

- [v1.11.0 发布页](https://github.com/Wunsch2048/codex-bailong-desktop-pet/releases/tag/v1.11.0)
- [上游项目主页](https://github.com/Wunsch2048/codex-bailong-desktop-pet)

安装后请确保本机已安装并登录 Codex。首次使用可在“设置 → Codex → 检测连接与额度”中检查连接；需要人物动画时，在设置的素材页下载轻量或高清素材。

### 从源码运行

要求 Windows x64、Python 3.12。以下命令在仓库根目录执行：

```powershell
git clone https://github.com/Rcarbon010/apet.git
cd apet

py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements-enhanced.txt

python app/enhanced.py
```

开发和测试时建议设置 `BAILONG_ISOLATED=1`，并使用隔离的 `LOCALAPPDATA`、`CODEX_HOME`，避免影响正在运行的正式版数据。

## 构建与检查

```powershell
# 源码检查
python tools/check_source.py

# 本地发布检查与构建
python build_local.py --build-only --release-check
```

完整的开发流程、依赖和发布规范见 [开发与构建](docs/DEVELOPMENT.md)、[使用说明](docs/使用说明.md) 与 [快速部署说明](docs/快速部署说明.txt)。

## 项目结构

| 路径 | 说明 |
| --- | --- |
| `app/` | Windows 主程序：界面、桌宠动效、Codex 联动、统计、安装与更新 |
| `linux_app/` | Linux 适配源码（niri、KDE 等） |
| `tools/` | 源码检查、构建、打包、素材导入与发布工具 |
| `docs/` | 使用文档、开发文档、版本记录、截图和上游素材说明 |
| `configs/` | 平台适配配置 |
| `build_*.py`、`release_*.py` | 本地构建、发布与版本管理脚本 |
| `requirements-enhanced.txt` | Windows 源码运行与构建依赖 |
| `requirements-linux.txt` | Linux 适配依赖 |

## 版本与旧版源码

- **当前主分支**：白龙桌宠增强版 **v1.11.0**。
- **上一个版本**：原 `apet` 仓库中的“龙娘桌宠”完整代码保留在 [`previous-version`](https://github.com/Rcarbon010/apet/tree/previous-version) 分支，历史提交仍可从 Git 记录中查看。

查看旧版：

```powershell
git switch previous-version
```

查看新版：

```powershell
git switch main
```

当前版本的主要更新包括：任务状态与完成提醒优化、会话与动效修复、Codex 联动与额度统计修复、托盘额度与 Token 成本核算改进，以及 Windows 安装迁移和兼容性更新。

## 平台说明

- **Windows x64**：主要支持平台，安装包包含运行环境，无需单独安装 Python。
- **Linux**：仓库提供 niri / KDE 适配源码，运行方式见 [Linux 说明](docs/LINUX.md) 和 [KDE 说明](docs/KDE.md)；Linux 预览包由社区维护。
- **macOS**：社区有独立适配版本，本仓库不发布 macOS 安装包。

## 来源与许可

本项目基于 [Wunsch2048/codex-bailong-desktop-pet](https://github.com/Wunsch2048/codex-bailong-desktop-pet) 的 v1.11.0 源码快照整理；上游项目的角色形象、动作和基础程序来源于 [jingh12312-rgb/bailong-desktop-pet](https://github.com/jingh12312-rgb/bailong-desktop-pet)。

原有的来源与授权说明已完整保留，请阅读 [NOTICE.md](NOTICE.md)、[原素材说明](docs/upstream/ASSETS.md) 和相关组件许可证。本项目未统一采用 MIT 或其它单一开源许可证；公开可见不等于可自由商用或不受限制地再分发，使用、改编或再分发前请先确认相应授权范围。

本项目是独立第三方程序，与 OpenAI、Codex 官方无隶属关系。

## 相关文档

- [完整使用说明](docs/使用说明.md)
- [开发与构建](docs/DEVELOPMENT.md)
- [版本记录](docs/releases)
- [旧版专项记录](docs/archive)
- [WSL 接入](docs/WSL.md)
- [上游素材说明 v0.4.1](docs/upstream/ASSETS-v0.4.1.md)
