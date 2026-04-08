"""
图像采集模块 - 支持从摄像头实时采集和从目录批量读取图片
"""
import os
from pathlib import Path
from typing import List, Optional, Tuple, Union
from dataclasses import dataclass
from datetime import datetime

import cv2
import numpy as np
from PIL import Image


@dataclass
class CapturedImage:
    """捕获的图片数据"""
    image: np.ndarray
    path: Optional[str]
    timestamp: datetime
    source: str  # 'camera' or 'directory'

    def get_image_shape(self) -> Tuple[int, int, int]:
        """返回 (height, width, channels)"""
        return self.image.shape

    def save(self, output_path: str) -> bool:
        """保存图片到指定路径"""
        try:
            os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)
            return cv2.imwrite(output_path, self.image)
        except Exception:
            return False


class ImageCapture:
    """图像采集器，支持从摄像头实时采集和从目录批量读取"""

    def __init__(self):
        self._camera: Optional[cv2.VideoCapture] = None
        self._camera_id: Optional[int] = None

    def from_camera(self, camera_id: int = 0, width: int = 1280, height: int = 720) -> bool:
        """
        打开摄像头进行实时采集

        Args:
            camera_id: 摄像头ID，默认0
            width: 期望图像宽度
            height: 期望图像高度

        Returns:
            是否成功打开摄像头
        """
        self._camera = cv2.VideoCapture(camera_id)
        self._camera_id = camera_id

        if not self._camera.isOpened():
            self._camera.release()
            self._camera = None
            return False

        # 设置分辨率
        self._camera.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self._camera.set(cv2.CAP_PROP_FRAME_HEIGHT, height)

        return True

    def read_frame(self) -> Optional[CapturedImage]:
        """
        从已打开的摄像头读取一帧

        Returns:
            CapturedImage对象，失败返回None
        """
        if self._camera is None or not self._camera.isOpened():
            return None

        ret, frame = self._camera.read()
        if not ret:
            return None

        return CapturedImage(
            image=frame,
            path=None,
            timestamp=datetime.now(),
            source='camera'
        )

    def release_camera(self):
        """释放摄像头资源"""
        if self._camera is not None:
            self._camera.release()
            self._camera = None
            self._camera_id = None

    def from_directory(self, image_dir: str, extensions: Tuple[str, ...] = ('.jpg', '.jpeg', '.png', '.bmp')) -> List[CapturedImage]:
        """
        从目录批量读取图片

        Args:
            image_dir: 图片目录路径
            extensions: 支持的图片扩展名

        Returns:
            CapturedImage列表
        """
        images: List[CapturedImage] = []
        dir_path = Path(image_dir)

        if not dir_path.exists() or not dir_path.is_dir():
            return images

        for ext in extensions:
            for file_path in dir_path.glob(f'*{ext}'):
                image = self._load_image(str(file_path))
                if image is not None:
                    images.append(image)

            # 同时检查大写扩展名
            for file_path in dir_path.glob(f'*{ext.upper()}'):
                image = self._load_image(str(file_path))
                if image is not None:
                    images.append(image)

        # 按文件名的修改时间排序
        images.sort(key=lambda x: os.path.getmtime(x.path) if x.path else 0)

        return images

    def _load_image(self, file_path: str) -> Optional[CapturedImage]:
        """加载单个图片文件"""
        try:
            # 使用OpenCV读取（保持BGR格式，与后续处理一致）
            img_array = np.fromfile(file_path, dtype=np.uint8)
            image = cv2.imdecode(img_array, cv2.IMREAD_COLOR)

            if image is None:
                # 尝试用PIL作为后备
                pil_image = Image.open(file_path)
                image = cv2.cvtColor(np.array(pil_image), cv2.COLOR_RGB2BGR)

            # 获取文件修改时间作为时间戳
            timestamp = datetime.fromtimestamp(os.path.getmtime(file_path))

            return CapturedImage(
                image=image,
                path=file_path,
                timestamp=timestamp,
                source='directory'
            )
        except Exception:
            return None

    @staticmethod
    def resize_and_normalize(image: np.ndarray, target_size: Tuple[int, int] = (640, 640),
                             mean: Tuple[float, float, float] = (0.485, 0.456, 0.406),
                             std: Tuple[float, float, float] = (0.229, 0.224, 0.225)) -> Tuple[np.ndarray, float]:
        """
        调整图像大小并归一化（用于YOLO模型输入预处理）

        Args:
            image: 输入图像 (H, W, C) BGR格式
            target_size: 目标尺寸 (width, height)
            mean: ImageNet均值
            std: ImageNet标准差

        Returns:
            (预处理后的图像, 缩放比例)
        """
        original_h, original_w = image.shape[:2]
        target_w, target_h = target_size

        # 计算缩放比例（保持宽高比）
        scale = min(target_w / original_w, target_h / original_h)

        # 计算新尺寸
        new_w = int(original_w * scale)
        new_h = int(original_h * scale)

        # 调整大小
        resized = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_LINEAR)

        # 创建画布并居中放置
        canvas = np.zeros((target_h, target_w, 3), dtype=np.uint8)
        y_offset = (target_h - new_h) // 2
        x_offset = (target_w - new_w) // 2
        canvas[y_offset:y_offset + new_h, x_offset:x_offset + new_w] = resized

        # 归一化到 [0, 1]
        normalized = canvas.astype(np.float32) / 255.0

        # 减均值除标准差
        normalized = (normalized - np.array(mean)) / np.array(std)

        # 转换为 CHW 格式
        transposed = np.transpose(normalized, (2, 0, 1))

        return transposed, scale

    @staticmethod
    def load_image(file_path: str) -> Optional[np.ndarray]:
        """
        加载单个图片文件

        Args:
            file_path: 图片路径

        Returns:
            图像数组（RGB格式），失败返回None
        """
        try:
            image = cv2.imread(file_path)
            if image is None:
                pil_image = Image.open(file_path)
                image = cv2.cvtColor(np.array(pil_image), cv2.COLOR_RGB2BGR)
            return image
        except Exception:
            return None

    def __del__(self):
        """析构时释放摄像头"""
        self.release_camera()
