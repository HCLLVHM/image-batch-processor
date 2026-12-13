#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 LabelMe 标注的 JSON 转成 YOLO 检测格式的 txt。

用法：
    python tools/labelme2yolo.py --images dataset/examples/images --out dataset/examples/labels

约定：
  * 每张图 <name>.jpg 对应一个 <name>.json（LabelMe 保存的格式）
  * json 里的 shape_type 为 rectangle，points 是左上/右下角
  * 只导出 classes.txt 里已声明的类别，其余类别跳过并提示
  * 输出 <name>.txt，每行 "class_id cx cy w h"，坐标归一化到 0~1
"""
import argparse
import json
import os
from pathlib import Path

IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def load_classes(dataset_dir):
    """读取 classes.txt，返回 {类别名: 索引}。"""
    path = Path(dataset_dir) / "classes.txt"
    if not path.exists():
        raise SystemExit(f"找不到 {path}，请先创建 classes.txt（每行一个类别名）")
    names = [line.strip() for line in path.read_text(encoding="utf-8").splitlines()]
    return {name: i for i, name in enumerate(names) if name}


def shapes_to_yolo(shapes, class_map, width, height):
    lines, skipped = [], []
    for sh in shapes:
        if sh.get("shape_type") != "rectangle":
            skipped.append(sh.get("label", "?"))
            continue
        label = sh.get("label")
        if label not in class_map:
            skipped.append(label)
            continue
        pts = sh.get("points") or []
        if len(pts) < 2:
            skipped.append(label)
            continue
        (x1, y1), (x2, y2) = pts[0], pts[1]
        x1, x2 = sorted((x1, x2))
        y1, y2 = sorted((y1, y2))
        cx = (x1 + x2) / 2.0 / width
        cy = (y1 + y2) / 2.0 / height
        w = (x2 - x1) / width
        h = (y2 - y1) / height
        lines.append(f"{class_map[label]} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}")
    return lines, skipped


def main():
    ap = argparse.ArgumentParser(description="LabelMe rectangle -> YOLO txt")
    ap.add_argument("--images", required=True, help="图片与同名 json 所在目录")
    ap.add_argument("--out", required=True, help="YOLO txt 输出目录")
    ap.add_argument("--dataset", default=None, help="含 classes.txt 的数据集根目录，默认取 --images 的上一级")
    args = ap.parse_args()

    img_dir = Path(args.images)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    class_map = load_classes(args.dataset or img_dir.parent)

    count, boxes, skipped_labels = 0, 0, set()
    for img in sorted(img_dir.iterdir()):
        if img.suffix.lower() not in IMG_EXT:
            continue
        js = img.with_suffix(".json")
        if not js.exists():
            continue
        data = json.loads(js.read_text(encoding="utf-8"))
        width = data.get("imageWidth")
        height = data.get("imageHeight")
        if not width or not height:
            try:
                from PIL import Image
                with Image.open(img) as im:
                    width, height = im.size
            except Exception as exc:  # noqa: BLE001
                print(f"跳过 {img.name}: 无法读取尺寸 ({exc})")
                continue
        lines, skipped = shapes_to_yolo(data.get("shapes", []), class_map, width, height)
        skipped_labels.update(s for s in skipped if s)
        (out_dir / (img.stem + ".txt")).write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
        count += 1
        boxes += len(lines)

    print(f"完成：{count} 张图，{boxes} 个框 -> {out_dir}")
    if skipped_labels:
        print("未导出（类别未在 classes.txt 声明，或不是 rectangle）：" + "、".join(sorted(skipped_labels)))


if __name__ == "__main__":
    main()
