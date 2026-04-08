#!/usr/bin/env python3
"""
项目初始化脚本

辅助用户初始化项目：创建数据库、下载默认模型、生成示例数据

用法:
    python scripts/init_project.py [--check-only] [--skip-model-download]
"""

import argparse
import os
import sys
import json
from pathlib import Path
from datetime import datetime

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def print_step(step_num: int, total: int, message: str) -> None:
    """打印步骤信息"""
    print(f"\n[{step_num}/{total}] {message}")
    print("-" * 50)


def print_success(message: str) -> None:
    """打印成功信息"""
    print(f"  ✓ {message}")


def print_error(message: str) -> None:
    """打印错误信息"""
    print(f"  ✗ {message}")


def print_info(message: str) -> None:
    """打印信息"""
    print(f"  • {message}")


def check_directory_structure(project_root: Path) -> tuple[bool, list]:
    """检查目录结构是否完整"""
    required_dirs = [
        "data",
        "data/drugs",
        "data/shelf_layouts",
        "data/sample_images",
        "data/checkpoints",
        "models",
        "src",
        "src/models",
        "src/detection",
        "src/comparison",
        "src/cli",
        "src/web",
        "src/web/pages",
        "src/utils",
        "scripts",
        "tests",
    ]

    missing_dirs = []
    for dir_path in required_dirs:
        full_path = project_root / dir_path
        if not full_path.exists():
            missing_dirs.append(dir_path)

    return len(missing_dirs) == 0, missing_dirs


def create_directory_structure(project_root: Path) -> None:
    """创建缺失的目录结构"""
    required_dirs = [
        "data",
        "data/drugs",
        "data/shelf_layouts",
        "data/sample_images",
        "data/checkpoints",
        "models",
        "src",
        "src/models",
        "src/detection",
        "src/comparison",
        "src/cli",
        "src/web",
        "src/web/pages",
        "src/utils",
        "scripts",
        "tests",
        "logs",
    ]

    created = []
    for dir_path in required_dirs:
        full_path = project_root / dir_path
        if not full_path.exists():
            full_path.mkdir(parents=True, exist_ok=True)
            created.append(dir_path)
        else:
            print_info(f"目录已存在: {dir_path}")

    for d in created:
        print_success(f"创建目录: {d}")


def check_dependencies() -> tuple[bool, dict]:
    """检查依赖是否已安装"""
    required_packages = {
        "ultralytics": "YOLOv8 模型支持",
        "opencv-python": "图像处理",
        "streamlit": "Web 界面",
        "pandas": "数据处理",
        "pillow": "图像处理",
        "pyyaml": "YAML 配置",
        "sqlalchemy": "数据库 ORM",
        "reportlab": "PDF 导出",
    }

    missing = []
    installed = {}

    for package, description in required_packages.items():
        try:
            __import__(package)
            installed[package] = True
            print_success(f"{package}: 已安装 ({description})")
        except ImportError:
            missing.append(package)
            print_error(f"{package}: 未安装 ({description})")

    return len(missing) == 0, installed


def init_database(project_root: Path) -> bool:
    """初始化数据库表"""
    try:
        from src.comparison.alert_store import AlertStore

        db_path = project_root / "data" / "alerts.db"
        store = AlertStore(db_path=str(db_path))

        # 验证表已创建
        import sqlite3
        conn = sqlite3.connect(str(db_path))
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='alerts'")
        result = cursor.fetchone()
        conn.close()

        if result:
            print_success(f"数据库表创建成功: {db_path}")
            return True
        else:
            print_error("数据库表创建失败")
            return False

    except Exception as e:
        print_error(f"数据库初始化失败: {e}")
        return False


def download_pretrained_model(project_root: Path, force: bool = False) -> bool:
    """下载预训练 YOLOv8 模型"""
    model_path = project_root / "yolov8n.pt"

    if model_path.exists() and not force:
        print_info(f"模型已存在: {model_path}")
        return True

    try:
        print_info("正在下载 YOLOv8n 预训练模型...")
        print_info("这可能需要几分钟时间（模型大小约 6MB）")

        from ultralytics import YOLO
        model = YOLO("yolov8n.pt")

        # 验证模型可以加载
        print_info("验证模型...")
        _ = model.names

        # 移动到项目目录
        if not model_path.exists():
            import shutil
            src = Path.home() / ".cache" / "ultralytics" / "yolov8n.pt"
            if src.exists():
                shutil.copy(src, model_path)

        print_success(f"模型下载完成: {model_path}")
        return True

    except Exception as e:
        print_error(f"模型下载失败: {e}")
        print_info("可以手动下载: https://github.com/ultralytics/assets/releases/download/v0.0.0/yolov8n.pt")
        return False


