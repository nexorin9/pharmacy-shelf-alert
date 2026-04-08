"""统一日志模块

支持：
- 文件和控制台双输出
- 日志轮转（RotatingFileHandler）
- 结构化日志格式（JSON）
- 模块级 logger 获取
"""
import json
import logging
import os
import sys
import time
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional, Dict, Any


class JSONFormatter(logging.Formatter):
    """结构化 JSON 日志格式化器"""

    LEVEL_NAMES = {
        logging.DEBUG: "DEBUG",
        logging.INFO: "INFO",
        logging.WARNING: "WARNING",
        logging.ERROR: "ERROR",
        logging.CRITICAL: "CRITICAL",
    }

    def format(self, record: logging.LogRecord) -> str:
        """将日志记录格式化为 JSON 字符串"""
        log_data: Dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created).isoformat(),
            "level": self.LEVEL_NAMES.get(record.levelno, record.levelname),
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }

        # 添加异常信息
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)

        # 添加额外字段
        if hasattr(record, "extra_data"):
            log_data.update(record.extra_data)

        return json.dumps(log_data, ensure_ascii=False)


class ColoredFormatter(logging.Formatter):
    """带颜色的控制台格式化器"""

    COLORS = {
        "DEBUG": "\033[36m",    # 青色
        "INFO": "\033[32m",     # 绿色
        "WARNING": "\033[33m",  # 黄色
        "ERROR": "\033[31m",    # 红色
        "CRITICAL": "\033[35m", # 紫色
    }
    RESET = "\033[0m"

    def format(self, record: logging.LogRecord) -> str:
        """格式化日志记录"""
        # 使用 levelno 获取原始级别名称，避免被其他 formatter 修改
        levelname = logging.getLevelName(record.levelno)
        color = self.COLORS.get(levelname, "")
        reset = self.RESET if color else ""
        # 不修改 record.levelname，只在格式化时使用带颜色的版本
        colored_levelname = f"{color}{levelname}{reset}"
        record.levelname = colored_levelname
        return super().format(record)


def setup_logger(
    name: str = "pharmacy_shelf_alert",
    level: str = "INFO",
    log_file: Optional[str] = None,
    log_dir: str = "logs",
    max_bytes: int = 10 * 1024 * 1024,  # 10MB
    backup_count: int = 5,
    json_format: bool = False,
    console_output: bool = True,
) -> logging.Logger:
    """设置日志记录器

    Args:
        name: logger 名称
        level: 日志级别 (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: 日志文件名（若为 None 则不写入文件）
        log_dir: 日志目录
        max_bytes: 单个日志文件最大字节数
        backup_count: 保留的备份文件数量
        json_format: 是否使用 JSON 格式化（文件日志）
        console_output: 是否输出到控制台

    Returns:
        配置好的 logger 实例
    """
    logger = logging.getLogger(name)

    # 避免重复添加 handler
    if logger.handlers:
        return logger

    logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    # 处理器列表
    handlers = []

    # 控制台处理器
    if console_output:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.DEBUG)
        console_formatter = ColoredFormatter(
            fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        console_handler.setFormatter(console_formatter)
        handlers.append(console_handler)

    # 文件处理器（带轮转）
    if log_file:
        log_path = Path(log_dir)
        log_path.mkdir(parents=True, exist_ok=True)
        full_log_path = log_path / log_file

        file_handler = RotatingFileHandler(
            filename=str(full_log_path),
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding="utf-8",
        )
        file_handler.setLevel(logging.DEBUG)

        if json_format:
            file_formatter = JSONFormatter()
        else:
            file_formatter = logging.Formatter(
                fmt="%(asctime)s [%(levelname)s] %(name)s (%(module)s:%(funcName)s:%(lineno)d): %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S"
            )
        file_handler.setFormatter(file_formatter)
        handlers.append(file_handler)

    # 添加所有处理器
    for handler in handlers:
        logger.addHandler(handler)

    return logger


def get_logger(name: str) -> logging.Logger:
    """获取模块级 logger

    推荐在各模块中使用：
        from src.utils.logging import get_logger
        logger = get_logger(__name__)

    Args:
        name: logger 名称，通常使用 __name__

    Returns:
        logger 实例
    """
    return logging.getLogger(name)


class LogContext:
    """日志上下文管理器，用于添加额外字段"""

    def __init__(self, logger: logging.Logger, **kwargs):
        self.logger = logger
        self.extra = kwargs
        self.old_factory = None

    def __enter__(self):
        self.old_factory = logging.getLogRecordFactory()

        def record_factory(*args, **kwargs):
            record = self.old_factory(*args, **kwargs)
            record.extra_data = self.extra
            return record

        logging.setLogRecordFactory(record_factory)
        return self

    def __exit__(self, *args):
        logging.setLogRecordFactory(self.old_factory)


def set_log_level(logger: logging.Logger, level: str) -> None:
    """动态设置日志级别

    Args:
        logger: logger 实例
        level: 日志级别 (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    """
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    for handler in logger.handlers:
        handler.setLevel(getattr(logging, level.upper(), logging.INFO))


def add_log_file(
    logger: logging.Logger,
    log_file: str,
    log_dir: str = "logs",
    level: str = "DEBUG",
    json_format: bool = False,
) -> None:
    """动态添加日志文件处理器

    Args:
        logger: logger 实例
        log_file: 日志文件名
        log_dir: 日志目录
        level: 日志级别
        json_format: 是否使用 JSON 格式
    """
    log_path = Path(log_dir)
    log_path.mkdir(parents=True, exist_ok=True)
    full_path = log_path / log_file

    handler = RotatingFileHandler(
        filename=str(full_path),
        maxBytes=10 * 1024 * 1024,  # 10MB
        backupCount=5,
        encoding="utf-8",
    )
    handler.setLevel(getattr(logging, level.upper(), logging.DEBUG))

    if json_format:
        formatter = JSONFormatter()
    else:
        formatter = logging.Formatter(
            fmt="%(asctime)s [%(levelname)s] %(name)s (%(module)s:%(funcName)s:%(lineno)d): %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
    handler.setFormatter(formatter)
    logger.addHandler(handler)


# 默认 logger 实例
_default_logger: Optional[logging.Logger] = None


def get_default_logger() -> logging.Logger:
    """获取默认 logger（已配置好文件和控制台输出）"""
    global _default_logger
    if _default_logger is None:
        _default_logger = setup_logger(
            name="pharmacy_shelf_alert",
            level=os.environ.get("LOG_LEVEL", "INFO"),
            log_file="app.log",
            log_dir="logs",
            json_format=False,
        )
    return _default_logger
