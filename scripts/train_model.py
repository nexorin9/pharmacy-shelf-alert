"""
YOLOv8 药品检测模型训练脚本

支持功能:
- 数据集格式转换 (VOC/COCO → YOLO)
- YOLOv8 模型训练
- 训练日志记录
- 模型验证和 mAP 计算
- 预训练模型下载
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

import yaml
import pandas as pd
from tqdm import tqdm

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from ultralytics import YOLO
from ultralytics.utils import callbacks

# 尝试导入可视化库
try:
    import matplotlib.pyplot as plt
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False


# ============== 配置类 ==============

class TrainingConfig:
    """训练配置类"""

    DEFAULT_CONFIG = {
        # 数据集配置
        "data_yaml_path": "data/dataset.yaml",
        "train_images_dir": "dataset/train/images",
        "train_labels_dir": "dataset/train/labels",
        "val_images_dir": "dataset/val/images",
        "val_labels_dir": "dataset/val/labels",
        "class_names": ["drug"],  # 药品类别

        # 训练参数
        "epochs": 100,
        "batch_size": 16,
        "image_size": 640,
        "patience": 50,  # 早停耐心值
        "device": "0",  # GPU 设备，"cpu" 表示 CPU
        "workers": 8,  # 数据加载线程数
        "pretrained": True,  # 是否使用预训练模型
        "optimizer": "auto",  # 优化器: SGD, Adam, AdamW, NAdam, RAdam, RMSProp, auto
        "lr0": 0.01,  # 初始学习率
        "lrf": 0.01,  # 最终学习率 = lr0 * lrf
        "momentum": 0.937,  # SGD 动量
        "weight_decay": 0.0005,  # 权重衰减
        "warmup_epochs": 3,  # 预热轮数
        "warmup_momentum": 0.8,  # 预热动量
        "warmup_bias_lr": 0.1,  # 预热偏置学习率
        "augment": True,  # 是否启用数据增强
        "flipud": 0.0,  # 上下翻转概率
        "fliplr": 0.5,  # 左右翻转概率
        "mosaic": 1.0,  # 马赛克增强概率
        "mixup": 0.0,  # MixUp 概率

        # 模型配置
        "model_variant": "yolov8n",  # yolov8n, yolov8s, yolov8m, yolov8l, yolov8x
        "model_save_dir": "models/trained",
        "resume": False,  # 是否从上次中断处继续训练

        # 验证参数
        "val_interval": 1,  # 每隔多少轮验证一次
        "save_json": True,  # 是否保存 COCO 格式结果
        "save_hybrid": False,  # 是否保存混合标签
        "plots": True,  # 是否生成训练曲线

        # 预训练模型下载
        "download_pretrained": True,
        "pretrained_model_name": "yolov8n.pt",
    }

    def __init__(self, config_dict: Optional[Dict] = None):
        """初始化配置"""
        self._config = self.DEFAULT_CONFIG.copy()
        if config_dict:
            self._config.update(config_dict)

    def get(self, key: str, default: Any = None) -> Any:
        """获取配置项"""
        return self._config.get(key, default)

    def set(self, key: str, value: Any) -> None:
        """设置配置项"""
        self._config[key] = value

    def update(self, config_dict: Dict) -> None:
        """批量更新配置"""
        self._config.update(config_dict)

    @property
    def config(self) -> Dict:
        """获取完整配置"""
        return self._config.copy()

    def save_to_file(self, path: str) -> None:
        """保存配置到 YAML 文件"""
        with open(path, 'w', encoding='utf-8') as f:
            yaml.dump(self._config, f, default_flow_style=False, allow_unicode=True)

    @classmethod
    def load_from_file(cls, path: str) -> 'TrainingConfig':
        """从 YAML 文件加载配置"""
        with open(path, 'r', encoding='utf-8') as f:
            config_dict = yaml.safe_load(f)
        return cls(config_dict)


# ============== 数据集格式转换 ==============

class DatasetConverter:
    """数据集格式转换器"""

    SUPPORTED_FORMATS = ['voc', 'coco', 'yolo']

    def __init__(self, class_names: List[str]):
        """
        初始化转换器

        Args:
            class_names: 类别名称列表
        """
        self.class_names = class_names
        self.class_to_id = {name: idx for idx, name in enumerate(class_names)}
        self.id_to_class = {idx: name for idx, name in enumerate(class_names)}

    def convert_voc_to_yolo(
        self,
        voc_annotations_dir: str,
        voc_images_dir: str,
        output_dir: str,
        copy_images: bool = True
    ) -> Dict[str, int]:
        """
        将 VOC 格式数据集转换为 YOLO 格式

        Args:
            voc_annotations_dir: VOC 标注文件目录 (XML)
            voc_images_dir: VOC 图像文件目录
            output_dir: 输出目录
            copy_images: 是否复制图像文件

        Returns:
            转换统计信息
        """
        import xml.etree.ElementTree as ET

        # 创建输出目录
        train_images_dir = os.path.join(output_dir, 'train', 'images')
        train_labels_dir = os.path.join(output_dir, 'train', 'labels')
        val_images_dir = os.path.join(output_dir, 'val', 'images')
        val_labels_dir = os.path.join(output_dir, 'val', 'labels')

        for dir_path in [train_images_dir, train_labels_dir, val_images_dir, val_labels_dir]:
            os.makedirs(dir_path, exist_ok=True)

        # 获取所有 XML 文件
        xml_files = [f for f in os.listdir(voc_annotations_dir) if f.endswith('.xml')]
        total = len(xml_files)

        # 分割训练集和验证集 (默认 8:2)
        import random
        random.shuffle(xml_files)
        split_idx = int(total * 0.8)
        train_files = xml_files[:split_idx]
        val_files = xml_files[split_idx:]

        converted = {'train': 0, 'val': 0, 'skipped': 0}

        for file_list, img_dir, lbl_dir, split_name in [
            (train_files, train_images_dir, train_labels_dir, 'train'),
            (val_files, val_images_dir, val_labels_dir, 'val')
        ]:
            for xml_file in tqdm(file_list, desc=f'Converting {split_name}'):
                try:
                    xml_path = os.path.join(voc_annotations_dir, xml_file)
                    tree = ET.parse(xml_path)
                    root = tree.getroot()

                    # 获取图像尺寸
                    size = root.find('size')
                    img_width = int(size.find('width').text)
                    img_height = int(size.find('height').text)

                    # 获取图像文件名
                    img_filename = root.find('filename').text
                    img_base_name = os.path.splitext(img_filename)[0]

                    # 转换标注
                    yolo_labels = []
                    for obj in root.findall('object'):
                        class_name = obj.find('name').text
                        if class_name not in self.class_to_id:
                            continue

                        class_id = self.class_to_id[class_name]
                        bbox = obj.find('bndbox')
                        xmin = float(bbox.find('xmin').text)
                        ymin = float(bbox.find('ymin').text)
                        xmax = float(bbox.find('xmax').text)
                        ymax = float(bbox.find('ymax').text)

                        # 转换为 YOLO 格式 (归一化的中心点 + 宽高)
                        x_center = (xmin + xmax) / 2 / img_width
                        y_center = (ymin + ymax) / 2 / img_height
                        width = (xmax - xmin) / img_width
                        height = (ymax - ymin) / img_height

                        # 限制在 [0, 1] 范围内
                        x_center = max(0, min(1, x_center))
                        y_center = max(0, min(1, y_center))
                        width = max(0, min(1, width))
                        height = max(0, min(1, height))

                        yolo_labels.append(f"{class_id} {x_center:.6f} {y_center:.6f} {width:.6f} {height:.6f}")

                    # 保存 YOLO 格式标签
                    if yolo_labels:
                        label_filename = os.path.join(lbl_dir, f"{img_base_name}.txt")
                        with open(label_filename, 'w') as f:
                            f.write('\n'.join(yolo_labels))

                        # 复制图像
                        if copy_images:
                            src_img_path = os.path.join(voc_images_dir, img_filename)
                            if os.path.exists(src_img_path):
                                dst_img_path = os.path.join(img_dir, img_filename)
                                shutil.copy2(src_img_path, dst_img_path)

                        converted[split_name] += 1
                    else:
                        converted['skipped'] += 1

                except Exception as e:
                    converted['skipped'] += 1
                    logging.warning(f"Failed to convert {xml_file}: {e}")

        return converted

    def convert_coco_to_yolo(
        self,
        coco_annotation_file: str,
        images_dir: str,
        output_dir: str,
        copy_images: bool = True,
        train_split: float = 0.8
    ) -> Dict[str, int]:
        """
        将 COCO 格式数据集转换为 YOLO 格式

        Args:
            coco_annotation_file: COCO 标注 JSON 文件路径
            images_dir: 图像文件目录
            output_dir: 输出目录
            copy_images: 是否复制图像文件
            train_split: 训练集比例

        Returns:
            转换统计信息
        """
        # 创建输出目录
        train_images_dir = os.path.join(output_dir, 'train', 'images')
        train_labels_dir = os.path.join(output_dir, 'train', 'labels')
        val_images_dir = os.path.join(output_dir, 'val', 'images')
        val_labels_dir = os.path.join(output_dir, 'val', 'labels')

        for dir_path in [train_images_dir, train_labels_dir, val_images_dir, val_labels_dir]:
            os.makedirs(dir_path, exist_ok=True)

        # 加载 COCO 标注
        with open(coco_annotation_file, 'r', encoding='utf-8') as f:
            coco_data = json.load(f)

        # 构建图像 ID 到图像信息的映射
        images_info = {img['id']: img for img in coco_data['images']}

        # 按图像分组标注
        annotations_by_image = {}
        for ann in coco_data['annotations']:
            image_id = ann['image_id']
            if image_id not in annotations_by_image:
                annotations_by_image[image_id] = []
            annotations_by_image[image_id].append(ann)

        total = len(images_info)
        image_ids = list(images_info.keys())
        import random
        random.shuffle(image_ids)
        split_idx = int(total * train_split)
        train_ids = image_ids[:split_idx]
        val_ids = image_ids[split_idx:]

        converted = {'train': 0, 'val': 0, 'skipped': 0}

        for image_ids, img_dir, lbl_dir, split_name in [
            (train_ids, train_images_dir, train_labels_dir, 'train'),
            (val_ids, val_images_dir, val_labels_dir, 'val')
        ]:
            for img_id in tqdm(image_ids, desc=f'Converting {split_name}'):
                try:
                    img_info = images_info[img_id]
                    img_filename = img_info['file_name']
                    img_width = img_info['width']
                    img_height = img_info['height']
                    img_base_name = os.path.splitext(img_filename)[0]

                    anns = annotations_by_image.get(img_id, [])
                    yolo_labels = []

                    for ann in anns:
                        category_id = ann['category_id']
                        # 查找对应的类别名
                        cat_info = next((c for c in coco_data['categories'] if c['id'] == category_id), None)
                        if cat_info is None:
                            continue

                        class_name = cat_info['name']
                        if class_name not in self.class_to_id:
                            continue

                        class_id = self.class_to_id[class_name]

                        # COCO bbox 格式: [x, y, width, height]
                        bbox = ann['bbox']
                        x, y, w, h = bbox

                        # 转换为 YOLO 格式
                        x_center = (x + w / 2) / img_width
                        y_center = (y + h / 2) / img_height
                        width = w / img_width
                        height = h / img_height

                        # 限制在 [0, 1] 范围内
                        x_center = max(0, min(1, x_center))
                        y_center = max(0, min(1, y_center))
                        width = max(0, min(1, width))
                        height = max(0, min(1, height))

                        yolo_labels.append(f"{class_id} {x_center:.6f} {y_center:.6f} {width:.6f} {height:.6f}")

                    # 保存 YOLO 格式标签
                    label_filename = os.path.join(lbl_dir, f"{img_base_name}.txt")
                    with open(label_filename, 'w') as f:
                        f.write('\n'.join(yolo_labels))

                    # 复制图像
                    if copy_images:
                        src_img_path = os.path.join(images_dir, img_filename)
                        if os.path.exists(src_img_path):
                            dst_img_path = os.path.join(img_dir, img_filename)
                            shutil.copy2(src_img_path, dst_img_path)

                    converted[split_name] += 1

                except Exception as e:
                    converted['skipped'] += 1
                    logging.warning(f"Failed to convert image {img_id}: {e}")

        return converted

    def create_dataset_yaml(
        self,
        output_dir: str,
        train_images_dir: str,
        val_images_dir: str,
        class_names: List[str]
    ) -> str:
        """
        创建 YOLO 格式的 dataset.yaml 配置文件

        Args:
            output_dir: 输出目录
            train_images_dir: 训练图像目录（相对于 output_dir 或绝对路径）
            val_images_dir: 验证图像目录
            class_names: 类别名称列表

        Returns:
            YAML 文件路径
        """
        # 确保输出目录存在
        os.makedirs(output_dir, exist_ok=True)

        dataset_yaml = {
            'path': os.path.abspath(output_dir),
            'train': 'train/images',
            'val': 'val/images',
            'names': {idx: name for idx, name in enumerate(class_names)}
        }

        yaml_path = os.path.join(output_dir, 'dataset.yaml')
        with open(yaml_path, 'w', encoding='utf-8') as f:
            yaml.dump(dataset_yaml, f, default_flow_style=False, allow_unicode=True)

        return yaml_path


# ============== 训练日志记录器 ==============

class TrainingLogger:
    """训练日志记录器"""

    def __init__(self, log_dir: str, experiment_name: Optional[str] = None):
        """
        初始化日志记录器

        Args:
            log_dir: 日志输出目录
            experiment_name: 实验名称（默认为时间戳）
        """
        if experiment_name is None:
            experiment_name = datetime.now().strftime('%Y%m%d_%H%M%S')
        self.experiment_name = experiment_name
        self.log_dir = os.path.join(log_dir, experiment_name)
        os.makedirs(self.log_dir, exist_ok=True)

        # 创建日志文件
        log_file = os.path.join(self.log_dir, 'training.log')
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file, encoding='utf-8'),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger(__name__)

        # 训练指标历史
        self.metrics_history = {
            'epoch': [],
            'train_loss': [],
            'val_loss': [],
            'precision': [],
            'recall': [],
            'mAP50': [],
            'mAP50-95': [],
            'learning_rate': []
        }

        # 保存训练开始信息
        self.start_time = datetime.now()
        self.logger.info(f"Experiment: {experiment_name}")
        self.logger.info(f"Log directory: {self.log_dir}")

    def log_metrics(self, epoch: int, metrics: Dict[str, float]) -> None:
        """
        记录训练指标

        Args:
            epoch: 当前轮次
            metrics: 指标字典
        """
        self.metrics_history['epoch'].append(epoch)

        for key, value in metrics.items():
            if key in self.metrics_history:
                self.metrics_history[key].append(value)

        # 记录到日志
        metrics_str = ', '.join([f'{k}: {v:.4f}' if isinstance(v, float) else f'{k}: {v}'
                                for k, v in metrics.items()])
        self.logger.info(f"Epoch {epoch}: {metrics_str}")

    def save_metrics_history(self) -> str:
        """
        保存指标历史到 JSON 文件

        Returns:
            JSON 文件路径
        """
        metrics_file = os.path.join(self.log_dir, 'metrics_history.json')
        with open(metrics_file, 'w', encoding='utf-8') as f:
            json.dump(self.metrics_history, f, indent=2)
        return metrics_file

    def plot_training_curves(self) -> Optional[str]:
        """
        绘制训练曲线

        Returns:
            图像文件路径，如果 matplotlib 不可用则返回 None
        """
        if not HAS_MATPLOTLIB:
            return None

        if not self.metrics_history['epoch']:
            return None

        fig, axes = plt.subplots(2, 2, figsize=(12, 10))

        # Loss 曲线
        ax1 = axes[0, 0]
        epochs = self.metrics_history['epoch']
        if self.metrics_history['train_loss']:
            ax1.plot(epochs, self.metrics_history['train_loss'], label='Train Loss')
        if self.metrics_history['val_loss']:
            ax1.plot(epochs, self.metrics_history['val_loss'], label='Val Loss')
        ax1.set_xlabel('Epoch')
        ax1.set_ylabel('Loss')
        ax1.set_title('Training and Validation Loss')
        ax1.legend()
        ax1.grid(True)

        # Precision 和 Recall
        ax2 = axes[0, 1]
        if self.metrics_history['precision']:
            ax2.plot(epochs, self.metrics_history['precision'], label='Precision')
        if self.metrics_history['recall']:
            ax2.plot(epochs, self.metrics_history['recall'], label='Recall')
        ax2.set_xlabel('Epoch')
        ax2.set_ylabel('Score')
        ax2.set_title('Precision and Recall')
        ax2.legend()
        ax2.grid(True)

        # mAP 曲线
        ax3 = axes[1, 0]
        if self.metrics_history['mAP50']:
            ax3.plot(epochs, self.metrics_history['mAP50'], label='mAP@0.5')
        if self.metrics_history['mAP50-95']:
            ax3.plot(epochs, self.metrics_history['mAP50-95'], label='mAP@0.5:0.95')
        ax3.set_xlabel('Epoch')
        ax3.set_ylabel('mAP')
        ax3.set_title('Mean Average Precision')
        ax3.legend()
        ax3.grid(True)

        # Learning Rate
        ax4 = axes[1, 1]
        if self.metrics_history['learning_rate']:
            ax4.plot(epochs, self.metrics_history['learning_rate'], label='Learning Rate')
        ax4.set_xlabel('Epoch')
        ax4.set_ylabel('LR')
        ax4.set_title('Learning Rate Schedule')
        ax4.legend()
        ax4.grid(True)

        plt.tight_layout()

        plot_path = os.path.join(self.log_dir, 'training_curves.png')
        plt.savefig(plot_path, dpi=150)
        plt.close()

        return plot_path

    def log_training_time(self) -> None:
        """记录训练耗时"""
        elapsed = datetime.now() - self.start_time
        self.logger.info(f"Total training time: {elapsed}")

    def get_log_dir(self) -> str:
        """获取日志目录"""
        return self.log_dir


# ============== 模型训练器 ==============

class YOLOTrainer:
    """YOLOv8 模型训练器"""

    def __init__(self, config: TrainingConfig):
        """
        初始化训练器

        Args:
            config: 训练配置
        """
        self.config = config
        self.logger = TrainingLogger(
            log_dir='logs',
            experiment_name=f"train_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        )
        self.model: Optional[YOLO] = None
        self.best_model_path: Optional[str] = None

    def download_pretrained_model(self, model_name: Optional[str] = None) -> str:
        """
        下载预训练模型

        Args:
            model_name: 模型名称，默认为 config 中的设置

        Returns:
            模型路径
        """
        if model_name is None:
            model_name = self.config.get('pretrained_model_name', 'yolov8n.pt')

        self.logger.logger.info(f"Downloading pretrained model: {model_name}")

        try:
            # 使用 ultralytics 自动下载
            model = YOLO(model_name)
            model_path = model.ckpt_path if hasattr(model, 'ckpt_path') else model_name
            self.logger.logger.info(f"Pretrained model downloaded to: {model_path}")
            return model_path
        except Exception as e:
            self.logger.logger.error(f"Failed to download model: {e}")
            raise

    def prepare_dataset(self, dataset_yaml_path: Optional[str] = None) -> str:
        """
        准备数据集配置

        Args:
            dataset_yaml_path: 数据集 YAML 路径，如果为 None 则创建默认配置

        Returns:
            数据集 YAML 路径
        """
        if dataset_yaml_path is None:
            # 创建默认数据集配置
            output_dir = 'dataset'
            class_names = self.config.get('class_names', ['drug'])

            converter = DatasetConverter(class_names)
            dataset_yaml_path = converter.create_dataset_yaml(
                output_dir=output_dir,
                train_images_dir=self.config.get('train_images_dir', 'dataset/train/images'),
                val_images_dir=self.config.get('val_images_dir', 'dataset/val/images'),
                class_names=class_names
            )

        self.logger.logger.info(f"Dataset configuration: {dataset_yaml_path}")
        return dataset_yaml_path

    def train(self, dataset_yaml_path: Optional[str] = None, **overrides) -> Dict[str, Any]:
        """
        训练模型

        Args:
            dataset_yaml_path: 数据集 YAML 路径
            **overrides: 配置覆盖参数

        Returns:
            训练结果字典
        """
        # 更新配置
        if overrides:
            self.config.update(overrides)

        # 准备数据集
        dataset_yaml_path = self.prepare_dataset(dataset_yaml_path)

        # 获取预训练模型
        if self.config.get('download_pretrained', True):
            pretrained_path = self.download_pretrained_model()
        else:
            pretrained_path = self.config.get('pretrained_model_name', 'yolov8n.pt')

        # 创建模型
        model_variant = self.config.get('model_variant', 'yolov8n')
        self.logger.logger.info(f"Initializing model: {model_variant}")

        if self.config.get('resume', False):
            # 从上次中断处继续
            checkpoint_path = self.config.get('resume_path')
            if checkpoint_path and os.path.exists(checkpoint_path):
                self.logger.logger.info(f"Resuming from checkpoint: {checkpoint_path}")
                self.model = YOLO(checkpoint_path)
            else:
                self.logger.logger.warning("Resume enabled but checkpoint not found, starting fresh")
                self.model = YOLO(f"{model_variant}.pt")
        else:
            self.model = YOLO(f"{model_variant}.pt")

        # 训练参数
        train_params = {
            'data': dataset_yaml_path,
            'epochs': self.config.get('epochs', 100),
            'batch': self.config.get('batch_size', 16),
            'imgsz': self.config.get('image_size', 640),
            'patience': self.config.get('patience', 50),
            'device': self.config.get('device', '0'),
            'workers': self.config.get('workers', 8),
            'optimizer': self.config.get('optimizer', 'auto'),
            'lr0': self.config.get('lr0', 0.01),
            'lrf': self.config.get('lrf', 0.01),
            'momentum': self.config.get('momentum', 0.937),
            'weight_decay': self.config.get('weight_decay', 0.0005),
            'warmup_epochs': self.config.get('warmup_epochs', 3),
            'warmup_momentum': self.config.get('warmup_momentum', 0.8),
            'warmup_bias_lr': self.config.get('warmup_bias_lr', 0.1),
            'augment': self.config.get('augment', True),
            'flipud': self.config.get('flipud', 0.0),
            'fliplr': self.config.get('fliplr', 0.5),
            'mosaic': self.config.get('mosaic', 1.0),
            'mixup': self.config.get('mixup', 0.0),
            'save': True,
            'save_period': -1,  # 只保存最佳模型
            'val': True,
            'val_interval': self.config.get('val_interval', 1),
            'save_json': self.config.get('save_json', True),
            'save_hybrid': self.config.get('save_hybrid', False),
            'plots': self.config.get('plots', True),
            'pretrained': self.config.get('pretrained', True),
            'project': self.config.get('model_save_dir', 'models/trained'),
            'name': self.logger.experiment_name,
            'exist_ok': True,
            'verbose': True,
        }

        self.logger.logger.info("Starting training with parameters:")
        for key, value in train_params.items():
            self.logger.logger.info(f"  {key}: {value}")

        # 开始训练
        try:
            results = self.model.train(**train_params)

            # 记录最终指标
            if hasattr(results, 'results_dict'):
                final_metrics = results.results_dict
            else:
                final_metrics = {
                    'final_epoch': train_params['epochs'],
                    'best_fitness': getattr(results, 'best_fitness', None),
                }

            # 获取最佳模型路径
            if hasattr(results, 'save_dir'):
                self.best_model_path = os.path.join(results.save_dir, 'weights', 'best.pt')

            # 保存指标历史
            self.logger.save_metrics_history()

            # 绘制训练曲线
            if HAS_MATPLOTLIB:
                plot_path = self.logger.plot_training_curves()
                if plot_path:
                    self.logger.logger.info(f"Training curves saved to: {plot_path}")

            # 记录训练时间
            self.logger.log_training_time()

            return {
                'success': True,
                'best_model_path': self.best_model_path,
                'metrics': final_metrics,
                'log_dir': self.logger.get_log_dir()
            }

        except Exception as e:
            self.logger.logger.error(f"Training failed: {e}")
            return {
                'success': False,
                'error': str(e),
                'log_dir': self.logger.get_log_dir()
            }


# ============== 模型验证器 ==============

class ModelValidator:
    """模型验证器"""

    def __init__(self, model_path: str, data_yaml_path: str):
        """
        初始化验证器

        Args:
            model_path: 模型路径
            data_yaml_path: 数据集配置文件路径
        """
        self.model_path = model_path
        self.data_yaml_path = data_yaml_path
        self.model = YOLO(model_path)

    def validate(self, batch_size: int = 16, image_size: int = 640) -> Dict[str, Any]:
        """
        验证模型性能

        Args:
            batch_size: 批大小
            image_size: 图像尺寸

        Returns:
            验证结果字典
        """
        print(f"Validating model: {self.model_path}")

        try:
            # 运行验证
            results = self.model.val(
                data=self.data_yaml_path,
                batch=batch_size,
                imgsz=image_size,
                split='val',
                save_json=True,
                plots=True,
                verbose=True
            )

            # 提取指标
            metrics = {}

            if hasattr(results, 'box'):
                box_metrics = results.box
                metrics = {
                    'mAP50': float(box_metrics.map50) if hasattr(box_metrics, 'map50') else 0.0,
                    'mAP50-95': float(box_metrics.map) if hasattr(box_metrics, 'map') else 0.0,
                    'precision': float(box_metrics.mp) if hasattr(box_metrics, 'mp') else 0.0,
                    'recall': float(box_metrics.mr) if hasattr(box_metrics, 'mr') else 0.0,
                    'fitness': float(box_metrics.fitness) if hasattr(box_metrics, 'fitness') else 0.0,
                }

            # 打印结果
            print("\n" + "=" * 50)
            print("Validation Results:")
            print("=" * 50)
            for key, value in metrics.items():
                print(f"  {key}: {value:.4f}")
            print("=" * 50)

            return {
                'success': True,
                'model_path': self.model_path,
                'metrics': metrics,
                'results': results
            }

        except Exception as e:
            print(f"Validation failed: {e}")
            return {
                'success': False,
                'model_path': self.model_path,
                'error': str(e)
            }

    def export_model(self, format: str = 'onnx', **kwargs) -> str:
        """
        导出模型到指定格式

        Args:
            format: 导出格式 (onnx, torchscript, coreml, tflite, etc.)
            **kwargs: 其他导出参数

        Returns:
            导出后的模型路径
        """
        print(f"Exporting model to {format}...")

        try:
            export_path = self.model.export(format=format, **kwargs)
            print(f"Model exported to: {export_path}")
            return export_path
        except Exception as e:
            print(f"Export failed: {e}")
            raise


# ============== CLI 接口 ==============

def create_argument_parser() -> argparse.ArgumentParser:
    """创建命令行参数解析器"""
    parser = argparse.ArgumentParser(
        description='YOLOv8 药品检测模型训练工具',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 训练模型（使用默认配置）
  python train_model.py --train

  # 使用自定义数据集训练
  python train_model.py --train --data-yaml dataset.yaml --epochs 50

  # 转换 VOC 格式数据集
  python train_model.py --convert voc --voc-annotations annotations/ --voc-images images/ --output dataset/

  # 转换 COCO 格式数据集
  python train_model.py --convert coco --coco-annotations annotations.json --images images/

  # 验证模型
  python train_model.py --validate --model models/trained/exp/weights/best.pt --data dataset.yaml

  # 导出模型
  python train_model.py --export --model models/trained/exp/weights/best.pt --format onnx
        """
    )

    # 操作模式
    parser.add_argument('--train', action='store_true', help='训练模型')
    parser.add_argument('--validate', action='store_true', help='验证模型')
    parser.add_argument('--export', action='store_true', help='导出模型')
    parser.add_argument('--convert', choices=['voc', 'coco', 'yolo'], help='转换数据集格式')

    # 数据集参数
    parser.add_argument('--data-yaml', type=str, help='数据集 YAML 配置文件路径')
    parser.add_argument('--voc-annotations', type=str, help='VOC 标注文件目录（XML）')
    parser.add_argument('--voc-images', type=str, help='VOC 图像文件目录')
    parser.add_argument('--coco-annotations', type=str, help='COCO 标注 JSON 文件路径')
    parser.add_argument('--images-dir', type=str, help='图像文件目录')
    parser.add_argument('--output', type=str, default='dataset', help='输出目录')
    parser.add_argument('--class-names', type=str, nargs='+', default=['drug'], help='类别名称列表')

    # 训练参数
    parser.add_argument('--epochs', type=int, help='训练轮数')
    parser.add_argument('--batch-size', type=int, help='批大小')
    parser.add_argument('--image-size', type=int, help='图像尺寸')
    parser.add_argument('--model-variant', type=str, choices=['yolov8n', 'yolov8s', 'yolov8m', 'yolov8l', 'yolov8x'],
                        default='yolov8n', help='模型变体')
    parser.add_argument('--device', type=str, default='0', help='训练设备 (0, 1, cpu)')
    parser.add_argument('--pretrained', action='store_true', default=True, help='使用预训练模型')
    parser.add_argument('--no-pretrained', action='store_false', dest='pretrained', help='不使用预训练模型')
    parser.add_argument('--resume', action='store_true', help='从上次中断处继续训练')
    parser.add_argument('--resume-path', type=str, help='恢复训练的检查点路径')

    # 验证参数
    parser.add_argument('--model', type=str, help='模型路径（验证/导出时使用）')

    # 导出参数
    parser.add_argument('--format', type=str, default='onnx', choices=['onnx', 'torchscript', 'coreml', 'tflite', 'edgetpu', 'tfjs'],
                        help='导出格式')

    # 其他参数
    parser.add_argument('--config', type=str, help='训练配置文件路径 (YAML)')
    parser.add_argument('--save-dir', type=str, default='models/trained', help='模型保存目录')

    return parser