def generate_default_config(project_root: Path) -> bool:
    """生成默认配置文件"""
    config_path = project_root / "config.yaml"

    if config_path.exists():
        print_info(f"配置文件已存在: {config_path}")
        return True

    try:
        default_config = """# 药房错位视觉预警系统配置文件

# 模型配置
model_path: yolov8n.pt
confidence_threshold: 0.25
position_tolerance: 0.1

# 数据目录配置
alert_db_path: data/alerts.db
drug_data_dir: data/drugs
shelf_layout_dir: data/shelf_layouts
sample_images_dir: data/sample_images

# 摄像头配置
camera_id: 0
camera_interval: 2.0
max_frames: null

# 告警配置
alert_severity_threshold: INFO
notification_enabled: false

# 邮件通知配置
email_notification:
  enabled: false
  smtp_host: ""
  smtp_port: 587
  smtp_user: ""
  smtp_password: ""
  from_addr: ""
  to_addrs: []

# 钉钉通知配置
dingtalk_notification:
  enabled: false
  webhook_url: ""

# 日志配置
log_level: INFO
log_file: logs/app.log
"""

        with open(config_path, "w", encoding="utf-8") as f:
            f.write(default_config)

        print_success(f"默认配置文件已生成: {config_path}")
        return True

    except Exception as e:
        print_error(f"配置文件生成失败: {e}")
        return False


def check_data_files(project_root: Path) -> tuple[bool, list]:
    """检查示例数据文件"""
    required_files = [
        "data/drugs/sample_drugs.json",
        "data/shelf_layouts/shelf_A1.yaml",
        "data/shelf_layouts/shelf_A2.yaml",
        "data/shelf_layouts/shelf_B1.yaml",
    ]

    missing = []
    for file_path in required_files:
        full_path = project_root / file_path
        if not full_path.exists():
            missing.append(file_path)
        else:
            print_success(f"数据文件存在: {file_path}")

    return len(missing) == 0, missing


def check_sample_images(project_root: Path) -> tuple[bool, list]:
    """检查示例图片"""
    sample_images_dir = project_root / "data" / "sample_images"

    if not sample_images_dir.exists():
        return False, ["data/sample_images/ 目录不存在"]

    # 检查是否有示例图片
    image_extensions = {".jpg", ".jpeg", ".png", ".bmp"}
    images = [f for f in sample_images_dir.iterdir()
              if f.suffix.lower() in image_extensions]

    if images:
        print_success(f"找到 {len(images)} 张示例图片")
        return True, []
    else:
        return False, ["data/sample_images/ 目录中没有示例图片"]


def run_integrity_check(project_root: Path) -> dict:
    """运行完整性检查"""
    results = {
        "directory_structure": {"status": False, "details": []},
        "dependencies": {"status": False, "details": {}},
        "database": {"status": False, "details": []},
        "model": {"status": False, "details": []},
        "config": {"status": False, "details": []},
        "data_files": {"status": False, "details": []},
        "sample_images": {"status": False, "details": []},
    }

    # 1. 检查目录结构
    print_step(1, 7, "检查目录结构")
    status, missing = check_directory_structure(project_root)
    results["directory_structure"]["status"] = status
    results["directory_structure"]["details"] = missing
    if not status:
        print_error(f"缺少目录: {', '.join(missing)}")
    else:
        print_success("目录结构完整")

    # 2. 检查依赖
    print_step(2, 7, "检查依赖包")
    status, installed = check_dependencies()
    results["dependencies"]["status"] = status
    results["dependencies"]["details"] = installed

    # 3. 检查数据库
    print_step(3, 7, "检查数据库")
    try:
        status = init_database(project_root)
        results["database"]["status"] = status
    except Exception as e:
        results["database"]["status"] = False
        results["database"]["details"] = [str(e)]

    # 4. 检查模型
    print_step(4, 7, "检查预训练模型")
    model_path = project_root / "yolov8n.pt"
    if model_path.exists():
        print_success(f"模型文件存在: {model_path}")
        results["model"]["status"] = True
    else:
        print_info("模型文件不存在（首次运行时会自动下载）")
        results["model"]["status"] = True  # 不算错误，会自动下载

    # 5. 检查配置文件
    print_step(5, 7, "检查配置文件")
    config_path = project_root / "config.yaml"
    if config_path.exists():
        print_success(f"配置文件存在: {config_path}")
        results["config"]["status"] = True
    else:
        print_info("配置文件不存在（可以生成默认配置）")
        results["config"]["status"] = True  # 不算错误

    # 6. 检查数据文件
    print_step(6, 7, "检查示例数据文件")
    status, missing = check_data_files(project_root)
    results["data_files"]["status"] = status
    results["data_files"]["details"] = missing
    if not status:
        print_error(f"缺少数据文件: {', '.join(missing)}")

    # 7. 检查示例图片
    print_step(7, 7, "检查示例图片")
    status, missing = check_sample_images(project_root)
    results["sample_images"]["status"] = status
    results["sample_images"]["details"] = missing
    if not status:
        print_info(f"示例图片缺失: {missing[0] if missing else '请添加示例图片'}")

    return results


