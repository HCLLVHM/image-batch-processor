# Image Batch Processor

A desktop tool that batch-processes product / part / mock-up photos: resize, crop, enhance, watermark and convert
hundreds or thousands of images in one run. All core algorithms run locally; optionally plug in YOLO + SAM for
AI-powered cropping.

Single-file Python + Tkinter app. UI is available in **Chinese / English / Tiếng Việt**.

[![CI](https://github.com/HCLLVHM/image-batch-processor/actions/workflows/ci.yml/badge.svg)](https://github.com/HCLLVHM/image-batch-processor/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Release](https://img.shields.io/badge/Release-V15.28-2ea44f?style=flat-square)](https://github.com/HCLLVHM/image-batch-processor/releases/tag/v15.28)

Project page: [www.labdrop.top/image-batch-processor.html](https://www.labdrop.top/image-batch-processor.html) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

> 中文说明见 [README.md](README.md)

<p align="center"><img src="docs/screenshots/main.png" alt="Main window" width="100%" /></p>
<p align="center"><sub>Main window: parameters on the left (size / crop / rotate / scale / manual crop), live preview on the right, one-click batch run at the bottom</sub></p>

## Features

| Area | What it does |
| --- | --- |
| Resize | Target size (e.g. 800x800), percentage scaling, rotation, background colour fill |
| Crop | 5 crop strategies, centre crop, manual box selection, AI crop (YOLO detect + SAM segment) |
| Enhance | Brightness, contrast, saturation, rounded corners, outline |
| Output | Watermark, format conversion (jpg / png / webp / bmp / tif) |
| Batch | Recursive subfolders, multithreading, name-conflict detection with auto rename |
| UX | Presets, dark mode, 3 languages, live log, stop-and-resume |

## Quick start

### Download (recommended for most users)

Grab the latest Windows Lite and AI builds **V15.28** from [GitHub Releases v15.28](https://github.com/HCLLVHM/image-batch-processor/releases/tag/v15.28):

- [ImgProc_V15.28_Multi_Lite.exe](https://github.com/HCLLVHM/image-batch-processor/releases/download/v15.28/ImgProc_V15.28_Multi_Lite.exe) (about 72 MB) — run it directly; no Python installation required.
- [ImgProc_V15.28_Multi_AI.zip](https://github.com/HCLLVHM/image-batch-processor/releases/download/v15.28/ImgProc_V15.28_Multi_AI.zip) (about 916 MB) — full AI edition, includes the model dependencies for AI cropping; unzip and run.
- [SHA256SUMS.txt](https://github.com/HCLLVHM/image-batch-processor/releases/download/v15.28/SHA256SUMS.txt) — SHA-256 checksums for the release files.
- The older v1.0.0 build remains available on [GitHub Releases v1.0.0](https://github.com/HCLLVHM/image-batch-processor/releases/tag/v1.0.0).

The Lite build covers the built-in local processing features. For ready-to-use AI cropping, download the AI edition bundle (about 916 MB, unzip and run), or run from source with your own YOLO + SAM weights.

### Run from source

```bash
# Python 3.10+
pip install -r requirements.txt
python imgproc.py
```

On Windows you can also double-click `run.bat`.

> No prebuilt executable is committed to this repository; the release above is published by GitHub Actions. Prebuilt releases such as V15.28 are uploaded by the **Publish Prebuilt Release** workflow (triggered from `release-prebuilt/**` branches); other versions can still be built from source by pushing a `v*` tag (except `v15.*`) or running **Build Lite Executable** manually (artifact only by default; enable `create_release` to create a Release, draft by default). You can also follow the Building section below to build locally.

## Documentation

- [Usage guide](docs/使用说明.md) (Chinese) — startup options, full workflow, settings, cloud AI, config files, FAQ
- [Model training & deployment](docs/模型训练.md) (Chinese) — annotate, split, train a custom YOLO model and deploy it

## Optional: AI cropping

No model files ship with this repo (they are too large). To enable AI cropping, download the weights and put them
**next to the program** (same folder as `imgproc.py` or the exe). The app scans that folder for `*.pt` / `*.pth`
at startup:

| Model | Purpose | Source |
| --- | --- | --- |
| `yolov8n.pt` / `yolov8s.pt` / `yolov8m.pt` | Object detection | https://github.com/ultralytics/ultralytics |
| `sam_vit_b_01ec64.pth` / `mobile_sam.pt` | Fine segmentation | https://github.com/facebookresearch/segment-anything |

Then install the optional dependencies:

```bash
pip install ultralytics
pip install torch torchvision
pip install git+https://github.com/facebookresearch/segment-anything.git
```

Without them the app still starts fine and silently falls back to image-library / colour-difference heuristics.

Generic COCO weights only know 80 everyday classes and often mis-frame a specific product. See
[Model training & deployment](docs/模型训练.md) to train a dedicated model. A minimal runnable example dataset
lives in `dataset/examples/`.

## Building

Two PyInstaller specs are provided:

- `Lite.spec` — basic image processing only, small and fast
- `AI.spec` — bundles torch / ultralytics / segment-anything, large

```bash
pyinstaller Lite.spec
pyinstaller AI.spec
```

Output goes to `dist/` (git-ignored). The Lite spec produces `dist/ImgProc_Lite.exe`; pushing a `v*` tag (except `v15.*`) or running the **Build Lite Executable** workflow in GitHub Actions builds and publishes the zip archive with `SHA256SUMS.txt`.

## Configuration files

Runtime presets and UI settings are stored in the user home directory (never in the repo):

- `~/.imgtool_presets_v130.json`
- `~/.imgtool_sizes_v130.json`
- `~/.imgtool_config_v130.json`
- `~/.imgtool_library_v130.json`

The cloud AI-refine API key is encrypted with Windows DPAPI and stored as `.imgproc_ai_secret` next to the program.

## Repository layout

```
imgproc.py            main program (single file, ~3800 lines)
run.bat               Windows launcher
requirements.txt      dependencies
icon.ico              application icon
Lite.spec             PyInstaller Lite build config
AI.spec               PyInstaller full build config
docs/                 usage guide, model training guide
tools/                labelme2yolo.py / split_dataset.py / train_yolo.py
dataset/examples/     demo dataset (3 images + YOLO labels)
```

## License

Source code is released under the **MIT** license — see [LICENSE](LICENSE).

Note: the optional [ultralytics](https://github.com/ultralytics/ultralytics) dependency (YOLOv8) is **AGPL-3.0**,
and so are its pretrained weights; Segment Anything is Apache-2.0. Evaluate the AGPL obligations before distributing
a build that includes YOLO. Local use is unaffected.
