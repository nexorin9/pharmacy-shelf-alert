"""检测流程整合 - 整合采集→检测→识别→比对→告警全流程"""
import os
import json
import time
from pathlib import Path
from typing import List, Optional, Callable, Dict, Any
from datetime import datetime

from ..models import DetectionResult, Alert, DrugRepository
from ..comparison import ShelfComparisonEngine, AlertStore
from .capture import ImageCapture
from .detector import DrugDetector
from .recognizer import DrugRecognizer


# 默认进度回调
def default_progress_callback(current: int, total: int, message: str, result: Optional[Dict] = None):
    """默认进度回调 - 打印到控制台"""
    pct = (current / total * 100) if total > 0 else 0
    print(f"[{current}/{total}] ({pct:.1f}%) {message}")
    if result:
        alert_counts = result.get("alert_counts", {})
        if alert_counts:
            print(f"    告警: 缺失={alert_counts.get('MISSING', 0)}, "
                  f"多余={alert_counts.get('EXTRA', 0)}, "
                  f"错位={alert_counts.get('MISPLACED', 0)}")


class DetectionPipeline:
    """检测流程整合器

    整合图像采集、目标检测、药品识别、货架比对、告警生成全流程。

    使用方式:
        pipeline = DetectionPipeline()
        # 单图检测
        alerts = pipeline.run_single_image("path/to/image.jpg")
        # 批量检测
        all_alerts = pipeline.run_batch("path/to/images/")
        # 实时检测
        pipeline.run_realtime(camera_id=0)
    """

    def __init__(
        self,
        model_path: Optional[str] = None,
        drug_data_dir: str = "data/drugs",
        shelf_layout_dir: str = "data/shelf_layouts",
        alert_db_path: str = "data/alerts.db",
        confidence_threshold: float = 0.25,
        position_tolerance: float = 0.3,
        checkpoint_dir: str = "data/checkpoints",
    ):
        """初始化检测流程

        Args:
            model_path: YOLOv8 模型路径，None 则使用预训练模型
            drug_data_dir: 药品数据目录
            shelf_layout_dir: 货架布局目录
            alert_db_path: 告警数据库路径
            confidence_threshold: 检测置信度阈值
            position_tolerance: 位置容差
            checkpoint_dir: 断点续检缓存目录
        """
        self.model_path = model_path
        self.drug_data_dir = drug_data_dir
        self.shelf_layout_dir = shelf_layout_dir
        self.alert_db_path = alert_db_path
        self.confidence_threshold = confidence_threshold
        self.position_tolerance = position_tolerance
        self.checkpoint_dir = Path(checkpoint_dir)

        # 初始化各模块
        self._capture = ImageCapture()
        self._detector = DrugDetector(confidence_threshold=confidence_threshold)
        self._recognizer: Optional[DrugRecognizer] = None
        self._engine = ShelfComparisonEngine(
            shelf_layout_dir=shelf_layout_dir,
            drug_data_dir=drug_data_dir,
            position_tolerance=position_tolerance,
        )
        self._alert_store: Optional[AlertStore] = None

        # 断点续检状态
        self._checkpoint_data: Dict[str, Any] = {}
        self._load_checkpoint()

    def _init_recognizer(self) -> DrugRecognizer:
        """初始化药品识别器（懒加载）"""
        if self._recognizer is None:
            drug_repo = DrugRepository(self.drug_data_dir)
            drugs = drug_repo.load_all()
            self._recognizer = DrugRecognizer(drug_catalog=drugs)
        return self._recognizer

    def _init_alert_store(self) -> AlertStore:
        """初始化告警存储（懒加载）"""
        if self._alert_store is None:
            self._alert_store = AlertStore(self.alert_db_path)
            self._alert_store.init_db()
        return self._alert_store

    def _get_or_create_detector(self) -> DrugDetector:
        """获取或创建检测器"""
        if not self._detector.is_model_loaded():
            self._detector.load_model(self.model_path)
        return self._detector

    def _save_checkpoint(self, image_path: str, detection_result: DetectionResult, alerts: List[Alert]):
        """保存断点状态"""
        self.checkpoint_dir.mkdir(parents=True, exist_ok=True)

        # 使用文件名的 hash 作为 key
        key = str(Path(image_path).resolve())
        self._checkpoint_data[key] = {
            "image_path": image_path,
            "timestamp": datetime.now().isoformat(),
            "completed": True,
        }

        # 保存 checkpoint 元数据
        checkpoint_file = self.checkpoint_dir / "checkpoints.json"
        with open(checkpoint_file, "w", encoding="utf-8") as f:
            json.dump(self._checkpoint_data, f, ensure_ascii=False, indent=2)

    def _load_checkpoint(self):
        """加载断点状态"""
        checkpoint_file = self.checkpoint_dir / "checkpoints.json"
        if checkpoint_file.exists():
            try:
                with open(checkpoint_file, "r", encoding="utf-8") as f:
                    self._checkpoint_data = json.load(f)
            except Exception:
                self._checkpoint_data = {}

    def is_processed(self, image_path: str) -> bool:
        """检查图片是否已处理过（用于断点续检）"""
        key = str(Path(image_path).resolve())
        return key in self._checkpoint_data

    def clear_checkpoint(self, image_path: Optional[str] = None):
        """清除断点记录

        Args:
            image_path: None 则清除所有，否则只清除指定图片
        """
        if image_path is None:
            self._checkpoint_data = {}
        else:
            key = str(Path(image_path).resolve())
            self._checkpoint_data.pop(key, None)

        checkpoint_file = self.checkpoint_dir / "checkpoints.json"
        if checkpoint_file.exists():
            with open(checkpoint_file, "w", encoding="utf-8") as f:
                json.dump(self._checkpoint_data, f, ensure_ascii=False, indent=2)

    def _detect_and_recognize(self, image, image_path: str) -> DetectionResult:
        """执行检测和识别

        Args:
            image: 图像数组 (H, W, C) BGR格式
            image_path: 图片路径（用于结果记录）

        Returns:
            DetectionResult
        """
        detector = self._get_or_create_detector()
        recognizer = self._init_recognizer()

        # 执行检测
        detected_boxes = detector.detect(image)

        # 批量识别（如果识别器已初始化药品目录）
        if recognizer.drug_catalog:
            recognized = recognizer.recognize_batch(image, detected_boxes)
            # 将识别结果映射回 detected_boxes
            for box, rec in zip(detected_boxes, recognized):
                if rec.drug_id:
                    box.drug_id = rec.drug_id

        return DetectionResult(
            image_path=image_path,
            timestamp=datetime.now(),
            detected_boxes=detected_boxes,
        )

    def run_single_image(
        self,
        image_path: str,
        shelf_id: Optional[str] = None,
        save_alerts: bool = True,
        progress_callback: Optional[Callable] = None,
    ) -> List[Alert]:
        """单图检测流程

        Args:
            image_path: 图片路径
            shelf_id: 货架ID，None 则自动推断
            save_alerts: 是否保存告警到数据库
            progress_callback: 进度回调函数

        Returns:
            告警列表
        """
        callback = progress_callback or default_progress_callback

        callback(1, 1, f"开始检测: {image_path}")

        # 检查断点
        if self.is_processed(image_path):
            callback(1, 1, f"跳过已处理: {image_path}")
            return []

        # 加载图片
        captured = self._capture._load_image(image_path)
        if captured is None or captured.image is None:
            callback(1, 1, f"图片加载失败: {image_path}")
            return []

        # 检测 + 识别
        detection_result = self._detect_and_recognize(captured.image, image_path)

        # 比对货架
        alerts: List[Alert] = []
        try:
            alerts = self._engine.compare(detection_result, shelf_id=shelf_id)
        except Exception as e:
            callback(1, 1, f"比对失败: {e}")

        # 保存告警
        if save_alerts and alerts:
            store = self._init_alert_store()
            store.save_alerts(alerts)

        # 保存断点
        self._save_checkpoint(image_path, detection_result, alerts)

        # 统计
        alert_counts = {
            "MISSING": sum(1 for a in alerts if a.alert_type.value == "MISSING"),
            "EXTRA": sum(1 for a in alerts if a.alert_type.value == "EXTRA"),
            "MISPLACED": sum(1 for a in alerts if a.alert_type.value == "MISPLACED"),
        }
        callback(1, 1, f"检测完成: {image_path}", {"alert_counts": alert_counts})

        return alerts

    def run_batch(
        self,
        image_dir: str,
        shelf_id: Optional[str] = None,
        save_alerts: bool = True,
        skip_processed: bool = True,
        progress_callback: Optional[Callable] = None,
    ) -> List[Alert]:
        """批量检测流程

        Args:
            image_dir: 图片目录路径
            shelf_id: 货架ID，None 则自动推断
            save_alerts: 是否保存告警到数据库
            skip_processed: 是否跳过已处理图片（断点续检）
            progress_callback: 进度回调函数

        Returns:
            所有告警列表
        """
        callback = progress_callback or default_progress_callback

        # 批量采集图片
        captured_images = self._capture.from_directory(image_dir)
        total = len(captured_images)

        if total == 0:
            callback(0, 0, f"目录中没有图片: {image_dir}")
            return []

        callback(0, total, f"开始批量检测，共 {total} 张图片")

        all_alerts: List[Alert] = []
        processed = 0

        for idx, captured in enumerate(captured_images, 1):
            if skip_processed and self.is_processed(captured.path):
                callback(idx, total, f"跳过已处理: {captured.path}")
                continue

            # 检测 + 识别
            detection_result = self._detect_and_recognize(captured.image, captured.path)

            # 比对货架
            alerts: List[Alert] = []
            try:
                alerts = self._engine.compare(detection_result, shelf_id=shelf_id)
            except Exception as e:
                callback(idx, total, f"比对失败 {captured.path}: {e}")

            # 保存告警
            if save_alerts and alerts:
                store = self._init_alert_store()
                store.save_alerts(alerts)

            all_alerts.extend(alerts)

            # 保存断点
            self._save_checkpoint(captured.path, detection_result, alerts)
            processed += 1

            # 进度回调
            alert_counts = {
                "MISSING": sum(1 for a in alerts if a.alert_type.value == "MISSING"),
                "EXTRA": sum(1 for a in alerts if a.alert_type.value == "EXTRA"),
                "MISPLACED": sum(1 for a in alerts if a.alert_type.value == "MISPLACED"),
            }
            callback(idx, total, f"处理完成: {captured.path}", {"alert_counts": alert_counts})

        callback(total, total, f"批量检测完成，共处理 {processed}/{total} 张图片，"
                              f"生成 {len(all_alerts)} 条告警")

        return all_alerts

    def run_realtime(
        self,
        camera_id: int = 0,
        shelf_id: Optional[str] = None,
        save_alerts: bool = True,
        interval: float = 2.0,
        max_frames: Optional[int] = None,
        progress_callback: Optional[Callable] = None,
    ) -> None:
        """实时检测循环

        Args:
            camera_id: 摄像头ID
            shelf_id: 货架ID，None 则自动推断
            save_alerts: 是否保存告警到数据库
            interval: 检测间隔（秒）
            max_frames: 最大检测帧数，None 则无限
            progress_callback: 进度回调函数
        """
        callback = progress_callback or default_progress_callback

        # 打开摄像头
        if not self._capture.from_camera(camera_id):
            callback(0, max_frames or -1, f"无法打开摄像头: {camera_id}")
            return

        callback(0, max_frames or -1, f"开始实时检测，摄像头: {camera_id}，间隔: {interval}s")

        frame_count = 0
        alert_store = self._init_alert_store() if save_alerts else None

        try:
            while True:
                # 读取帧
                captured = self._capture.read_frame()
                if captured is None:
                    callback(frame_count, max_frames or -1, "读取帧失败，等待重试...")
                    time.sleep(interval)
                    continue

                frame_count += 1

                # 检测 + 识别
                timestamp_str = captured.timestamp.strftime("%Y%m%d_%H%M%S_%f")
                image_path = f"camera_{camera_id}_{timestamp_str}.jpg"
                detection_result = self._detect_and_recognize(captured.image, image_path)

                # 比对货架
                alerts: List[Alert] = []
                try:
                    alerts = self._engine.compare(detection_result, shelf_id=shelf_id)
                except Exception as e:
                    callback(frame_count, max_frames or -1, f"比对失败: {e}")

                # 保存告警
                if save_alerts and alerts and alert_store:
                    alert_store.save_alerts(alerts)

                # 进度回调
                alert_counts = {
                    "MISSING": sum(1 for a in alerts if a.alert_type.value == "MISSING"),
                    "EXTRA": sum(1 for a in alerts if a.alert_type.value == "EXTRA"),
                    "MISPLACED": sum(1 for a in alerts if a.alert_type.value == "MISPLACED"),
                }
                status = "正常" if not alerts else f"告警({len(alerts)})"
                callback(frame_count, max_frames or -1, f"帧 {frame_count}: {status}", {"alert_counts": alert_counts})

                # 检查是否到达最大帧数
                if max_frames is not None and frame_count >= max_frames:
                    callback(frame_count, max_frames, "达到最大帧数，停止实时检测")
                    break

                # 等待下一次检测
                time.sleep(interval)

        except KeyboardInterrupt:
            callback(frame_count, max_frames or -1, "用户中断，停止实时检测")
        finally:
            self._capture.release_camera()
            callback(frame_count, max_frames or -1, "实时检测已停止")

    def get_detection_stats(self) -> Dict[str, Any]:
        """获取检测统计信息

        Returns:
            统计信息字典
        """
        store = self._init_alert_store()
        return store.get_alert_stats()

    def get_pipeline_status(self) -> Dict[str, Any]:
        """获取流程状态

        Returns:
            状态信息字典
        """
        detector_loaded = self._detector.is_model_loaded()
        recognizer_ready = self._recognizer is not None and len(self._recognizer.drug_catalog) > 0

        return {
            "detector_ready": detector_loaded,
            "recognizer_ready": recognizer_ready,
            "recognizer_drug_count": len(self._recognizer.drug_catalog) if self._recognizer else 0,
            "checkpoint_count": len(self._checkpoint_data),
        }