def main():
    """主函数"""
    parser = create_argument_parser()
    args = parser.parse_args()

    # 如果没有指定任何操作，显示帮助
    if not any([args.train, args.validate, args.export, args.convert]):
        parser.print_help()
        return

    # 加载配置文件
    if args.config:
        config = TrainingConfig.load_from_file(args.config)
    else:
        config = TrainingConfig()

    # 数据集格式转换
    if args.convert:
        converter = DatasetConverter(args.class_names)

        if args.convert == 'voc':
            if not args.voc_annotations or not args.voc_images:
                print("Error: --voc-annotations and --voc-images are required for VOC conversion")
                return 1

            print(f"Converting VOC dataset from {args.voc_annotations} to YOLO format...")
            result = converter.convert_voc_to_yolo(
                voc_annotations_dir=args.voc_annotations,
                voc_images_dir=args.voc_images,
                output_dir=args.output
            )
            print(f"Conversion complete: {result}")

            # 创建 dataset.yaml
            yaml_path = converter.create_dataset_yaml(
                output_dir=args.output,
                train_images_dir=os.path.join(args.output, 'train', 'images'),
                val_images_dir=os.path.join(args.output, 'val', 'images'),
                class_names=args.class_names
            )
            print(f"Dataset YAML created: {yaml_path}")

        elif args.convert == 'coco':
            if not args.coco_annotations or not args.images_dir:
                print("Error: --coco-annotations and --images-dir are required for COCO conversion")
                return 1

            print(f"Converting COCO dataset from {args.coco_annotations} to YOLO format...")
            result = converter.convert_coco_to_yolo(
                coco_annotation_file=args.coco_annotations,
                images_dir=args.images_dir,
                output_dir=args.output
            )
            print(f"Conversion complete: {result}")

            # 创建 dataset.yaml
            yaml_path = converter.create_dataset_yaml(
                output_dir=args.output,
                train_images_dir=os.path.join(args.output, 'train', 'images'),
                val_images_dir=os.path.join(args.output, 'val', 'images'),
                class_names=args.class_names
            )
            print(f"Dataset YAML created: {yaml_path}")

        elif args.convert == 'yolo':
            # YOLO 格式只需创建 dataset.yaml
            yaml_path = converter.create_dataset_yaml(
                output_dir=args.output,
                train_images_dir=os.path.join(args.output, 'train', 'images'),
                val_images_dir=os.path.join(args.output, 'val', 'images'),
                class_names=args.class_names
            )
            print(f"Dataset YAML created: {yaml_path}")

        return 0

    # 训练模型
    if args.train:
        # 更新配置
        if args.epochs:
            config.set('epochs', args.epochs)
        if args.batch_size:
            config.set('batch_size', args.batch_size)
        if args.image_size:
            config.set('image_size', args.image_size)
        if args.model_variant:
            config.set('model_variant', args.model_variant)
        if args.device:
            config.set('device', args.device)
        if args.pretrained is not None:
            config.set('pretrained', args.pretrained)
        if args.resume:
            config.set('resume', True)
            if args.resume_path:
                config.set('resume_path', args.resume_path)
        if args.save_dir:
            config.set('model_save_dir', args.save_dir)
        if args.class_names:
            config.set('class_names', args.class_names)

        # 创建训练器
        trainer = YOLOTrainer(config)

        # 开始训练
        result = trainer.train(dataset_yaml_path=args.data_yaml)

        if result['success']:
            print("\n" + "=" * 50)
            print("Training completed successfully!")
            print(f"Best model: {result['best_model_path']}")
            print(f"Logs: {result['log_dir']}")
            print("=" * 50)
        else:
            print(f"\nTraining failed: {result.get('error', 'Unknown error')}")
            return 1

    # 验证模型
    if args.validate:
        if not args.model:
            print("Error: --model is required for validation")
            return 1

        data_yaml = args.data_yaml or 'dataset/dataset.yaml'
        validator = ModelValidator(args.model, data_yaml)
        result = validator.validate()

        if result['success']:
            print("\nValidation completed!")
        else:
            print(f"Validation failed: {result.get('error', 'Unknown error')}")
            return 1

    # 导出模型
    if args.export:
        if not args.model:
            print("Error: --model is required for export")
            return 1

        data_yaml = args.data_yaml or 'dataset/dataset.yaml'
        validator = ModelValidator(args.model, data_yaml)

        try:
            export_path = validator.export_model(format=args.format)
            print(f"\nModel exported to: {export_path}")
        except Exception as e:
            print(f"Export failed: {e}")
            return 1

    return 0


if __name__ == '__main__':
    sys.exit(main() or 0)