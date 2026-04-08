"""CLI 配置管理模块"""
import os
import yaml
from pathlib import Path
from typing import Any, Dict, Optional


class ConfigManager:
    """配置管理器 - 读取/写入 config.yaml"""

    DEFAULT_CONFIG = {
        "model_path": "yolov8n.pt",
        "confidence_threshold": 0.25,
        "position_tolerance": 0.1,
        "alert_db_path": "data/alerts.db",
        "drug_data_dir": "data/drugs",
        "shelf_layout_dir": "data/shelf_layouts",
        "sample_images_dir": "data/sample_images",
        "camera_interval": 2.0,
        "camera_id": 0,
        "max_frames": None,
        "alert_severity_threshold": "INFO",
        "notification_enabled": False,
        "email_notification": {
            "enabled": False,
            "smtp_host": "",
            "smtp_port": 587,
            "smtp_user": "",
            "smtp_password": "",
            "from_addr": "",
            "to_addrs": [],
        },
        "dingtalk_notification": {
            "enabled": False,
            "webhook_url": "",
        },
        "log_level": "INFO",
        "log_file": "logs/app.log",
    }

    def __init__(self, config_path: Optional[str] = None):
        """初始化配置管理器

        Args:
            config_path: 配置文件路径，默认为项目根目录下的 config.yaml
        """
        if config_path:
            self.config_path = Path(config_path)
        else:
            # 默认使用项目根目录下的 config.yaml
            project_root = Path(__file__).parent.parent.parent
            self.config_path = project_root / "config.yaml"
        self._config: Dict[str, Any] = {}
        self.load_config()

    def load_config(self) -> None:
        """从 config.yaml 加载配置"""
        if self.config_path.exists():
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    loaded = yaml.safe_load(f) or {}
                # 合并默认配置与已加载配置
                self._config = {**self.DEFAULT_CONFIG, **loaded}
            except Exception as e:
                print(f"[ConfigManager] 加载配置文件失败: {e}，使用默认配置")
                self._config = self.DEFAULT_CONFIG.copy()
        else:
            # 文件不存在，使用默认配置
            self._config = self.DEFAULT_CONFIG.copy()

    def save_config(self) -> bool:
        """保存配置到 config.yaml"""
        try:
            # 确保目录存在
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.config_path, "w", encoding="utf-8") as f:
                yaml.dump(
                    self._config,
                    f,
                    allow_unicode=True,
                    default_flow_style=False,
                    sort_keys=False,
                )
            return True
        except Exception as e:
            print(f"[ConfigManager] 保存配置文件失败: {e}")
            return False

    def get(self, key: str, default: Any = None) -> Any:
        """获取配置项

        Args:
            key: 配置键名（支持嵌套键，如 "email_notification.smtp_host"）
            default: 默认值

        Returns:
            配置值，默认值
        """
        keys = key.split(".")
        value = self._config
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        return value

    def set(self, key: str, value: Any) -> bool:
        """设置配置项

        Args:
            key: 配置键名（支持嵌套键，如 "email_notification.smtp_host"）
            value: 配置值

        Returns:
            是否设置成功
        """
        keys = key.split(".")
        config = self._config
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]
        config[keys[-1]] = value
        return True

    def get_all(self) -> Dict[str, Any]:
        """获取所有配置"""
        return self._config.copy()

    def reset_to_default(self) -> None:
        """重置为默认配置"""
        self._config = self.DEFAULT_CONFIG.copy()

    def get_model_path(self) -> str:
        """获取模型路径"""
        return self.get("model_path", self.DEFAULT_CONFIG["model_path"])

    def get_confidence_threshold(self) -> float:
        """获取置信度阈值"""
        return float(self.get("confidence_threshold", self.DEFAULT_CONFIG["confidence_threshold"]))

    def get_position_tolerance(self) -> float:
        """获取位置容差"""
        return float(self.get("position_tolerance", self.DEFAULT_CONFIG["position_tolerance"]))

    def get_alert_db_path(self) -> str:
        """获取告警数据库路径"""
        return self.get("alert_db_path", self.DEFAULT_CONFIG["alert_db_path"])

    def get_drug_data_dir(self) -> str:
        """获取药品数据目录"""
        return self.get("drug_data_dir", self.DEFAULT_CONFIG["drug_data_dir"])

    def get_shelf_layout_dir(self) -> str:
        """获取货架布局目录"""
        return self.get("shelf_layout_dir", self.DEFAULT_CONFIG["shelf_layout_dir"])

    def get_camera_interval(self) -> float:
        """获取摄像头检测间隔"""
        return float(self.get("camera_interval", self.DEFAULT_CONFIG["camera_interval"]))

    def get_log_level(self) -> str:
        """获取日志级别"""
        return self.get("log_level", self.DEFAULT_CONFIG["log_level"])


# 创建模块级默认实例
_default_manager: Optional[ConfigManager] = None


def get_config_manager() -> ConfigManager:
    """获取默认配置管理器实例（单例）"""
    global _default_manager
    if _default_manager is None:
        _default_manager = ConfigManager()
    return _default_manager


def load_config(config_path: Optional[str] = None) -> ConfigManager:
    """加载配置的便捷函数

    Args:
        config_path: 配置文件路径

    Returns:
        ConfigManager 实例
    """
    return ConfigManager(config_path)
