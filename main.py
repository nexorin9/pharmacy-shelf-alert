#!/usr/bin/env python3
"""Pharmacy-Shelf-Alert 统一入口脚本

支持 CLI 模式、Web 模式、单次检测模式。

用法:
    python main.py --cli [CLI命令参数...]
    python main.py --web
    python main.py --detect --image <图片路径> [--shelf-id <货架ID>]

示例:
    python main.py --cli scan --image data/sample_images/shelf_A1_normal_20260408_100000.jpg
    python main.py --cli list-alerts --date 2026-04-08
    python main.py --cli stats --days 7
    python main.py --web
    python main.py --detect --image photo.jpg --shelf-id A1
"""
import os
import sys
import argparse
import subprocess
from pathlib import Path

# 项目版本
__version__ = "1.0.0"
__author__ = "Pharmacy-Shelf-Alert Team"

# 项目根目录
PROJECT_ROOT = Path(__file__).parent.resolve()


def print_banner():
    """打印系统横幅"""
    banner = f"""
╔══════════════════════════════════════════════════════════╗
║          Pharmacy-Shelf-Alert 药房货架预警系统            ║
║                    Version {__version__}                        ║
╚══════════════════════════════════════════════════════════╝
    """
    print(banner)


def print_version():
    """打印版本信息"""
    print(f"Pharmacy-Shelf-Alert v{__version__}")
    print(f"Author: {__author__}")
    print(f"Project root: {PROJECT_ROOT}")


def run_cli(cli_args: list) -> int:
    """运行 CLI 模式

    Args:
        cli_args: 传递给 CLI 的参数列表

    Returns:
        CLI 返回码
    """
    cli_module = PROJECT_ROOT / "src" / "cli" / "main.py"
    if not cli_module.exists():
        print(f"[错误] CLI 模块不存在: {cli_module}")
        return 1

    # 将项目根目录加入 PYTHONPATH
    env = dict(os.environ)
    env["PYTHONPATH"] = str(PROJECT_ROOT)

    result = subprocess.run(
        [sys.executable, str(cli_module)] + cli_args,
        cwd=str(PROJECT_ROOT),
        env=env,
    )
    return result.returncode


def run_web() -> int:
    """运行 Web 模式（Streamlit）

    Returns:
        通常不会返回（Streamlit 持续运行）
    """
    app_file = PROJECT_ROOT / "app.py"
    if not app_file.exists():
        print(f"[错误] Web 应用入口不存在: {app_file}")
        return 1

    print("[启动] 正在启动 Streamlit Web 服务...")
    print(f"[提示] 应用地址: http://localhost:8501")
    print(f"[提示] 按 Ctrl+C 停止服务")
    print()

    env = dict(os.environ)
    env["PYTHONPATH"] = str(PROJECT_ROOT)

    result = subprocess.run(
        [sys.executable, "-m", "streamlit", "run", str(app_file)],
        cwd=str(PROJECT_ROOT),
        env=env,
    )
    return result.returncode


def run_detect(image_path: str, shelf_id: str | None = None,
               confidence: float = 0.25, save_alerts: bool = True) -> int:
    """运行单次检测模式

    Args:
        image_path: 图片路径
        shelf_id: 货架 ID
        confidence: 置信度阈值
        save_alerts: 是否保存告警

    Returns:
        返回码
    """
    from src.detection.pipeline import DetectionPipeline

    print(f"[检测] 图片路径: {image_path}")
    if shelf_id:
        print(f"[检测] 货架ID: {shelf_id}")
    print(f"[检测] 置信度阈值: {confidence}")

    pipeline = DetectionPipeline(
        model_path=None,  # 使用默认模型
        confidence_threshold=confidence,
    )

    try:
        alerts = pipeline.run_single_image(
            image_path=image_path,
            shelf_id=shelf_id,
            save_alerts=save_alerts,
        )

        if not alerts:
            print("\n[结果] 未检测到告警，货架状态正常 ✅")
            return 0

        print(f"\n[结果] 检测到 {len(alerts)} 条告警:")
        for alert in alerts:
            print(f"  - [{alert.alert_type.value}] {alert.drug_name}: {alert.description or '未知'}")
        return 0

    except FileNotFoundError:
        print(f"[错误] 图片文件不存在: {image_path}")
        return 1
    except Exception as e:
        print(f"[错误] 检测失败: {e}")
        import traceback
        traceback.print_exc()
        return 1


def create_parser() -> argparse.ArgumentParser:
    """创建命令行参数解析器"""
    parser = argparse.ArgumentParser(
        prog="python main.py",
        description="药房错位视觉预警系统 - 统一入口",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  %(prog)s --cli scan --image photo.jpg
  %(prog)s --cli list-alerts --date 2026-04-08
  %(prog)s --cli stats --days 7
  %(prog)s --web
  %(prog)s --detect --image photo.jpg --shelf-id A1

详细帮助:
  %(prog)s --cli --help       查看 CLI 命令帮助
  %(prog)s --web --help       查看 Web 模式帮助
        """,
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    parser.add_argument(
        "--cli",
        nargs=argparse.REMAINDER,
        help="启动 CLI 模式，传递参数给 CLI 子系统",
    )
    parser.add_argument(
        "--web",
        action="store_true",
        help="启动 Streamlit Web 界面",
    )
    parser.add_argument(
        "--detect",
        action="store_true",
        help="单次检测模式（需配合 --image 使用）",
    )
    parser.add_argument(
        "--image",
        type=str,
        metavar="PATH",
        help="检测图片路径（用于 --detect 模式）",
    )
    parser.add_argument(
        "--shelf-id",
        type=str,
        metavar="ID",
        help="货架 ID（用于 --detect 模式）",
    )
    parser.add_argument(
        "--confidence",
        type=float,
        default=0.25,
        metavar="THRESHOLD",
        help="检测置信度阈值（默认: 0.25，用于 --detect 模式）",
    )
    parser.add_argument(
        "--no-save",
        action="store_true",
        help="不保存告警到数据库（用于 --detect 模式）",
    )

    return parser


def main() -> int:
    """主入口"""
    parser = create_parser()
    args = parser.parse_args()

    # 无参数时打印帮助
    if len(sys.argv) == 1:
        print_banner()
        parser.print_help()
        print()
        print_version()
        return 0

    # CLI 模式
    if args.cli is not None:
        print_banner()
        print("[模式] CLI 模式\n")
        return run_cli(args.cli)

    # Web 模式
    if args.web:
        print_banner()
        print("[模式] Web 模式\n")
        return run_web()

    # 单次检测模式
    if args.detect:
        if not args.image:
            print("[错误] --detect 模式需要指定 --image 参数")
            return 1
        print_banner()
        print("[模式] 单次检测模式\n")
        return run_detect(
            image_path=args.image,
            shelf_id=args.shelf_id,
            confidence=args.confidence,
            save_alerts=not args.no_save,
        )

    # 默认：打印帮助
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