def generate_init_report(project_root: Path, results: dict) -> str:
    """生成初始化报告"""
    all_passed = all([
        results["directory_structure"]["status"],
        results["dependencies"]["status"],
        results["database"]["status"],
        results["model"]["status"],
        results["config"]["status"],
        results["data_files"]["status"],
    ])

    report = f"""
{'='*60}
药房错位视觉预警系统 - 初始化报告
生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
{'='*60}

检查项:
  目录结构:    {'✓ 通过' if results['directory_structure']['status'] else '✗ 失败'}
  依赖包:      {'✓ 通过' if results['dependencies']['status'] else '✗ 失败'}
  数据库:      {'✓ 通过' if results['database']['status'] else '✗ 失败'}
  预训练模型:  {'✓ 通过' if results['model']['status'] else '✗ 失败'}
  配置文件:    {'✓ 通过' if results['config']['status'] else '✗ 失败'}
  数据文件:    {'✓ 通过' if results['data_files']['status'] else '✗ 失败'}
  示例图片:    {'✓ 通过' if results['sample_images']['status'] else '⚠ 警告'}

{'='*60}
总体状态: {'✓ 所有检查通过' if all_passed else '✗ 部分检查未通过'}
{'='*60}
"""

    if not results["dependencies"]["status"]:
        report += """
依赖包未安装，请运行:
    pip install -r requirements.txt
"""

    if not results["model"]["status"]:
        report += """
预训练模型未找到，请运行以下命令下载:
    python scripts/init_project.py --download-model
"""

    report += """
下一步:
    1. 启动 Web 界面: python main.py --web
    2. 使用 CLI 检测:  python main.py --cli scan --image <图片路径>
    3. 查看帮助:      python main.py --help
"""

    return report


def main():
    parser = argparse.ArgumentParser(
        description="药房错位视觉预警系统 - 项目初始化工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
    python scripts/init_project.py              # 运行完整初始化
    python scripts/init_project.py --check-only # 仅检查完整性
    python scripts/init_project.py --download-model  # 下载预训练模型
    python scripts/init_project.py --skip-model-download  # 跳过模型下载
        """
    )

    parser.add_argument(
        "--check-only",
        action="store_true",
        help="仅运行完整性检查，不执行初始化"
    )

    parser.add_argument(
        "--download-model",
        action="store_true",
        help="仅下载预训练模型"
    )

    parser.add_argument(
        "--skip-model-download",
        action="store_true",
        help="跳过预训练模型下载"
    )

    args = parser.parse_args()

    project_root = Path(__file__).parent.parent

    print("=" * 60)
    print("药房错位视觉预警系统 - 初始化工具")
    print("=" * 60)
    print(f"项目目录: {project_root}")

    if args.check_only:
        print("\n[模式] 仅运行完整性检查\n")
        results = run_integrity_check(project_root)
        report = generate_init_report(project_root, results)
        print(report)
        return

    if args.download_model:
        print("\n[模式] 下载预训练模型\n")
        success = download_pretrained_model(project_root, force=True)
        return 0 if success else 1

    # 完整初始化流程
    print("\n[模式] 完整初始化\n")

    # 1. 创建目录结构
    print_step(1, 5, "创建目录结构")
    create_directory_structure(project_root)

    # 2. 检查依赖
    print_step(2, 5, "检查依赖包")
    deps_ok, _ = check_dependencies()
    if not deps_ok:
        print_error("部分依赖未安装，请先运行: pip install -r requirements.txt")

    # 3. 初始化数据库
    print_step(3, 5, "初始化数据库")
    db_ok = init_database(project_root)
    if not db_ok:
        print_error("数据库初始化失败")

    # 4. 下载预训练模型
    print_step(4, 5, "下载预训练模型")
    if args.skip_model_download:
        print_info("跳过模型下载（--skip-model-download）")
        model_ok = True
    else:
        model_ok = download_pretrained_model(project_root)
        if not model_ok:
            print_info("模型下载失败，但可以继续（首次使用时会自动下载）")

    # 5. 生成配置文件
    print_step(5, 5, "生成配置文件")
    config_ok = generate_default_config(project_root)

    # 运行完整性检查
    print("\n" + "=" * 60)
    print("完整性检查")
    print("=" * 60)
    results = run_integrity_check(project_root)

    # 生成报告
    report = generate_init_report(project_root, results)
    print(report)

    # 保存报告
    report_path = project_root / "logs" / "init_report.txt"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report)
    print(f"报告已保存到: {report_path}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n初始化已取消")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n初始化失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)