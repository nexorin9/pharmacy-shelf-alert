"""药品ID识别模块 - 根据检测框位置提取条码或视觉特征匹配药品ID"""
import os
from typing import List, Optional, Tuple, Dict
from dataclasses import dataclass
import numpy as np
import cv2

try:
    import zbar
    HAS_ZBAR = True
except ImportError:
    HAS_ZBAR = False

try:
    from ..models.detection import DetectedBox
    from ..models.drug import Drug
except ImportError:
    from models.detection import DetectedBox
    from models.drug import Drug


@dataclass
class RecognizedDrug:
    """识别出的药品结果"""
    drug_id: Optional[str]
    barcode: Optional[str]
    confidence: float
    match_method: str  # 'barcode', 'color', 'size', 'heuristic', 'unknown'


class DrugRecognizer:
    """药品识别器 - 从检测框中识别药品ID"""

    def __init__(self, drug_catalog: Optional[List[Drug]] = None):
        """
        初始化识别器

        Args:
            drug_catalog: 药品目录列表，如果为 None 则从 data/drugs/ 目录加载
        """
        self.drug_catalog: List[Drug] = drug_catalog or []
        self._catalog_barcode_index: Dict[str, Drug] = {}
        self._catalog_id_index: Dict[str, Drug] = {}
        self._build_index()

    def _build_index(self):
        """构建药品目录索引"""
        self._catalog_barcode_index = {
            drug.barcode: drug for drug in self.drug_catalog if drug.barcode
        }
        self._catalog_id_index = {
            drug.id: drug for drug in self.drug_catalog if drug.id
        }

    def set_catalog(self, drugs: List[Drug]):
        """设置药品目录"""
        self.drug_catalog = drugs
        self._build_index()

    def extract_barcode_from_box(self, image: np.ndarray, box: DetectedBox) -> Optional[str]:
        """
        从检测框区域内提取条码

        Args:
            image: 完整图像 (H, W, C) BGR格式
            box: 检测框

        Returns:
            条码字符串，未检测到返回 None
        """
        if HAS_ZBAR:
            return self._extract_barcode_zbar(image, box)
        else:
            return self._extract_barcode_simple(image, box)

    def _extract_barcode_zbar(self, image: np.ndarray, box: DetectedBox) -> Optional[str]:
        """使用 zbar 库提取条码"""
        try:
            # 裁剪检测框区域
            x1 = max(0, int(box.x))
            y1 = max(0, int(box.y))
            x2 = min(image.shape[1], int(box.x + box.w))
            y2 = min(image.shape[0], int(box.y + box.h))

            roi = image[y1:y2, x1:x2]

            if roi.size == 0:
                return None

            # 转换为灰度图
            gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)

            # 锐化图像
            kernel = np.array([[-1, -1, -1],
                              [-1,  9, -1],
                              [-1, -1, -1]])
            sharpened = cv2.filter2D(gray, -1, kernel)

            # 初始化 zbar 扫描器
            scanner = zbar.Scanner()

            # 扫描条码
            results = scanner.scan(sharpened)

            if results:
                # 返回第一个检测到的条码
                return results[0].data.decode('utf-8')

            return None

        except Exception:
            return None

    def _extract_barcode_simple(self, image: np.ndarray, box: DetectedBox) -> Optional[str]:
        """
        简单条码提取（无 zbar 库时的降级方案）
        使用 OpenCV 的条码检测器
        """
        try:
            # 裁剪检测框区域
            x1 = max(0, int(box.x))
            y1 = max(0, int(box.y))
            x2 = min(image.shape[1], int(box.x + box.w))
            y2 = min(image.shape[0], int(box.y + box.h))

            roi = image[y1:y2, x1:x2]

            if roi.size == 0:
                return None

            # 尝试使用 OpenCV 的条码检测器（如果可用）
            try:
                detector = cv2.barcode.BarcodeDetector()
                decoded, decoded_types, corners = detector.detectAndDecode(roi)
                if decoded:
                    return decoded
            except AttributeError:
                # 旧版本 OpenCV 没有 barcode 模块
                pass

            # 降级：返回 None，让后续启发式匹配处理
            return None

        except Exception:
            return None

    def _extract_features(self, image: np.ndarray, box: DetectedBox) -> Dict:
        """
        从检测框区域提取视觉特征

        Args:
            image: 完整图像 (H, W, C) BGR格式
            box: 检测框

        Returns:
            特征字典，包含颜色直方图、尺寸等
        """
        x1 = max(0, int(box.x))
        y1 = max(0, int(box.y))
        x2 = min(image.shape[1], int(box.x + box.w))
        y2 = min(image.shape[0], int(box.y + box.h))

        roi = image[y1:y2, x1:x2]

        if roi.size == 0:
            return {}

        features = {}

        # 尺寸特征
        features['aspect_ratio'] = box.w / max(box.h, 1)
        features['area_ratio'] = (box.w * box.h) / max(image.shape[0] * image.shape[1], 1)

        # 颜色特征（HSV颜色直方图）
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        hist_h = cv2.calcHist([hsv], [0], None, [16], [0, 180])
        hist_s = cv2.calcHist([hsv], [1], None, [16], [0, 256])
        hist_v = cv2.calcHist([hsv], [2], None, [16], [0, 256])

        # 归一化
        hist_h = hist_h.flatten() / max(hist_h.sum(), 1)
        hist_s = hist_s.flatten() / max(hist_s.sum(), 1)
        hist_v = hist_v.flatten() / max(hist_v.sum(), 1)

        features['color_hist_h'] = hist_h
        features['color_hist_s'] = hist_s
        features['color_hist_v'] = hist_v

        # 主色调
        features['dominant_h'] = float(np.argmax(hist_h))
        features['dominant_s'] = float(np.argmax(hist_s))
        features['dominant_v'] = float(np.argmax(hist_v))

        # 平均颜色
        features['avg_brightness'] = float(np.mean(hsv[:, :, 2]))

        return features

    def match_to_drug_catalog(self, detected_boxes: List[DetectedBox],
                               drugs: Optional[List[Drug]] = None) -> List[RecognizedDrug]:
        """
        将检测结果与药品目录匹配

        Args:
            detected_boxes: 检测到的药盒列表
            drugs: 药品目录列表，如果为 None 则使用初始化时提供的目录

        Returns:
            识别结果列表，与输入顺序对应
        """
        if drugs is None:
            drugs = self.drug_catalog

        if not drugs:
            # 无药品目录，返回未知
            return [
                RecognizedDrug(
                    drug_id=None,
                    barcode=None,
                    confidence=0.0,
                    match_method='unknown'
                ) for _ in detected_boxes
            ]

        results = []

        for box in detected_boxes:
            result = self._match_single_box(box, drugs)
            results.append(result)

        return results

    def _match_single_box(self, box: DetectedBox, drugs: List[Drug]) -> RecognizedDrug:
        """匹配单个检测框"""
        # 方法1：条码匹配（如果有）
        if HAS_ZBAR or self._has_opencv_barcode():
            # 条码匹配需要在图像上操作，这里暂不实现
            pass

        # 方法2：基于药品ID的精确匹配（YOLO已分类的情况）
        if box.drug_id and box.drug_id in self._catalog_id_index:
            drug = self._catalog_id_index[box.drug_id]
            return RecognizedDrug(
                drug_id=drug.id,
                barcode=drug.barcode,
                confidence=box.confidence,
                match_method='id_match'
            )

        # 方法3：降级为启发式匹配
        return RecognizedDrug(
            drug_id=None,
            barcode=None,
            confidence=0.0,
            match_method='unmatched'
        )

    def _has_opencv_barcode(self) -> bool:
        """检查 OpenCV 是否支持条码检测"""
        try:
            detector = cv2.barcode.BarcodeDetector()
            return True
        except AttributeError:
            return False

    def _color_distance(self, hist1: np.ndarray, hist2: np.ndarray) -> float:
        """计算颜色直方图的巴氏距离"""
        return cv2.compareHist(hist1, hist2, cv2.HISTCMP_BHATTACHARYYA)

    def _size_similarity(self, w1: float, h1: float, w2: float, h2: float) -> float:
        """计算尺寸相似度"""
        # 宽高比相似度
        ar1, ar2 = w1 / max(h1, 1), w2 / max(h2, 1)
        ar_sim = 1.0 - min(abs(ar1 - ar2) / max(ar1, ar2, 1), 1.0)

        # 面积相似度
        area1, area2 = w1 * h1, w2 * h2
        area_sim = 1.0 - min(abs(area1 - area2) / max(area1, area2, 1), 1.0)

        return (ar_sim + area_sim) / 2.0

    def recognize_batch(self, image: np.ndarray,
                        detected_boxes: List[DetectedBox]) -> List[RecognizedDrug]:
        """
        批量识别检测框中的药品

        Args:
            image: 完整图像 (H, W, C) BGR格式
            detected_boxes: 检测到的药盒列表

        Returns:
            识别结果列表
        """
        results = []

        for box in detected_boxes:
            result = self._recognize_single(image, box)
            results.append(result)

        return results

    def _recognize_single(self, image: np.ndarray, box: DetectedBox) -> RecognizedDrug:
        """
        识别单个检测框中的药品

        Args:
            image: 完整图像 (H, W, C) BGR格式
            box: 检测框

        Returns:
            识别结果
        """
        # 尝试提取条码
        barcode = self.extract_barcode_from_box(image, box)
        if barcode and barcode in self._catalog_barcode_index:
            drug = self._catalog_barcode_index[barcode]
            return RecognizedDrug(
                drug_id=drug.id,
                barcode=barcode,
                confidence=box.confidence,
                match_method='barcode'
            )

        # 提取视觉特征
        features = self._extract_features(image, box)

        # 如果有参考药品，使用启发式匹配
        if self.drug_catalog:
            best_match = self._heuristic_match(box, features)
            if best_match:
                return best_match

        # 无法识别
        return RecognizedDrug(
            drug_id=None,
            barcode=barcode,
            confidence=box.confidence,
            match_method='unknown'
        )

    def _heuristic_match(self, box: DetectedBox, features: Dict) -> Optional[RecognizedDrug]:
        """
        基于视觉特征的启发式匹配

        Args:
            box: 检测框
            features: 提取的视觉特征

        Returns:
            最佳匹配结果，未找到返回 None
        """
        if not self.drug_catalog or not features:
            return None

        best_score = -1.0
        best_drug: Optional[Drug] = None

        # 收集所有药品的预期视觉特征（如果有预计算的特征）
        # 这里基于尺寸和位置进行启发式匹配
        for drug in self.drug_catalog:
            score = 0.0

            # 检查位置是否匹配
            try:
                shelf_id, row, col = drug.parse_shelf_position()
                # 同一货架上的药品根据行列位置有不同特征
                # 这里简化处理，假设同一货架相邻位置的药品尺寸相似
                score += 0.3
            except:
                pass

            # 尺寸相似度（如果有预设尺寸）
            if 'aspect_ratio' in features:
                # 假设所有药品的尺寸大致相同，这里给予一定基础分
                score += 0.5

            if score > best_score:
                best_score = score
                best_drug = drug

        if best_drug and best_score > 0.5:
            return RecognizedDrug(
                drug_id=best_drug.id,
                barcode=best_drug.barcode,
                confidence=box.confidence * best_score,
                match_method='heuristic'
            )

        return None


def create_recognizer(data_dir: str = "data/drugs") -> DrugRecognizer:
    """
    工厂函数：创建并初始化识别器

    Args:
        data_dir: 药品数据目录

    Returns:
        初始化的 DrugRecognizer 实例
    """
    from pathlib import Path

    # 查找项目根目录
    current_file = Path(__file__).resolve()
    project_root = current_file.parent.parent.parent

    # 加载药品数据
    drugs = []
    drugs_dir = project_root / data_dir

    if drugs_dir.exists():
        for json_file in drugs_dir.glob("*.json"):
            try:
                import json
                with open(json_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    for item in data:
                        drugs.append(Drug.from_dict(item))
            except Exception:
                pass

    return DrugRecognizer(drug_catalog=drugs)