# Changelog

格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## [15.28] - 2026-12-18

### 发布
- 当前最新 Windows Lite 版已发布到 [GitHub Releases v15.28](https://github.com/HCLLVHM/image-batch-processor/releases/tag/v15.28)：[ImgProc_V15.28_Multi_Lite.exe](https://github.com/HCLLVHM/image-batch-processor/releases/download/v15.28/ImgProc_V15.28_Multi_Lite.exe)（75,774,897 字节，SHA-256 `126d6253deef2144250868b3938ea0b01ed2d8f6ca0b6f9021aebf8ba1f497df`）。
- AI 完整版已发布到 [GitHub Releases v15.28](https://github.com/HCLLVHM/image-batch-processor/releases/tag/v15.28)：[ImgProc_V15.28_Multi_AI.zip](https://github.com/HCLLVHM/image-batch-processor/releases/download/v15.28/ImgProc_V15.28_Multi_AI.zip)（915,999,215 字节，SHA-256 `deffe57440e098c83eb41f04a81b2d044031052f8aa74c157b8e03e76c981660`），包含 AI 模型依赖，解压后运行。
- V15.28 为当前最新发行构建；本仓库源码仍对应 v1.0.0 公开基线。

## [Unreleased]

### 变更
- 完善发布工作流：推送 `v*` 标签或手动触发，一次完成测试、Lite 打包、生成 `ImgProc-Lite-<tag>.zip` 与 `SHA256SUMS.txt`，并创建 GitHub Release（手动触发默认草稿）

## [1.0.0] - 2026-12-13

首次公开发布。

### 发布
- Windows Lite 版已发布到 [GitHub Releases v1.0.0](https://github.com/HCLLVHM/image-batch-processor/releases/tag/v1.0.0)：`ImgProc-Lite-v1.0.0.zip`、`SHA256SUMS.txt`

### 新增
- 单文件 Tkinter 图形界面，三语（中文 / English / Tiếng Việt）
- 尺寸：目标尺寸、百分比缩放、旋转、背景色填充
- 裁切：5 种裁切策略、居中裁切、手动框选、AI 智能裁切（YOLO + SAM）
- 增强：亮度 / 对比度 / 饱和度 / 圆角 / 描边 / 水印
- 输出：格式转换（jpg / png / webp / bmp / tif），覆盖原图前自动备份
- 批量：递归子文件夹、多线程并发、同名冲突检测与自动改名、失败清单
- 体验：参数预设、暗黑模式、实时日志与速度估算、处理中可停止
- 云端 AI 精修（可选）：Gemini / OpenAI 兼容接口，密钥用 Windows DPAPI 加密存储，支持单批与每日费用上限
- 文档：`docs/使用说明.md`、`docs/模型训练.md`
- 工具：`tools/labelme2yolo.py`、`tools/split_dataset.py`、`tools/train_yolo.py`

### 已知限制
- AI 裁切需要自行下载模型权重，仓库不附带（体积原因）
- 预编译 exe 仅提供 Lite 版，AI 相关功能需从源码运行
