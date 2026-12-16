# 贡献指南

## 报告问题

请使用 [issue 模板](https://github.com/HCLLVHM/image-batch-processor/issues/new/choose)，并尽量附上：

- 程序版本（标题栏）与运行方式（exe / 源码 / run.bat）
- Windows 版本与 Python 版本（源码运行时）
- 复现步骤、期望结果、实际结果
- 报错文本或 `failed_*.txt` 里的失败清单

## 开发环境

```bash
git clone https://github.com/HCLLVHM/image-batch-processor.git
cd image-batch-processor
python -m venv .venv
.venv\Scripts\activate        # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python imgproc.py
```

AI 相关功能需要额外依赖，见 [docs/模型训练.md](docs/模型训练.md)。

## 代码约定

- 保持 `imgproc.py` 单文件可分发的特性：新增依赖必须写进 `requirements.txt` 并做成**可选**（`try/except ImportError`）
- 界面文案走三语字典，中文 / English / Tiếng Việt 三份都要补齐
- 后台线程里不要碰任何 Tk 对象（历史崩溃根因），UI 更新统一回到主线程
- 提交前跑一遍 `python -m compileall -q imgproc.py tools` 和 `python -m unittest discover -s tests -v`

## 提交信息

参考 Conventional Commits：`feat:` / `fix:` / `docs:` / `refactor:` / `chore:`，一句话说清做了什么。

## 许可

提交代码即表示同意以本项目的 MIT 许可发布。
