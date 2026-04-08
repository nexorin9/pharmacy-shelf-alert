"""CLI 入口模块 - 支持 scan, list-alerts, stats, config 命令"""
import argparse
import sys
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.detection.pipeline import DetectionPipeline
from src.comparison.alert_store import AlertStore
from src.models import AlertType, AlertSeverity
from src.cli.help import get_help, print_error_help, print_example_output


def create_parser() -> argparse.ArgumentParser:
    """创建命令行参数解析器"""
    parser = argparse.ArgumentParser(
        prog="pharmacy-shelf-alert",
        description="药房错位视觉预警系统 - CLI 工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    subparsers = parser.add_subparsers(dest="command", help="可用命令")

    # ========== scan 命令 ==========
    scan_parser = subparsers.add_parser(
        "scan",
        help="执行货架检测",
        description="对图片或摄像头进行货架药品检测",
    )
    scan_parser.add_argument(
        "--image",
        type=str,
        metavar="PATH",
        help="单张图片路径",
    )
    scan_parser.add_argument(
        "--batch",
        type=str,
        metavar="DIR",
        help="批量图片目录",
    )
    scan_parser.add_argument(
        "--camera",
        action="store_true",
        help="启用摄像头实时检测",
    )
    scan_parser.add_argument(
        "--camera-id",
        type=int,
        default=0,
        metavar="ID",
        help="摄像头 ID（默认: 0）",
    )
    scan_parser.add_argument(
        "--shelf-id",
        type=str,
        metavar="ID",
        help="指定货架 ID",
    )
    scan_parser.add_argument(
        "--interval",
        type=float,
        default=2.0,
        metavar="SEC",
        help="实时检测间隔秒数（默认: 2.0）",
    )
    scan_parser.add_argument(
        "--max-frames",
        type=int,
        metavar="N",
        help="实时检测最大帧数（默认: 无限）",
    )
    scan_parser.add_argument(
        "--no-save",
        action="store_true",
        help="不保存告警到数据库",
    )
    scan_parser.add_argument(
        "--model-path",
        type=str,
        metavar="PATH",
        help="YOLOv8 模型路径",
    )
    scan_parser.add_argument(
        "--confidence",
        type=float,
        default=0.25,
        metavar="THRESHOLD",
        help="检测置信度阈值（默认: 0.25）",
    )

    # ========== list-alerts 命令 ==========
    alerts_parser = subparsers.add_parser(
        "list-alerts",
        help="查询告警记录",
        description="查询历史告警记录",
    )
    alerts_parser.add_argument(
        "--date",
        type=str,
        metavar="YYYY-MM-DD",
        help="查询日期（单一日期）",
    )
    alerts_parser.add_argument(
        "--start-date",
        type=str,
        metavar="YYYY-MM-DD",
        help="开始日期",
    )
    alerts_parser.add_argument(
        "--end-date",
        type=str,
        metavar="YYYY-MM-DD",
        help="结束日期",
    )
    alerts_parser.add_argument(
        "--shelf",
        type=str,
        metavar="SHELF_ID",
        help="按货架 ID 筛选",
    )
    alerts_parser.add_argument(
        "--type",
        type=str,
        choices=["MISSING", "EXTRA", "MISPLACED"],
        metavar="TYPE",
        help="按告警类型筛选",
    )
    alerts_parser.add_argument(
        "--severity",
        type=str,
        choices=["INFO", "WARNING", "CRITICAL"],
        metavar="LEVEL",
        help="按严重等级筛选",
    )
    alerts_parser.add_argument(
        "--limit",
        type=int,
        default=100,
        metavar="N",
        help="返回记录数量（默认: 100）",
    )
    alerts_parser.add_argument(
        "--format",
        type=str,
        choices=["table", "json", "csv"],
        default="table",
        metavar="FORMAT",
        help="输出格式（默认: table）",
    )

    # ========== stats 命令 ==========
    stats_parser = subparsers.add_parser(
        "stats",
        help="获取告警统计",
        description="获取告警统计信息",
    )
    stats_parser.add_argument(
        "--start-date",
        type=str,
        metavar="YYYY-MM-DD",
        help="开始日期",
    )
    stats_parser.add_argument(
        "--end-date",
        type=str,
        metavar="YYYY-MM-DD",
        help="结束日期",
    )
    stats_parser.add_argument(
        "--days",
        type=int,
        default=7,
        metavar="N",
        help="统计最近 N 天（默认: 7）",
    )
    stats_parser.add_argument(
        "--format",
        type=str,
        choices=["table", "json"],
        default="table",
        metavar="FORMAT",
        help="输出格式（默认: table）",
    )

    # ========== config 命令 ==========
    config_parser = subparsers.add_parser(
        "config",
        help="管理系统配置",
        description="查看或修改系统配置",
    )
    config_parser.add_argument(
        "--show",
        action="store_true",
        help="显示当前配置",
    )
    config_parser.add_argument(
        "--set",
        type=str,
        nargs=2,
        metavar=("KEY", "VALUE"),
        help="设置配置项（格式: --set KEY VALUE）",
    )
    config_parser.add_argument(
        "--list",
        action="store_true",
        help="列出所有可配置项",
    )

    return parser


def parse_date(date_str: Optional[str]) -> Optional[datetime]:
    """解析日期字符串"""
    if not date_str:
        return None
    try:
        return datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        return None


def handle_scan(args) -> int:
    """处理 scan 命令"""
    # 初始化检测流程
    pipeline = DetectionPipeline(
        model_path=args.model_path,
        confidence_threshold=args.confidence,
    )

    save_alerts = not args.no_save

    # 单图检测
    if args.image:
        print(f"[scan] 开始检测单张图片: {args.image}")
        alerts = pipeline.run_single_image(
            image_path=args.image,
            shelf_id=args.shelf_id,
            save_alerts=save_alerts,
        )
        print_scan_results(alerts)
        return 0

    # 批量检测
    if args.batch:
        print(f"[scan] 开始批量检测目录: {args.batch}")
        alerts = pipeline.run_batch(
            image_dir=args.batch,
            shelf_id=args.shelf_id,
            save_alerts=save_alerts,
        )
        print_scan_results(alerts)
        return 0

    # 实时检测
    if args.camera:
        print(f"[scan] 开始摄像头实时检测，摄像头ID: {args.camera_id}，间隔: {args.interval}s")
        pipeline.run_realtime(
            camera_id=args.camera_id,
            shelf_id=args.shelf_id,
            save_alerts=save_alerts,
            interval=args.interval,
            max_frames=args.max_frames,
        )
        return 0

    # 无有效参数
    print("[scan] 错误: 请指定 --image, --batch 或 --camera 之一")
    return 1


def print_scan_results(alerts: list) -> None:
    """打印检测结果摘要"""
    if not alerts:
        print("[scan] 未检测到告警")
        return

    missing = sum(1 for a in alerts if a.alert_type.value == "MISSING")
    extra = sum(1 for a in alerts if a.alert_type.value == "EXTRA")
    misplaced = sum(1 for a in alerts if a.alert_type.value == "MISPLACED")

    print(f"[scan] 检测完成，共 {len(alerts)} 条告警:")
    print(f"  - 缺失 (MISSING): {missing}")
    print(f"  - 多余 (EXTRA): {extra}")
    print(f"  - 错位 (MISPLACED): {misplaced}")


def handle_list_alerts(args) -> int:
    """处理 list-alerts 命令"""
    store = AlertStore()

    # 查询告警
    if args.shelf:
        alerts = store.get_alerts_by_shelf(args.shelf)
    elif args.type:
        alerts = store.get_alerts_by_type(AlertType(args.type))
    elif args.severity:
        alerts = store.get_alerts_by_severity(AlertSeverity(args.severity))
    elif args.start_date or args.end_date:
        start = parse_date(args.start_date)
        end = parse_date(args.end_date)
        if args.end_date and end:
            end = end + timedelta(days=1)  # 包含结束日期
        alerts = store.get_alerts_by_date(start_date=start, end_date=end)
    elif args.date:
        date = parse_date(args.date)
        if date:
            alerts = store.get_alerts_by_date(start_date=date, end_date=date + timedelta(days=1))
        else:
            print("[list-alerts] 错误: 无效的日期格式，请使用 YYYY-MM-DD")
            return 1
    else:
        alerts = store.get_all_alerts(limit=args.limit)

    # 应用限制
    alerts = alerts[:args.limit]

    # 输出结果
    if not alerts:
        print("[list-alerts] 没有找到告警记录")
        return 0

    if args.format == "json":
        output = [a.to_dict() for a in alerts]
        print(json.dumps(output, ensure_ascii=False, indent=2))
    elif args.format == "csv":
        print("id,drug_id,drug_name,alert_type,severity,timestamp,description")
        for a in alerts:
            print(f"{a.id},{a.drug_id},{a.drug_name},{a.alert_type.value},{a.severity.value},{a.timestamp.isoformat()},{a.description or ''}")
    else:  # table
        print(f"[list-alerts] 共 {len(alerts)} 条告警记录:")
        print("-" * 100)
        print(f"{'时间':<20} {'类型':<12} {'严重性':<10} {'药品':<15} {'位置'}")
        print("-" * 100)
        for a in alerts:
            pos_str = str(a.expected_position) if a.expected_position else "N/A"
            print(f"{a.timestamp.strftime('%Y-%m-%d %H:%M'):<20} {a.alert_type.value:<12} {a.severity.value:<10} {a.drug_name:<15} {pos_str}")

    return 0


def handle_stats(args) -> int:
    """处理 stats 命令"""
    store = AlertStore()

    # 解析日期
    start_date = parse_date(args.start_date) if args.start_date else None
    end_date = parse_date(args.end_date) if args.end_date else None

    # 获取统计
    if start_date or end_date:
        stats = store.get_alert_stats(start_date=start_date, end_date=end_date)
    else:
        stats = store.get_alert_stats(
            start_date=datetime.now() - timedelta(days=args.days),
            end_date=datetime.now()
        )

    # 输出结果
    if args.format == "json":
        print(json.dumps(stats, ensure_ascii=False, indent=2))
    else:  # table
        print("[stats] 告警统计:")
        print("-" * 50)
        print(f"  总告警数:     {stats['total_count']}")
        print(f"  - 缺失:       {stats['missing_count']}")
        print(f"  - 多余:       {stats['extra_count']}")
        print(f"  - 错位:       {stats['misplaced_count']}")
        print("-" * 50)
        print(f"  严重程度:")
        print(f"  - 严重 (CRITICAL):  {stats['critical_count']}")
        print(f"  - 警告 (WARNING):   {stats['warning_count']}")
        print(f"  - 信息 (INFO):      {stats['info_count']}")
        print("-" * 50)
        print(f"  涉及药品数: {stats['unique_drugs']}")
        print(f"  涉及货架数: {stats['unique_shelves']}")

        # 每日趋势
        daily = store.get_daily_stats(days=args.days)
        if daily:
            print("-" * 50)
            print(f"  每日趋势 (最近 {len(daily)} 天):")
            for day in daily:
                print(f"    {day['date']}: 总计={day['count']}, 缺失={day['missing']}, 多余={day['extra']}, 错位={day['misplaced']}")

    return 0


def handle_config(args) -> int:
    """处理 config 命令"""
    config_file = project_root / "config.yaml"

    # 读取当前配置
    current_config = {}
    if config_file.exists():
        try:
            import yaml
            with open(config_file, "r", encoding="utf-8") as f:
                current_config = yaml.safe_load(f) or {}
        except Exception:
            pass

    # 列出所有配置项
    if args.list:
        print("[config] 可配置项:")
        print("  model_path          - YOLOv8 模型路径")
        print("  confidence_threshold - 检测置信度阈值 (0.0-1.0)")
        print("  position_tolerance  - 位置容差 (0.0-1.0)")
        print("  alert_db_path       - 告警数据库路径")
        print("  drug_data_dir       - 药品数据目录")
        print("  shelf_layout_dir    - 货架布局目录")
        print("  camera_interval      - 摄像头检测间隔(秒)")
        return 0

    # 显示配置
    if args.show:
        print("[config] 当前配置:")
        if current_config:
            for key, value in current_config.items():
                print(f"  {key}: {value}")
        else:
            print("  (未配置，使用默认参数)")
        return 0

    # 设置配置
    if args.set:
        key, value = args.set
        # 类型转换
        if key in ("confidence_threshold", "position_tolerance", "camera_interval"):
            try:
                value = float(value)
            except ValueError:
                print(f"[config] 错误: {key} 需要数值类型")
                return 1
        elif key == "camera_id":
            value = int(value)

        # 更新配置
        current_config[key] = value

        # 保存
        try:
            import yaml
            with open(config_file, "w", encoding="utf-8") as f:
                yaml.dump(current_config, f, allow_unicode=True, default_flow_style=False)
            print(f"[config] 已设置 {key} = {value}")
        except Exception as e:
            print(f"[config] 保存配置失败: {e}")
            return 1
        return 0

    # 无参数时显示帮助
    print("[config] 请指定 --show, --list 或 --set")
    return 1


def main():
    """CLI 主入口"""
    parser = create_parser()
    args = parser.parse_args()

    if not args.command:
        # 无命令时显示主帮助
        get_help()
        return 0

    # 处理 --help 参数
    if hasattr(args, 'help_flag') and args.help_flag:
        get_help(args.command)
        return 0

    try:
        if args.command == "scan":
            return handle_scan(args)
        elif args.command == "list-alerts":
            return handle_list_alerts(args)
        elif args.command == "stats":
            return handle_stats(args)
        elif args.command == "config":
            return handle_config(args)
        else:
            print_error_help("unknown_command")
            return 1
    except KeyboardInterrupt:
        print("\n[中断] 操作已取消")
        return 130
    except Exception as e:
        print(f"[错误] {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
