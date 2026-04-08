"""
药品检测数据标注辅助脚本

支持功能:
- 图片浏览和点击标注界面
- Bounding box 绘制和标签输入
- VOC/COCO/YOLO 格式导出
- 标注进度保存和加载
"""

import os
import sys
import json
import shutil
import argparse
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Tuple, Any

import cv2
import numpy as np

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


# ============== 标注数据结构 ==============

class BoundingBox:
    """Bounding Box 数据结构"""

    def __init__(self, x1: int, y1: int, x2: int, y2: int, label: str = ""):
        self.x1 = max(0, min(x1, x2))
        self.y1 = max(0, min(y1, y2))
        self.x2 = x2 if x2 > x1 else x1
        self.y2 = y2 if y2 > y1 else y1
        self.label = label

    @property
    def width(self) -> int:
        return self.x2 - self.x1

    @property
    def height(self) -> int:
        return self.y2 - self.y1

    @property
    def center_x(self) -> float:
        return (self.x1 + self.x2) / 2

    @property
    def center_y(self) -> float:
        return (self.y1 + self.y2) / 2

    def to_dict(self) -> Dict[str, Any]:
        return {
            "x1": self.x1,
            "y1": self.y1,
            "x2": self.x2,
            "y2": self.y2,
            "label": self.label,
            "width": self.width,
            "height": self.height
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "BoundingBox":
        return cls(
            x1=data["x1"],
            y1=data["y1"],
            x2=data["x2"],
            y2=data["y2"],
            label=data.get("label", "")
        )


class Annotation:
    """单张图片的标注数据"""

    def __init__(self, image_path: str):
        self.image_path = image_path
        self.boxes: List[BoundingBox] = []
        self.width: int = 0
        self.height: int = 0
        self.checked: bool = False

    def add_box(self, box: BoundingBox):
        self.boxes.append(box)

    def remove_box(self, index: int):
        if 0 <= index < len(self.boxes):
            self.boxes.pop(index)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "image_path": self.image_path,
            "width": self.width,
            "height": self.height,
            "boxes": [box.to_dict() for box in self.boxes],
            "checked": self.checked
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Annotation":
        anno = cls(data["image_path"])
        anno.width = data.get("width", 0)
        anno.height = data.get("height", 0)
        anno.checked = data.get("checked", False)
        for box_data in data.get("boxes", []):
            anno.boxes.append(BoundingBox.from_dict(box_data))
        return anno


# ============== 标注管理器 ==============

class AnnotationManager:
    """标注进度管理器"""

    def __init__(self, output_dir: str = "dataset/annotations"):
        self.output_dir = Path(output_dir)
        self.annotations: Dict[str, Annotation] = {}
        self.progress_file = self.output_dir / "progress.json"
        self.logger = logging.getLogger(__name__)

    def load_progress(self) -> bool:
        """加载已有标注进度"""
        if self.progress_file.exists():
            try:
                with open(self.progress_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    for img_path, anno_data in data.items():
                        self.annotations[img_path] = Annotation.from_dict(anno_data)
                self.logger.info(f"已加载 {len(self.annotations)} 张图片的标注进度")
                return True
            except Exception as e:
                self.logger.warning(f"加载标注进度失败: {e}")
        return False

    def save_progress(self):
        """保存标注进度"""
        self.output_dir.mkdir(parents=True, exist_ok=True)
        data = {img_path: anno.to_dict() for img_path, anno in self.annotations.items()}
        with open(self.progress_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        self.logger.info(f"已保存 {len(self.annotations)} 张图片的标注进度")

    def get_annotation(self, image_path: str) -> Annotation:
        """获取或创建标注对象"""
        if image_path not in self.annotations:
            self.annotations[image_path] = Annotation(image_path)
        return self.annotations[image_path]

    def get_statistics(self) -> Dict[str, int]:
        """获取标注统计信息"""
        total = len(self.annotations)
        annotated = sum(1 for a in self.annotations.values() if a.checked and a.boxes)
        return {
            "total_images": total,
            "annotated_images": annotated,
            "total_boxes": sum(len(a.boxes) for a in self.annotations.values())
        }


# ============== 标注工具类 ==============

class AnnotationTool:
    """标注工具主类"""

    def __init__(
        self,
        image_dir: str,
        output_dir: str = "dataset/annotations",
        labels: Optional[List[str]] = None,
        export_format: str = "yolo"
    ):
        self.logger = logging.getLogger(__name__)
        self.image_dir = Path(image_dir)
        self.output_dir = Path(output_dir)
        self.labels = labels or ["drug"]
        self.export_format = export_format

        # 获取图片列表
        self.image_extensions = {".jpg", ".jpeg", ".png", ".bmp"}
        self.images = sorted([
            f for f in self.image_dir.iterdir()
            if f.suffix.lower() in self.image_extensions
        ])

        if not self.images:
            raise ValueError(f"图片目录 {image_dir} 中没有找到图片")

        self.current_index = 0
        self.manager = AnnotationManager(output_dir)
        self.manager.load_progress()

        # 鼠标状态
        self.drawing = False
        self.start_point = (0, 0)
        self.current_box: Optional[BoundingBox] = None

        # 窗口设置
        self.window_name = "药品标注工具"
        self.current_label_index = 0

    def _mouse_callback(self, event, x, y, flags, param):
        """鼠标回调函数"""
        if event == cv2.EVENT_LBUTTONDOWN:
            self.drawing = True
            self.start_point = (x, y)

        elif event == cv2.EVENT_MOUSEMOVE:
            if self.drawing:
                self.current_box = BoundingBox(
                    self.start_point[0], self.start_point[1], x, y,
                    self.labels[self.current_label_index]
                )

        elif event == cv2.EVENT_LBUTTONUP:
            self.drawing = False
            if self.current_box and self.current_box.width > 5 and self.current_box.height > 5:
                anno = self.manager.get_annotation(str(self.images[self.current_index]))
                anno.add_box(self.current_box)
            self.current_box = None

    def _draw_box(self, image: np.ndarray, box: BoundingBox, color: Tuple[int, int, int]):
        """绘制 bounding box"""
        x1, y1, x2, y2 = box.x1, box.y1, box.x2, box.y2
        cv2.rectangle(image, (x1, y1), (x2, y2), color, 2)

        # 绘制标签背景
        label = box.label
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 0.5
        thickness = 1
        (text_width, text_height), _ = cv2.getTextSize(label, font, font_scale, thickness)

        cv2.rectangle(
            image,
            (x1, y1 - text_height - 10),
            (x1 + text_width + 10, y1),
            color,
            -1
        )
        cv2.putText(
            image, label,
            (x1 + 5, y1 - 5),
            font, font_scale, (255, 255, 255), thickness
        )

    def _render_image(self) -> np.ndarray:
        """渲染当前图片及标注"""
        image_path = self.images[self.current_index]
        image = cv2.imread(str(image_path))
        if image is None:
            return np.zeros((600, 800, 3), dtype=np.uint8)

        anno = self.manager.get_annotation(str(image_path))
        anno.width = image.shape[1]
        anno.height = image.shape[0]

        # 绘制已有标注
        colors = {
            "drug": (0, 255, 0),
        }
        default_color = (0, 255, 0)
        for box in anno.boxes:
            color = colors.get(box.label, default_color)
            self._draw_box(image, box, color)

        # 绘制当前正在绘制的 box
        if self.current_box:
            self._draw_box(image, self.current_box, (0, 255, 255))

        # 绘制顶部信息栏
        info_height = 50
        info_bar = np.zeros((info_height, image.shape[1], 3), dtype=np.uint8) + 30
        current_label = self.labels[self.current_label_index]

        font = cv2.FONT_HERSHEY_SIMPLEX
        cv2.putText(info_bar, f"图片: {image_path.name}", (10, 30), font, 0.6, (255, 255, 255), 1)
        cv2.putText(
            info_bar,
            f"标注: {len(anno.boxes)} | 当前标签: {current_label}",
            (image.shape[1] - 350, 30), font, 0.6, (255, 255, 255), 1
        )
        image = np.vstack([info_bar, image])

        # 绘制底部操作提示
        hint_height = 40
        hint_bar = np.zeros((hint_height, image.shape[1], 3), dtype=np.uint8) + 50
        hints = "←/→导航 | 1-9选择标签 | d删除最后一个 | c完成标注 | s保存 | e导出 | q退出"
        cv2.putText(hint_bar, hints, (10, 25), font, 0.45, (200, 200, 200), 1)
        image = np.vstack([image, hint_bar])

        return image

    def run(self):
        """运行标注工具"""
        cv2.namedWindow(self.window_name)
        cv2.setMouseCallback(self.window_name, self._mouse_callback)

        self.logger.info(f"开始标注，共 {len(self.images)} 张图片")

        while True:
            image = self._render_image()
            cv2.imshow(self.window_name, image)

            key = cv2.waitKey(1) & 0xFF

            if key == ord("q"):
                break

            elif key == ord("s"):
                self.manager.save_progress()
                cv2.displayOverlay(self.window_name, "已保存!", 2000)

            elif key in (81, 83):  # 左箭头或 a
                self.current_index = max(0, self.current_index - 1)

            elif key in (82, 87):  # 右箭头或 d
                self.current_index = min(len(self.images) - 1, self.current_index + 1)

            elif key == ord("c"):
                anno = self.manager.get_annotation(str(self.images[self.current_index]))
                anno.checked = True
                self.current_index = min(len(self.images) - 1, self.current_index + 1)
                cv2.displayOverlay(self.window_name, "图片已标记为完成!", 1500)

            elif key == ord("d"):
                anno = self.manager.get_annotation(str(self.images[self.current_index]))
                if anno.boxes:
                    anno.remove_box(len(anno.boxes) - 1)

            elif 49 <= key <= 57:  # 数字键 1-9
                label_index = key - 49
                if label_index < len(self.labels):
                    self.current_label_index = label_index

            elif key == ord("e"):
                self._export_annotations()
                cv2.displayOverlay(self.window_name, "已导出!", 2000)

        self.manager.save_progress()
        cv2.destroyAllWindows()
        stats = self.manager.get_statistics()
        self.logger.info(f"标注完成! 统计: {stats}")

    def _export_annotations(self):
        """导出标注数据"""
        self.output_dir.mkdir(parents=True, exist_ok=True)

        if self.export_format == "yolo":
            self._export_yolo()
        elif self.export_format == "voc":
            self._export_voc()
        elif self.export_format == "coco":
            self._export_coco()

        self.logger.info(f"已导出 {self.export_format.upper()} 格式标注")

    def _export_yolo(self):
        """导出 YOLO 格式"""
        labels_dir = self.output_dir / "labels"
        labels_dir.mkdir(exist_ok=True)

        for img_path, anno in self.manager.annotations.items():
            if not anno.boxes:
                continue

            img_file = Path(img_path)
            label_file = labels_dir / f"{img_file.stem}.txt"

            with open(label_file, "w", encoding="utf-8") as f:
                for box in anno.boxes:
                    # YOLO 格式: class_id center_x center_y width height (归一化到 0-1)
                    class_id = 0  # 只有一个类别 drug
                    cx = box.center_x / anno.width
                    cy = box.center_y / anno.height
                    w = box.width / anno.width
                    h = box.height / anno.height

                    f.write(f"{class_id} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}\n")

    def _export_voc(self):
        """导出 VOC XML 格式"""
        annotations_dir = self.output_dir / "annotations"
        annotations_dir.mkdir(exist_ok=True)

        for img_path, anno in self.manager.annotations.items():
            if not anno.boxes:
                continue

            img_file = Path(img_path)

            xml_content = f"""<?xml version="1.0" encoding="UTF-8"?>
<annotation>
    <folder>{img_file.parent.name}</folder>
    <filename>{img_file.name}</filename>
    <path>{img_path}</path>
    <source>
        <database>Pharmacy Shelf Alert</database>
    </source>
    <size>
        <width>{anno.width}</width>
        <height>{anno.height}</height>
        <depth>3</depth>
    </size>
    <segmented>0</segmented>
"""
            for box in anno.boxes:
                xml_content += f"""    <object>
        <name>{box.label}</name>
        <pose>Unspecified</pose>
        <truncated>0</truncated>
        <difficult>0</difficult>
        <bndbox>
            <xmin>{box.x1}</xmin>
            <ymin>{box.y1}</ymin>
            <xmax>{box.x2}</xmax>
            <ymax>{box.y2}</ymax>
        </bndbox>
    </object>
"""
            xml_content += "</annotation>\n"

            xml_file = annotations_dir / f"{img_file.stem}.xml"
            with open(xml_file, "w", encoding="utf-8") as f:
                f.write(xml_content)

    def _export_coco(self):
        """导出 COCO JSON 格式"""
        coco_data = {
            "info": {
                "description": "Pharmacy Shelf Alert Dataset",
                "version": "1.0",
                "year": datetime.now().year,
                "date_created": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            },
            "licenses": [],
            "images": [],
            "annotations": [],
            "categories": [
                {
                    "id": 1,
                    "name": "drug",
                    "supercategory": "object"
                }
            ]
        }

        annotation_id = 1
        for img_id, (img_path, anno) in enumerate(self.manager.annotations.items(), 1):
            if not anno.boxes:
                continue

            img_file = Path(img_path)
            coco_data["images"].append({
                "id": img_id,
                "file_name": img_file.name,
                "path": img_path,
                "width": anno.width,
                "height": anno.height
            })

            for box in anno.boxes:
                coco_data["annotations"].append({
                    "id": annotation_id,
                    "image_id": img_id,
                    "category_id": 1,
                    "bbox": [box.x1, box.y1, box.width, box.height],
                    "area": box.width * box.height,
                    "iscrowd": 0,
                    "bbox_mode": 1  # XYWH_ABS
                })
                annotation_id += 1

        coco_file = self.output_dir / "annotations.json"
        with open(coco_file, "w", encoding="utf-8") as f:
            json.dump(coco_data, f, ensure_ascii=False, indent=2)


# ============== 命令行接口 ==============

def parse_args():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(
        description="药品检测数据标注工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 启动标注工具
  python scripts/annotate.py --image-dir data/raw_images

  # 指定输出目录和标签
  python scripts/annotate.py --image-dir data/images --output-dir dataset/annos --labels drug box

  # 导出为 VOC 格式
  python scripts/annotate.py --export-format voc --output-dir dataset/annos

  # 导出为 COCO 格式
  python scripts/annotate.py --export-format coco --output-dir dataset/annos

操作说明:
  ← / →    : 切换上/下一张图片
  1-9      : 选择当前标签类型
  d        : 删除最后一个标注框
  c        : 标记当前图片为已完成
  s        : 保存进度
  e        : 导出所有标注
  q        : 退出（会自动保存）
        """
    )

    parser.add_argument(
        "--image-dir", "-i",
        type=str,
        default="data/raw_images",
        help="图片目录路径 (默认: data/raw_images)"
    )

    parser.add_argument(
        "--output-dir", "-o",
        type=str,
        default="dataset/annotations",
        help="输出目录路径 (默认: dataset/annotations)"
    )

    parser.add_argument(
        "--labels", "-l",
        nargs="+",
        default=["drug"],
        help="标签列表 (默认: drug)"
    )

    parser.add_argument(
        "--export-format", "-f",
        type=str,
        choices=["yolo", "voc", "coco"],
        default="yolo",
        help="导出格式 (默认: yolo)"
    )

    parser.add_argument(
        "--export-only",
        action="store_true",
        help="仅导出已有标注，不启动标注工具"
    )

    parser.add_argument(
        "--stats",
        action="store_true",
        help="显示标注统计信息"
    )

    return parser.parse_args()


def setup_logging():
    """设置日志"""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )


def main():
    """主函数"""
    setup_logging()
    args = parse_args()
    logger = logging.getLogger(__name__)

    try:
        # 如果只是查看统计
        if args.stats:
            manager = AnnotationManager(args.output_dir)
            manager.load_progress()
            stats = manager.get_statistics()
            print(f"\n标注统计:")
            print(f"  总图片数: {stats['total_images']}")
            print(f"  已标注数: {stats['annotated_images']}")
            print(f"  总标注框: {stats['total_boxes']}")
            return

        # 如果只是导出
        if args.export_only:
            tool = AnnotationTool(
                image_dir=args.image_dir,
                output_dir=args.output_dir,
                labels=args.labels,
                export_format=args.export_format
            )
            tool._export_annotations()
            logger.info("导出完成!")
            return

        # 启动标注工具
        tool = AnnotationTool(
            image_dir=args.image_dir,
            output_dir=args.output_dir,
            labels=args.labels,
            export_format=args.export_format
        )
        tool.run()

    except ValueError as e:
        logger.error(f"参数错误: {e}")
        sys.exit(1)
    except Exception as e:
        logger.error(f"发生错误: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
