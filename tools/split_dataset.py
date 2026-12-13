#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把平铺的 images/ + labels/ 切分成 YOLO 训练结构。

用法：
    python tools/split_dataset.py --root dataset --ratio 0.8

切分后目录结构：
    dataset/images/train/*.jpg   dataset/images/val/*.jpg
    dataset/labels/train/*.txt   dataset/labels/val/*.txt
    dataset/data.yaml            （path/train/val 指向上面的子目录）

注意：同一张图的图与标注永不分散到 train/val 两侧；用固定 --seed 可复现。
"""
import argparse
import random
import shutil
from pathlib import Path

IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def main():
    ap = argparse.ArgumentParser(description="train/val split for YOLO dataset")
    ap.add_argument("--root", default="dataset", help="数据集根目录，含 images/ 与 labels/")
    ap.add_argument("--ratio", type=float, default=0.8, help="训练集比例，默认 0.8")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--move", action="store_true", help="搬运而不是复制（就地整理时用）")
    args = ap.parse_args()

    root = Path(args.root)
    src_imgs = root / "images"
    src_lbls = root / "labels"
    if not src_imgs.is_dir():
        raise SystemExit(f"找不到 {src_imgs}")

    pairs = []
    for img in sorted(src_imgs.iterdir()):
        if img.suffix.lower() in IMG_EXT:
            lbl = src_lbls / (img.stem + ".txt")
            pairs.append((img, lbl if lbl.exists() else None))
    if not pairs:
        raise SystemExit("images/ 下没有图片")

    random.Random(args.seed).shuffle(pairs)
    cut = max(1, int(len(pairs) * args.ratio))
    buckets = {"train": pairs[:cut], "val": pairs[cut:]}

    for split, items in buckets.items():
        (root / "images" / split).mkdir(parents=True, exist_ok=True)
        (root / "labels" / split).mkdir(parents=True, exist_ok=True)
        for img, lbl in items:
            action = shutil.move if args.move else shutil.copy2
            action(str(img), root / "images" / split / img.name)
            if lbl:
                action(str(lbl), root / "labels" / split / lbl.name)
        print(f"{split}: {len(items)} 张")

    (root / "data.yaml").write_text(
        "path: .\ntrain: images/train\nval: images/val\nnc: 1\nnames: ['earphone']\n",
        encoding="utf-8",
    )
    print(f"已写 {root/'data.yaml'}（nc 与 names 请按你的类别核对）")


if __name__ == "__main__":
    main()
