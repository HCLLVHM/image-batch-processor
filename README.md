# 图片批处理器 (Image Batch Processor)

批量处理商品图 / 零件图 / 产品图的桌面工具：一次处理成百上千张，本地算法就能跑，需要更干净的结果时可以接 YOLO + SAM 做智能裁切。

纯 Python + Tkinter 单文件实现，界面支持 **中文 / English / Tiếng Việt**。

> English README: [README.en.md](README.en.md)

[![CI](https://github.com/HCLLVHM/image-batch-processor/actions/workflows/ci.yml/badge.svg)](https://github.com/HCLLVHM/image-batch-processor/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Release](https://img.shields.io/badge/Release-V15.28-2ea44f?style=flat-square)](https://github.com/HCLLVHM/image-batch-processor/releases/tag/v15.28)

项目主页：[www.labdrop.top/image-batch-processor.html](https://www.labdrop.top/image-batch-processor.html) · [更新日志](CHANGELOG.md) · [参与贡献](CONTRIBUTING.md) · [安全问题](SECURITY.md)

<p align="center"><img src="docs/screenshots/main.png" alt="界面截图" width="100%" /></p>
<p align="center"><sub>主界面：左侧是参数区（尺寸 / 裁切 / 旋转 / 缩放 / 手动裁剪），右侧实时预览，底部一键批量处理</sub></p>

## 功能

| 分类 | 能力 |
| --- | --- |
| 尺寸 | 目标尺寸（如 800x800）、按百分比等比缩放、旋转、背景色填充 |
| 裁切 | 5 种裁切策略、居中裁切、手动框选、AI 智能裁切（YOLO 检测 + SAM 分割） |
| 增强 | 亮度、对比度、饱和度、圆角、描边 |
| 输出 | 水印、格式转换（jpg / png / webp / bmp / tif） |
| 批量 | 递归子文件夹、多线程并发、同名冲突检测与自动改名 |
| 体验 | 预设保存、暗黑模式、三语界面、实时日志、断点停止 |

## 快速开始

### 直接下载（推荐普通用户）

前往 [GitHub Releases v15.28](https://github.com/HCLLVHM/image-batch-processor/releases/tag/v15.28) 获取最新 Windows Lite 版与 AI 完整版 **V15.28**：

- [ImgProc_V15.28_Multi_Lite.exe](https://github.com/HCLLVHM/image-batch-processor/releases/download/v15.28/ImgProc_V15.28_Multi_Lite.exe)（约 72 MB）——下载后直接运行，无需安装 Python。
- [ImgProc_V15.28_Multi_AI.zip](https://github.com/HCLLVHM/image-batch-processor/releases/download/v15.28/ImgProc_V15.28_Multi_AI.zip)（约 916 MB）——完整 AI 版，含 AI 裁切所需的模型依赖，解压后运行。
- [SHA256SUMS.txt](https://github.com/HCLLVHM/image-batch-processor/releases/download/v15.28/SHA256SUMS.txt) ——发布文件的 SHA-256 校验值。
- 旧版 v1.0.0 仍保留在 [GitHub Releases v1.0.0](https://github.com/HCLLVHM/image-batch-processor/releases/tag/v1.0.0)。

Lite 版包含基础批量处理功能；需要开箱即用的 AI 智能裁切可下载 AI 版压缩包（约 916 MB，解压后运行），或在源码环境中自行准备 YOLO + SAM 权重。

### 从源码运行

```bash
# 需要 Python 3.10+
pip install -r requirements.txt
python imgproc.py
```

Windows 下也可以直接双击 `run.bat`。

> 仓库不提交预编译的 exe；上方 Release 由 GitHub Actions 发布。V15.28 等预编译版本通过 **Publish Prebuilt Release** 工作流上传（从 `release-prebuilt/**` 分支触发）；其他版本仍可推送 `v*` 标签（`v15.*` 除外）或手动运行 **Build Lite Executable** 从源码构建（默认只生成构建产物，勾选 `create_release` 才会创建 Release，默认草稿）。也可以按下方「打包」章节自行打包。

## 文档

- [使用说明](docs/使用说明.md) —— 四种启动方式、完整操作流程、设置项、AI 精修、配置文件、常见问题
- [模型训练与部署](docs/模型训练.md) —— 标注、切分、训练专用 YOLO 模型，以及放回程序生效的方法

## 可选：AI 智能裁切

仓库里**不包含模型文件**（体积太大）。需要 AI 裁切时，自己下载后放到**程序同目录**
（`imgproc.py` 或 exe 所在目录），程序启动时会自动扫描该目录下的 `*.pt` / `*.pth`：

| 模型 | 用途 | 来源 |
| --- | --- | --- |
| `yolov8n.pt` / `yolov8s.pt` / `yolov8m.pt` | 目标检测 | https://github.com/ultralytics/ultralytics |
| `sam_vit_b_01ec64.pth` / `mobile_sam.pt` | 精细分割 | https://github.com/facebookresearch/segment-anything |

再安装对应依赖：

```bash
pip install ultralytics
pip install torch torchvision
pip install git+https://github.com/facebookresearch/segment-anything.git
```

不装这些依赖、不放模型，程序仍可正常启动，只是 AI 裁切不可用（自动降级到图库 / 色差算法）。

自带通用模型只认 80 类常见物体，遇到具体产品容易框偏；自己训练专用权重见
[模型训练与部署](docs/模型训练.md)。仓库里的 `dataset/examples/` 是可直接跑通格式的最小样例。

## 打包

仓库提供两个 PyInstaller spec：

- `Lite.spec` —— 只含基础图像处理，体积小，启动快
- `AI.spec` —— 完整打包 torch / ultralytics / segment-anything，体积大

```bash
pyinstaller Lite.spec
pyinstaller AI.spec
```

产物在 `dist/`（已加入 .gitignore）。轻量版默认生成 `dist/ImgProc_Lite.exe`；维护者可通过 Actions 的 **Build Lite Executable** 手动工作流生成构建产物，或勾选 `create_release` 自动打包发布版压缩包与 `SHA256SUMS.txt`。

## 配置文件

运行时的预设、尺寸预设、界面配置保存在用户目录（不会写进仓库）：

- `~/.imgtool_presets_v130.json`
- `~/.imgtool_sizes_v130.json`
- `~/.imgtool_config_v130.json`
- `~/.imgtool_library_v130.json`

云端 AI 精修的 API Key 用 Windows DPAPI 加密后存在程序目录的 `.imgproc_ai_secret`，
不进配置文件、不上传。

## 目录结构

```
imgproc.py            主程序（单文件，约 3800 行）
run.bat               Windows 启动脚本
requirements.txt      依赖
icon.ico              图标
Lite.spec             PyInstaller 轻量版打包配置
AI.spec               PyInstaller 完整版打包配置
docs/                 使用说明、模型训练文档
tools/                labelme2yolo.py / split_dataset.py / train_yolo.py
dataset/examples/     演示数据集（3 张图 + YOLO 标注）
.github/              CI 工作流与 issue 模板
```

预编译的 exe 不放进仓库（体积原因）。Windows Lite 与 AI 完整版见 [GitHub Releases v15.28](https://github.com/HCLLVHM/image-batch-processor/releases/tag/v15.28)，旧版见 [v1.0.0 Release](https://github.com/HCLLVHM/image-batch-processor/releases/tag/v1.0.0)；V15 预编译版由 **Publish Prebuilt Release** 工作流发布，其他版本可由推送 `v*` 标签（`v15.*` 除外）或 **Build Lite Executable** 工作流构建。

## 参与贡献

欢迎提交问题与建议：请先阅读 [CONTRIBUTING.md](CONTRIBUTING.md) 与 [SECURITY.md](SECURITY.md)，通过 [Issue 模板](https://github.com/HCLLVHM/image-batch-processor/issues/new/choose) 反馈；变更记录见 [CHANGELOG.md](CHANGELOG.md)。

## License

本项目源码以 **MIT** 发布，见 [LICENSE](LICENSE)。

注意：可选的 AI 依赖 [ultralytics](https://github.com/ultralytics/ultralytics)（YOLOv8）为 **AGPL-3.0**，
其预训练权重同许可；Segment Anything 为 Apache-2.0。
分发含 YOLO 的版本前请自行评估 AGPL 义务，纯本地使用不受影响。
