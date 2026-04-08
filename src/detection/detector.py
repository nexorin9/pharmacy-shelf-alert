"""
YOLOv8 药品检测模型封装
"""
import os
from typing import List, Optional, Union
from pathlib import Path
import numpy as np

import cv2
from ultralytics import YOLO

try:
    from ..models.detection import DetectedBox
except ImportError:
    from models.detection import DetectedBox


# 模型缓存
_model_cache: Optional[YOLO] = None
_cache_model_path: Optional[str] = None


class DrugDetector:
    """YOLOv8 药品检测器"""

    def __init__(self, confidence_threshold: float = 0.25, iou_threshold: float = 0.45):
        """
        初始化检测器

        Args:
            confidence_threshold: 置信度阈值，低于该值的检测结果将被过滤
            iou_threshold: NMS IOU 阈值，用于去除重叠框
        """
        self.confidence_threshold = confidence_threshold
        self.iou_threshold = iou_threshold
        self._model: Optional[YOLO] = None
        self._model_path: Optional[str] = None

    def load_model(self, model_path: Optional[str] = None) -> bool:
        """
        加载 YOLOv8 模型

        Args:
            model_path: 模型路径，如果为 None 则下载预训练模型（yolov8n.pt）

        Returns:
            是否加载成功
        """
        global _model_cache, _cache_model_path

        # 检查缓存
        if _model_cache is not None and _cache_model_path == model_path:
            self._model = _model_cache
            self._model_path = _cache_model_path
            return True

        try:
            if model_path is None:
                # 使用预训练模型（yolov8n.pt - nano版本，下载速度快）
                model_path = "yolov8n.pt"

            # 检查模型文件是否存在
            if not os.path.exists(model_path):
                # 如果是相对路径，尝试在项目目录查找
                project_model_path = Path(__file__).parent.parent.parent / "models" / model_path
                if project_model_path.exists():
                    model_path = str(project_model_path)
                else:
                    # 尝试作为预训练模型下载
                    pass

            # 加载模型
            self._model = YOLO(model_path)
            self._model_path = model_path

            # 更新缓存
            _model_cache = self._model
            _cache_model_path = model_path

            return True

        except Exception as e:
            print(f"模型加载失败: {e}")
            self._model = None
            self._model_path = None
            return False

    def detect(self, image: np.ndarray) -> List[DetectedBox]:
        """
        对图像执行检测

        Args:
            image: 输入图像 (H, W, C) BGR格式

        Returns:
            检测到的药盒列表
        """
        if self._model is None:
            if not self.load_model():
                return []

        try:
            # 转换为 RGB 格式（YOLO 需要 RGB）
            if len(image.shape) == 3 and image.shape[2] == 3:
                rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            else:
                rgb_image = image

            # 执行推理
            results = self._model(
                rgb_image,
                conf=self.confidence_threshold,
                iou=self.iou_threshold,
                verbose=False
            )

            # 解析结果
            detected_boxes = self._parse_results(results)

            return detected_boxes

        except Exception as e:
            print(f"检测失败: {e}")
            return []

    def detect_batch(self, images: List[np.ndarray]) -> List[List[DetectedBox]]:
        """
        批量检测

        Args:
            images: 图像列表

        Returns:
            每个图像的检测结果列表
        """
        if self._model is None:
            if not self.load_model():
                return [[] for _ in images]

        try:
            # 批量推理
            results = self._model(
                images,
                conf=self.confidence_threshold,
                iou=self.iou_threshold,
                verbose=False
            )

            # 解析每个结果
            batch_results = []
            for result in results:
                boxes = self._parse_single_result(result)
                batch_results.append(boxes)

            return batch_results

        except Exception as e:
            print(f"批量检测失败: {e}")
            return [[] for _ in images]

    def _parse_results(self, results) -> List[DetectedBox]:
        """解析 YOLO 检测结果"""
        detected_boxes = []

        for result in results:
            boxes = self._parse_single_result(result)
            detected_boxes.extend(boxes)

        return detected_boxes

    def _parse_single_result(self, result) -> List[DetectedBox]:
        """解析单个 YOLO 检测结果"""
        detected_boxes = []

        if result.boxes is None or len(result.boxes) == 0:
            return detected_boxes

        boxes = result.boxes

        for i in range(len(boxes)):
            # 获取边界框坐标 (xyxy format)
            xyxy = boxes.xyxy[i].cpu().numpy()
            x1, y1, x2, y2 = xyxy

            # 获取置信度
            confidence = float(boxes.conf[i].cpu().numpy())

            # 获取类别 ID
            class_id = int(boxes.cls[i].cpu().numpy())

            # 构建 DetectedBox（drug_id 暂设为 class_id 作为占位，识别阶段再映射）
            detected_box = DetectedBox(
                drug_id=str(class_id),  # 暂时用 class_id 作为 drug_id
                x=float(x1),
                y=float(y1),
                w=float(x2 - x1),
                h=float(y2 - y1),
                confidence=confidence
            )

            detected_boxes.append(detected_box)

        return detected_boxes

    def post_process(self, boxes: List[DetectedBox],
                     min_confidence: Optional[float] = None,
                     max_boxes: Optional[int] = None) -> List[DetectedBox]:
        """
        后处理：过滤和排序检测结果

        Args:
            boxes: 原始检测结果
            min_confidence: 最小置信度阈值（如果为 None，使用 self.confidence_threshold）
            max_boxes: 最大保留框数量（按置信度排序后保留前 N 个）

        Returns:
            过滤后的检测结果
        """
        if min_confidence is None:
            min_confidence = self.confidence_threshold

        # 按置信度过滤
        filtered = [box for box in boxes if box.confidence >= min_confidence]

        # 按置信度降序排序
        filtered.sort(key=lambda x: x.confidence, reverse=True)

        # 限制最大数量
        if max_boxes is not None and len(filtered) > max_boxes:
            filtered = filtered[:max_boxes]

        return filtered

    def is_model_loaded(self) -> bool:
        """检查模型是否已加载"""
        return self._model is not None

    def get_model_info(self) -> dict:
        """获取模型信息"""
        if self._model is None:
            return {"loaded": False}

        return {
            "loaded": True,
            "model_path": self._model_path,
            "confidence_threshold": self.confidence_threshold,
            "iou_threshold": self.iou_threshold,
        }


def clear_model_cache():
    """清除模型缓存"""
    global _model_cache, _cache_model_path
    _model_cache = None
    _cache_model_path = None
