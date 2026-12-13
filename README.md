# 图片批处理器 (Image Batch Processor)

批量处理商品图 / 零件图 / 产品图的桌面工具：一次处理成百上千张，本地算法就能跑，需要更干净的结果时可以接 YOLO + SAM 做智能裁切。

纯 Python + Tkinter 单文件实现，无需安装、无需联网（AI 功能除外），界面支持 **中文 / English / Tiếng Việt**。

## 功能

| 分类 | 能力 |
| --- | --- |
| 尺寸 | 目标尺寸（如 800x800）、按百分比等比缩放、旋转、背景色填充 |
| 裁切 | 5 种裁切策略、居中裁切、手动框选、AI 智能裁切（YOLO 检测 + SAM 分割） |
| 增强 | 亮度、对比度调节 |
| 输出 | 水印、格式转换（jpg / png / webp / bmp / tif） |
| 批量 | 递归子文件夹、多线程并发、同名冲突检测与自动改名 |
| 体验 | 预设保存、暗黑模式、三语界面、实时日志 |

## 快速开始

```bash
# 1. 环境（Python 3.9+）
pip install -r requirements.txt

# 2. 运行
python imgproc.py
```

Windows 下也可以直接双击 `run.bat`。

## 可选：AI 智能裁切

仓库里**不包含模型文件**（体积太大）。需要 AI 裁切时，自己下载后放到程序目录：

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

不装这些依赖、不放模型，程序仍可正常启动，只是 AI 裁切不可用。

## 打包

仓库提供两个 PyInstaller spec：

- `Lite.spec` —— 只含基础图像处理，体积小，启动快
- `AI.spec` —— 完整打包 torch / ultralytics / segment-anything，体积大

```bash
pyinstaller Lite.spec
pyinstaller AI.spec
```

## 配置文件

运行时的预设、尺寸预设、界面配置保存在用户目录（不会写进仓库）：

- `~/.imgtool_presets_v130.json`
- `~/.imgtool_sizes_v130.json`
- `~/.imgtool_config_v130.json`
- `~/.imgtool_library_v130.json`

## 目录结构

```
imgproc.py        主程序（单文件，约 3800 行）
icon.ico          图标
Lite.spec         PyInstaller 轻量版打包配置
AI.spec           PyInstaller 完整版打包配置
run.bat           Windows 启动脚本
requirements.txt  依赖
```

## License

MIT
