#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""YOLOv8 训练入口薄封装，省去记参数。

用法：
    python tools/train_yolo.py --data dataset/data.yaml --model yolov8n.pt --epochs 100 --imgsz 960

产物在 runs/detect/<name>/weights/{best.pt,last.pt}，把 best.pt 复制到程序目录即可在 AI 页选中。
"""
import argparse


def main():
    ap = argparse.ArgumentParser(description="train YOLOv8 for imgproc AI crop")
    ap.add_argument("--data", default="dataset/data.yaml", help="数据集配置")
    ap.add_argument("--model", default="yolov8n.pt", help="起点权重（n/s/m/l）")
    ap.add_argument("--epochs", type=int, default=100)
    ap.add_argument("--imgsz", type=int, default=960)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--device", default=None, help="0 表示第一块显卡，cpu 表示纯 CPU")
    ap.add_argument("--name", default="train", help="runs/detect 下的子目录名")
    args = ap.parse_args()

    try:
        from ultralytics import YOLO
    except ImportError:
        raise SystemExit(
            "未安装 ultralytics。先执行：pip install ultralytics\n"
            "注意 ultralytics 为 AGPL-3.0 许可，详见 docs/模型训练.md 第七节。"
        )

    model = YOLO(args.model)
    kwargs = dict(data=args.data, epochs=args.epochs, imgsz=args.imgsz, batch=args.batch, name=args.name)
    if args.device:
        kwargs["device"] = args.device
    results = model.train(**kwargs)

    save_dir = getattr(results, "save_dir", f"runs/detect/{args.name}")
    print(f"\n训练完成，权重目录：{save_dir}/weights/")
    print("把 best.pt 复制到程序同目录，重启程序后在 AI 页选择它即可。")


if __name__ == "__main__":
    main()
