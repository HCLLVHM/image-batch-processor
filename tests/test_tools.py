# -*- coding: utf-8 -*-
"""tools/ 下脚本的单元测试（只依赖标准库 + Pillow）。

运行：
    python -m unittest discover -s tests -v
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import labelme2yolo  # noqa: E402
import split_dataset  # noqa: E402


def _tmpdir(prefix):
    """受限沙箱里 tempfile.mkdtemp 建的目录可能不可写（权限位），这里允许用 IMGPROC_TEST_TMP 指定基目录。"""
    base = os.environ.get("IMGPROC_TEST_TMP")
    if base:
        d = Path(base) / f"{prefix}{uuid.uuid4().hex[:8]}"
        d.mkdir(parents=True)
        return d
    return Path(tempfile.mkdtemp(prefix=prefix))


def _make_image(path: Path, size=(200, 100)):
    from PIL import Image
    Image.new("RGB", size, (10, 20, 30)).save(path)


class LabelmeToYoloTest(unittest.TestCase):
    def setUp(self):
        # 不用 TemporaryDirectory：某些沙箱/受限环境清理时会 chmod 失败
        self.root = _tmpdir("imgproc_test_")
        (self.root / "classes.txt").write_text("earphone\n", encoding="utf-8")
        self.images = self.root / "images"
        self.images.mkdir()

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_rectangle_is_normalised(self):
        _make_image(self.images / "a.jpg", (200, 100))
        payload = {
            "imageWidth": 200,
            "imageHeight": 100,
            "shapes": [{
                "label": "earphone",
                "shape_type": "rectangle",
                "points": [[50, 25], [150, 75]],
            }],
        }
        (self.images / "a.json").write_text(json.dumps(payload), encoding="utf-8")

        lines, skipped = labelme2yolo.shapes_to_yolo(payload["shapes"], {"earphone": 0}, 200, 100)

        self.assertEqual(skipped, [])
        self.assertEqual(len(lines), 1)
        cid, cx, cy, w, h = lines[0].split()
        self.assertEqual(cid, "0")
        self.assertAlmostEqual(float(cx), 0.5, places=5)
        self.assertAlmostEqual(float(cy), 0.5, places=5)
        self.assertAlmostEqual(float(w), 0.5, places=5)
        self.assertAlmostEqual(float(h), 0.5, places=5)

    def test_unknown_label_is_skipped_not_crashing(self):
        shapes = [{"label": "wrong", "shape_type": "rectangle", "points": [[0, 0], [10, 10]]}]
        lines, skipped = labelme2yolo.shapes_to_yolo(shapes, {"earphone": 0}, 100, 100)
        self.assertEqual(lines, [])
        self.assertEqual(skipped, ["wrong"])

    def test_non_rectangle_is_skipped(self):
        shapes = [{"label": "earphone", "shape_type": "polygon", "points": [[0, 0], [10, 10], [5, 5]]}]
        lines, skipped = labelme2yolo.shapes_to_yolo(shapes, {"earphone": 0}, 100, 100)
        self.assertEqual(lines, [])
        self.assertEqual(skipped, ["earphone"])

    def test_reversed_points_are_sorted(self):
        shapes = [{"label": "earphone", "shape_type": "rectangle", "points": [[150, 75], [50, 25]]}]
        lines, _ = labelme2yolo.shapes_to_yolo(shapes, {"earphone": 0}, 200, 100)
        _, cx, cy, w, h = lines[0].split()
        self.assertAlmostEqual(float(cx), 0.5, places=5)
        self.assertAlmostEqual(float(w), 0.5, places=5)


class SplitDatasetTest(unittest.TestCase):
    def test_pairs_stay_together(self):
        root = _tmpdir("imgproc_split_")
        try:
            (root / "images").mkdir()
            (root / "labels").mkdir()
            for i in range(10):
                _make_image(root / "images" / f"{i:02d}.jpg")
                (root / "labels" / f"{i:02d}.txt").write_text("0 0.5 0.5 0.2 0.2\n", encoding="utf-8")

            # 用真实脚本的 main()：构造 argv
            argv = ["split_dataset.py", "--root", str(root), "--ratio", "0.8", "--seed", "1"]
            old = sys.argv
            sys.argv = argv
            try:
                split_dataset.main()
            finally:
                sys.argv = old

            train_imgs = sorted(p.name for p in (root / "images" / "train").iterdir())
            val_imgs = sorted(p.name for p in (root / "images" / "val").iterdir())
            train_lbls = sorted(p.name for p in (root / "labels" / "train").iterdir())
            val_lbls = sorted(p.name for p in (root / "labels" / "val").iterdir())

            self.assertEqual(len(train_imgs), 8)
            self.assertEqual(len(val_imgs), 2)
            self.assertEqual([p.replace(".jpg", ".txt") for p in train_imgs], train_lbls)
            self.assertEqual([p.replace(".jpg", ".txt") for p in val_imgs], val_lbls)
            self.assertTrue((root / "data.yaml").exists())
        finally:
            shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
