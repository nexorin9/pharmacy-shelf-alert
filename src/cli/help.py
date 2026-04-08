"""CLI 帮助文档模块 - 提供详细的帮助文本和使用示例"""
import sys
from typing import Optional


# ANSI 颜色码
class Colors:
    HEADER = "\033[95m"
    BLUE = "\033[94m"
    CYAN = "\033[96m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RESET = "\033[0m"


def colored(text: str, color: str) -> str:
    """为文本添加颜色"""
    return f"{color}{text}{Colors.RESET}"


def print_banner():
    """打印 CLI 横幅"""
    banner = f"""
{Colors.CYAN}╔══════════════════════════════════════════════════════════════════╗
║                   {Colors.BOLD}药房错位视觉预警系统 - CLI{Colors.RESET}{Colors.CYAN}                      ║
║              Pharmacy Shelf Alert - Command Line Interface             ║
╚══════════════════════════════════════════════════════════════════╝{Colors.RESET}
"""
    print(banner)


def print_main_help():
    """打印主帮助信息"""
    print_banner()
    print(f"""
{Colors.BOLD}用法:{Colors.RESET}
  {Colors.GREEN}python main.py --cli <命令> [选项]{Colors.RESET}
  {Colors.GREEN}python main.py --cli scan --image path/to/image.jpg{Colors.RESET}

{Colors.BOLD}可用命令:{Colors.RESET}
  {Colors.CYAN}scan{Colors.RESET}         执行货架药品检测
  {Colors.CYAN}list-alerts{Colors.RESET}  查询历史告警记录
  {Colors.CYAN}stats{Colors.RESET}        获取告警统计信息
  {Colors.CYAN}config{Colors.RESET}       管理系统配置

{Colors.BOLD}其他选项:{Colors.RESET}
  {Colors.YELLOW}--help{Colors.RESET}, {Colors.YELLOW}-h{Colors.RESET}     显示帮助信息
  {Colors.YELLOW}--version{Colors.RESET}      显示版本信息

{Colors.BOLD}快速开始:{Colors.RESET}
  1. {Colors.GREEN}python main.py --cli scan --image data/sample_images/shelf_A1_normal_20260408_100000.jpg --shelf-id A1{Colors.RESET}
  2. {Colors.GREEN}python main.py --cli list-alerts{Colors.RESET}
  3. {Colors.GREEN}python main.py --cli stats --days 7{Colors.RESET}

{Colors.BOLD}使用 Web 界面:{Colors.RESET}
  {Colors.GREEN}python main.py --web{Colors.RESET}
  访问 http://localhost:8501

{Colors.DIM}输入 `python main.py --cli <命令> --help` 查看特定命令的详细帮助{Colors.RESET}
""")


def print_scan_help():
    """打印 scan 命令的详细帮助"""
    print(f"""
{Colors.BOLD}{Colors.CYAN}══════════════════════════════════════════════════════════════════{Colors.RESET}
{Colors.BOLD}  scan 命令 - 执行货架药品检测{Colors.RESET}
{Colors.BOLD}{Colors.CYAN}══════════════════════════════════════════════════════════════════{Colors.RESET}

{Colors.BOLD}功能说明:{Colors.RESET}
  对图片或摄像头进行货架药品检测，识别药盒位置，与库存系统
  比对后发现 MISSING（缺失）、EXTRA（多余）、MISPLACED（错位）
  三种异常情况时生成告警。

{Colors.BOLD}用法:{Colors.RESET}
  {Colors.GREEN}python main.py --cli scan --image <图片路径> [选项]{Colors.RESET}
  {Colors.GREEN}python main.py --cli scan --batch <目录路径> [选项]{Colors.RESET}
  {Colors.GREEN}python main.py --cli scan --camera [选项]{Colors.RESET}

{Colors.BOLD}检测模式:{Colors.RESET}
  {Colors.CYAN}--image PATH{Colors.RESET}   单张图片检测
  {Colors.CYAN}--batch DIR{Colors.RESET}     批量检测目录中的所有图片
  {Colors.CYAN}--camera{Colors.RESET}         启用摄像头实时检测

{Colors.BOLD}通用选项:{Colors.RESET}
  {Colors.YELLOW}--shelf-id <ID>{Colors.RESET}       指定货架 ID（如 A1、A2、B1）
  {Colors.YELLOW}--confidence <0.0-1.0>{Colors.RESET} 检测置信度阈值（默认: 0.25）
  {Colors.YELLOW}--no-save{Colors.RESET}            不保存告警到数据库
  {Colors.YELLOW}--model-path <PATH>{Colors.RESET}   指定 YOLOv8 模型路径

{Colors.BOLD}实时检测选项:{Colors.RESET}
  {Colors.YELLOW}--camera-id <ID>{Colors.RESET}      摄像头 ID（默认: 0）
  {Colors.YELLOW}--interval <SEC>{Colors.RESET}      检测间隔秒数（默认: 2.0）
  {Colors.YELLOW}--max-frames <N>{Colors.RESET}       最大帧数（默认: 无限）

{Colors.BOLD}使用示例:{Colors.RESET}
  {Colors.DIM}# 单张图片检测{Colors.RESET}
  {Colors.GREEN}python main.py --cli scan --image data/sample_images/shelf_A1_normal_20260408_100000.jpg --shelf-id A1{Colors.RESET}

  {Colors.DIM}# 批量检测整个目录{Colors.RESET}
  {Colors.GREEN}python main.py --cli scan --batch data/sample_images/ --shelf-id A1{Colors.RESET}

  {Colors.DIM}# 使用默认摄像头实时检测{Colors.RESET}
  {Colors.GREEN}python main.py --cli scan --camera --shelf-id A1{Colors.RESET}

  {Colors.DIM}# 高灵敏度检测{Colors.RESET}
  {Colors.GREEN}python main.py --cli scan --image photo.jpg --confidence 0.15 --shelf-id A1{Colors.RESET}

  {Colors.DIM}# 不保存告警到数据库（仅查看检测结果）{Colors.RESET}
  {Colors.GREEN}python main.py --cli scan --image photo.jpg --no-save{Colors.RESET}

{Colors.BOLD}输出示例:{Colors.RESET}
  {Colors.DIM}# 正常检测结果{Colors.RESET}
  {Colors.GREEN}[scan] 开始检测单张图片: shelf_A1_normal.jpg
  [scan] 检测完成，共 0 条告警{Colors.RESET}

  {Colors.DIM}# 发现异常{Colors.RESET}
  {Colors.YELLOW}[scan] 检测完成，共 3 条告警:
    - 缺失 (MISSING): 1
    - 多余 (EXTRA): 1
    - 错位 (MISPLACED): 1{Colors.RESET}

{Colors.BOLD}注意事项:{Colors.RESET}
  {Colors.RED}•{Colors.RESET} 批量检测支持断点续检，已处理的图片会自动跳过
  {Colors.RED}•{Colors.RESET} 摄像头实时检测按 {Colors.CYAN}Ctrl+C{Colors.RESET} 优雅退出
  {Colors.RED}•{Colors.RESET} 建议使用 {Colors.CYAN}--shelf-id{Colors.RESET} 指定货架，否则自动推断
""")


def print_list_alerts_help():
    """打印 list-alerts 命令的详细帮助"""
    print(f"""
{Colors.BOLD}{Colors.CYAN}══════════════════════════════════════════════════════════════════{Colors.RESET}
{Colors.BOLD}  list-alerts 命令 - 查询告警记录{Colors.RESET}
{Colors.BOLD}{Colors.CYAN}══════════════════════════════════════════════════════════════════{Colors.RESET}

{Colors.BOLD}功能说明:{Colors.RESET}
  查询历史告警记录，支持按日期、货架、类型、严重等级
  等多维度筛选，支持多种输出格式（表格、JSON、CSV）。

{Colors.BOLD}用法:{Colors.RESET}
  {Colors.GREEN}python main.py --cli list-alerts [选项]{Colors.RESET}

{Colors.BOLD}筛选选项:{Colors.RESET}
  {Colors.YELLOW}--date <YYYY-MM-DD>{Colors.RESET}        查询指定日期的告警
  {Colors.YELLOW}--start-date <YYYY-MM-DD>{Colors.RESET}  查询开始日期
  {Colors.YELLOW}--end-date <YYYY-MM-DD>{Colors.RESET}    查询结束日期
  {Colors.YELLOW}--shelf <SHELF_ID>{Colors.RESET}          按货架 ID 筛选
  {Colors.YELLOW}--type <TYPE>{Colors.RESET}               按告警类型筛选
  {Colors.YELLOW}--severity <LEVEL>{Colors.RESET}          按严重等级筛选
  {Colors.YELLOW}--limit <N>{Colors.RESET}                 返回记录数量（默认: 100）

{Colors.BOLD}输出格式:{Colors.RESET}
  {Colors.YELLOW}--format <FORMAT>{Colors.RESET}  输出格式: table（默认）/ json / csv

{Colors.BOLD}告警类型:{Colors.RESET}
  {Colors.CYAN}MISSING{Colors.RESET}     药品缺失（货架上应有但未检测到）
  {Colors.CYAN}EXTRA{Colors.RESET}       多余药品（检测到不应有的药品）
  {Colors.CYAN}MISPLACED{Colors.RESET}    位置错误（药品在错误的位置）

{Colors.BOLD}严重等级:{Colors.RESET}
  {Colors.RED}CRITICAL{Colors.RESET}  严重（影响用药安全）
  {Colors.YELLOW}WARNING{Colors.RESET}   警告（需要关注）
  {Colors.BLUE}INFO{Colors.RESET}       信息（一般提醒）

{Colors.BOLD}使用示例:{Colors.RESET}
  {Colors.DIM}# 列出所有告警（最近100条）{Colors.RESET}
  {Colors.GREEN}python main.py --cli list-alerts{Colors.RESET}

  {Colors.DIM}# 查询指定日期{Colors.RESET}
  {Colors.GREEN}python main.py --cli list-alerts --date 2026-04-08{Colors.RESET}

  {Colors.DIM}# 查询日期范围{Colors.RESET}
  {Colors.GREEN}python main.py --cli list-alerts --start-date 2026-04-01 --end-date 2026-04-08{Colors.RESET}

  {Colors.DIM}# 查询特定货架{Colors.RESET}
  {Colors.GREEN}python main.py --cli list-alerts --shelf A1{Colors.RESET}

  {Colors.DIM}# 查询缺失告警{Colors.RESET}
  {Colors.GREEN}python main.py --cli list-alerts --type MISSING{Colors.RESET}

  {Colors.DIM}# 查询严重告警{Colors.RESET}
  {Colors.GREEN}python main.py --cli list-alerts --severity CRITICAL{Colors.RESET}

  {Colors.DIM}# JSON 格式输出（便于程序处理）{Colors.RESET}
  {Colors.GREEN}python main.py --cli list-alerts --format json --limit 50{Colors.RESET}

  {Colors.DIM}# CSV 格式输出（便于导入 Excel）{Colors.RESET}
  {Colors.GREEN}python main.py --cli list-alerts --format csv > alerts.csv{Colors.RESET}

{Colors.BOLD}输出示例:{Colors.RESET}
  {Colors.DIM}# 表格格式（默认）{Colors.RESET}
  {Colors.GREEN}[list-alerts] 共 3 条告警记录:
  ----------------------------------------------------------------------------------------------------
  时间                   类型         严重性     药品             位置
  ----------------------------------------------------------------------------------------------------
  2026-04-08 10:30      MISSING     WARNING    布洛芬胶囊        (2, 3)
  2026-04-08 10:30      EXTRA       INFO       未知药品          (1, 2)
  2026-04-08 10:30      MISPLACED   WARNING    板蓝根颗粒        (3, 1){Colors.RESET}

  {Colors.DIM}# JSON 格式{Colors.RESET}
  {Colors.GREEN}[
    {{
      "id": "alert_001",
      "drug_id": "D002",
      "drug_name": "布洛芬胶囊",
      "alert_type": "MISSING",
      "severity": "WARNING",
      "timestamp": "2026-04-08T10:30:00",
      "expected_position": {{"row": 2, "col": 3}}
    }}
  ]{Colors.RESET}
""")


def print_stats_help():
    """打印 stats 命令的详细帮助"""
    print(f"""
{Colors.BOLD}{Colors.CYAN}══════════════════════════════════════════════════════════════════{Colors.RESET}
{Colors.BOLD}  stats 命令 - 获取告警统计{Colors.RESET}
{Colors.BOLD}{Colors.CYAN}══════════════════════════════════════════════════════════════════{Colors.RESET}

{Colors.BOLD}功能说明:{Colors.RESET}
  获取告警统计信息，包括总告警数、各类型数量、严重程度
  分布、每日趋势等，支持自定义日期范围。

{Colors.BOLD}用法:{Colors.RESET}
  {Colors.GREEN}python main.py --cli stats [选项]{Colors.RESET}

{Colors.BOLD}筛选选项:{Colors.RESET}
  {Colors.YELLOW}--start-date <YYYY-MM-DD>{Colors.RESET}  统计开始日期
  {Colors.YELLOW}--end-date <YYYY-MM-DD>{Colors.RESET}    统计结束日期
  {Colors.YELLOW}--days <N>{Colors.RESET}                 统计最近 N 天（默认: 7）

{Colors.BOLD}输出格式:{Colors.RESET}
  {Colors.YELLOW}--format <FORMAT>{Colors.RESET}  输出格式: table（默认）/ json

{Colors.BOLD}使用示例:{Colors.RESET}
  {Colors.DIM}# 最近7天统计（默认）{Colors.RESET}
  {Colors.GREEN}python main.py --cli stats{Colors.RESET}

  {Colors.DIM}# 最近30天统计{Colors.RESET}
  {Colors.GREEN}python main.py --cli stats --days 30{Colors.RESET}

  {Colors.DIM}# 指定日期范围{Colors.RESET}
  {Colors.GREEN}python main.py --cli stats --start-date 2026-04-01 --end-date 2026-04-08{Colors.RESET}

  {Colors.DIM}# JSON 格式输出{Colors.RESET}
  {Colors.GREEN}python main.py --cli stats --days 7 --format json{Colors.RESET}

{Colors.BOLD}输出示例:{Colors.RESET}
  {Colors.DIM}# 表格格式（默认）{Colors.RESET}
  {Colors.GREEN}[stats] 告警统计:
  --------------------------------------------------
    总告警数:     156
    - 缺失:       42
    - 多余:       38
    - 错位:       76
  --------------------------------------------------
    严重程度:
    - 严重 (CRITICAL):  23
    - 警告 (WARNING):   87
    - 信息 (INFO):      46
  --------------------------------------------------
    涉及药品数: 28
    涉及货架数: 5
  --------------------------------------------------
    每日趋势 (最近 7 天):
      2026-04-02: 总计=18, 缺失=5, 多余=4, 错位=9
      2026-04-03: 总计=25, 缺失=7, 多余=6, 错位=12
      ...
  {Colors.RESET}

  {Colors.DIM}# JSON 格式{Colors.RESET}
  {Colors.GREEN}{{
    "total_count": 156,
    "missing_count": 42,
    "extra_count": 38,
    "misplaced_count": 76,
    "critical_count": 23,
    "warning_count": 87,
    "info_count": 46,
    "unique_drugs": 28,
    "unique_shelves": 5,
    "daily_stats": [...]
  }}{Colors.RESET}
""")


def print_config_help():
    """打印 config 命令的详细帮助"""
    print(f"""
{Colors.BOLD}{Colors.CYAN}══════════════════════════════════════════════════════════════════{Colors.RESET}
{Colors.BOLD}  config 命令 - 管理系统配置{Colors.RESET}
{Colors.BOLD}{Colors.CYAN}══════════════════════════════════════════════════════════════════{Colors.RESET}

{Colors.BOLD}功能说明:{Colors.RESET}
  查看和修改系统配置，包括模型路径、检测阈值、通知设置等。
  配置保存在项目根目录的 {Colors.CYAN}config.yaml{Colors.RESET} 文件中。

{Colors.BOLD}用法:{Colors.RESET}
  {Colors.GREEN}python main.py --cli config --show{Colors.RESET}
  {Colors.GREEN}python main.py --cli config --list{Colors.RESET}
  {Colors.GREEN}python main.py --cli config --set <KEY> <VALUE>{Colors.RESET}

{Colors.BOLD}操作选项:{Colors.RESET}
  {Colors.YELLOW}--show{Colors.RESET}              显示当前配置
  {Colors.YELLOW}--list{Colors.RESET}              列出所有可配置项
  {Colors.YELLOW}--set <KEY> <VALUE>{Colors.RESET} 设置配置项

{Colors.BOLD}可配置项:{Colors.RESET}
  {Colors.CYAN}model_path{Colors.RESET}             YOLOv8 模型路径
  {Colors.CYAN}confidence_threshold{Colors.RESET}    检测置信度阈值 (0.0-1.0)
  {Colors.CYAN}position_tolerance{Colors.RESET}      位置容差 (0.0-1.0)
  {Colors.CYAN}alert_db_path{Colors.RESET}           告警数据库路径
  {Colors.CYAN}drug_data_dir{Colors.RESET}          药品数据目录
  {Colors.CYAN}shelf_layout_dir{Colors.RESET}        货架布局目录
  {Colors.CYAN}camera_interval{Colors.RESET}         摄像头检测间隔(秒)
  {Colors.CYAN}camera_id{Colors.RESET}               默认摄像头 ID
  {Colors.CYAN}log_level{Colors.RESET}               日志级别

{Colors.BOLD}使用示例:{Colors.RESET}
  {Colors.DIM}# 查看当前配置{Colors.RESET}
  {Colors.GREEN}python main.py --cli config --show{Colors.RESET}

  {Colors.DIM}# 列出所有可配置项{Colors.RESET}
  {Colors.GREEN}python main.py --cli config --list{Colors.RESET}

  {Colors.DIM}# 修改置信度阈值{Colors.RESET}
  {Colors.GREEN}python main.py --cli config --set confidence_threshold 0.3{Colors.RESET}

  {Colors.DIM}# 修改位置容差{Colors.RESET}
  {Colors.GREEN}python main.py --cli config --set position_tolerance 0.2{Colors.RESET}

  {Colors.DIM}# 修改模型路径{Colors.RESET}
  {Colors.GREEN}python main.py --cli config --set model_path yolov8s.pt{Colors.RESET}

  {Colors.DIM}# 修改日志级别{Colors.RESET}
  {Colors.GREEN}python main.py --cli config --set log_level DEBUG{Colors.RESET}

{Colors.BOLD}输出示例:{Colors.RESET}
  {Colors.Dim}# config --show{Colors.RESET}
  {Colors.GREEN}[config] 当前配置:
    model_path: yolov8n.pt
    confidence_threshold: 0.25
    position_tolerance: 0.1
    alert_db_path: data/alerts.db
    ...{Colors.RESET}

  {Colors.Dim}# config --list{Colors.RESET}
  {Colors.GREEN}[config] 可配置项:
    model_path          - YOLOv8 模型路径
    confidence_threshold - 检测置信度阈值 (0.0-1.0)
    position_tolerance  - 位置容差 (0.0-1.0)
    ...{Colors.RESET}

  {Colors.Dim}# config --set{Colors.RESET}
  {Colors.GREEN}[config] 已设置 confidence_threshold = 0.3{Colors.RESET}

{Colors.BOLD}配置说明:{Colors.RESET}
  {Colors.YELLOW}confidence_threshold{Colors.RESET}  推荐值: 0.15（高检出）~ 0.5（低误检）
  {Colors.YELLOW}position_tolerance{Colors.RESET}   推荐值: 0.1（严格）~ 0.3（宽松）
  {Colors.YELLOW}log_level{Colors.RESET}           可选: DEBUG / INFO / WARNING / ERROR
""")


def print_example_output(command: str) -> None:
    """打印命令的示例输出"""
    examples = {
        "scan": f"""
{Colors.BOLD}scan 命令示例输出:{Colors.RESET}

{Colors.DIM}# 单图检测 - 正常{Colors.RESET}
{Colors.GREEN}>>> python main.py --cli scan --image shelf_normal.jpg --shelf-id A1
[scan] 开始检测单张图片: shelf_normal.jpg
[scan] 检测完成，共 0 条告警{Colors.RESET}

{Colors.DIM}# 单图检测 - 发现异常{Colors.RESET}
{Colors.GREEN}>>> python main.py --cli scan --image shelf_abnormal.jpg --shelf-id A1
[scan] 开始检测单张图片: shelf_abnormal.jpg
[scan] 检测完成，共 3 条告警:
  - 缺失 (MISSING): 1
  - 多余 (EXTRA): 1
  - 错位 (MISPLACED): 1{Colors.RESET}

{Colors.DIM}# 批量检测{Colors.RESET}
{Colors.GREEN}>>> python main.py --cli scan --batch data/sample_images/ --shelf-id A1
[scan] 开始批量检测目录: data/sample_images/
[scan] 检测完成，共 5 条告警:
  - 缺失 (MISSING): 2
  - 多余 (EXTRA): 1
  - 错位 (MISPLACED): 2{Colors.RESET}
""",
        "list-alerts": f"""
{Colors.BOLD}list-alerts 命令示例输出:{Colors.RESET}

{Colors.Dim}# 表格格式{Colors.RESET}
{Colors.GREEN}>>> python main.py --cli list-alerts --shelf A1 --limit 5
[list-alerts] 共 5 条告警记录:
----------------------------------------------------------------------------------------------------
时间                   类型         严重性     药品             位置
----------------------------------------------------------------------------------------------------
2026-04-08 10:30      MISSING     WARNING    布洛芬胶囊        (2, 3)
2026-04-08 10:30      EXTRA       INFO       未知药品          (1, 2)
2026-04-08 10:30      MISPLACED   WARNING    板蓝根颗粒        (3, 1)
2026-04-08 09:15      MISSING     WARNING    阿莫西林胶囊      (0, 4)
2026-04-08 09:15      EXTRA       INFO       维生素C片         (1, 5){Colors.RESET}

{Colors.Dim}# JSON 格式{Colors.RESET}
{Colors.GREEN}>>> python main.py --cli list-alerts --format json --limit 2
[
  {{
    "id": "alert_001",
    "drug_id": "D002",
    "drug_name": "布洛芬胶囊",
    "alert_type": "MISSING",
    "severity": "WARNING",
    "timestamp": "2026-04-08T10:30:00",
    "description": "药品缺失：应在位置 (2,3)，但未检测到",
    "expected_position": {{"row": 2, "col": 3}},
    "shelf_id": "A1"
  }}
]{Colors.RESET}

{Colors.Dim}# CSV 格式{Colors.RESET}
{Colors.GREEN}>>> python main.py --cli list-alerts --format csv --limit 3
id,drug_id,drug_name,alert_type,severity,timestamp,description
alert_001,D002,布洛芬胶囊,MISSING,WARNING,2026-04-08T10:30:00,药品缺失
alert_002,D005,未知药品,EXTRA,INFO,2026-04-08T10:30:00,多余药品
alert_003,D008,板蓝根颗粒,MISPLACED,WARNING,2026-04-08T10:30:00,位置错误{Colors.RESET}
""",
        "stats": f"""
{Colors.BOLD}stats 命令示例输出:{Colors.RESET}

{Colors.GREEN}>>> python main.py --cli stats --days 7
[stats] 告警统计:
--------------------------------------------------
  总告警数:     156
  - 缺失:       42
  - 多余:       38
  - 错位:       76
--------------------------------------------------
  严重程度:
  - 严重 (CRITICAL):  23
  - 警告 (WARNING):   87
  - 信息 (INFO):      46
--------------------------------------------------
  涉及药品数: 28
  涉及货架数: 5
--------------------------------------------------
  每日趋势 (最近 7 天):
    2026-04-02: 总计=18, 缺失=5, 多余=4, 错位=9
    2026-04-03: 总计=25, 缺失=7, 多余=6, 错位=12
    2026-04-04: 总计=22, 缺失=6, 多余=5, 错位=11
    2026-04-05: 总计=31, 缺失=8, 多余=7, 错位=16
    2026-04-06: 总计=28, 缺失=7, 多余=6, 错位=15
    2026-04-07: 总计=19, 缺失=5, 多余=4, 错位=10
    2026-04-08: 总计=13, 缺失=4, 多余=6, 错位=3{Colors.RESET}
""",
        "config": f"""
{Colors.BOLD}config 命令示例输出:{Colors.RESET}

{Colors.Dim}# config --show{Colors.RESET}
{Colors.GREEN}>>> python main.py --cli config --show
[config] 当前配置:
  model_path: yolov8n.pt
  confidence_threshold: 0.25
  position_tolerance: 0.1
  alert_db_path: data/alerts.db
  drug_data_dir: data/drugs
  shelf_layout_dir: data/shelf_layouts
  camera_interval: 2.0
  camera_id: 0
  log_level: INFO{Colors.RESET}

{Colors.Dim}# config --list{Colors.RESET}
{Colors.GREEN}>>> python main.py --cli config --list
[config] 可配置项:
  model_path          - YOLOv8 模型路径
  confidence_threshold - 检测置信度阈值 (0.0-1.0)
  position_tolerance  - 位置容差 (0.0-1.0)
  alert_db_path       - 告警数据库路径
  drug_data_dir       - 药品数据目录
  shelf_layout_dir    - 货架布局目录
  camera_interval      - 摄像头检测间隔(秒)
  camera_id            - 默认摄像头 ID
  log_level            - 日志级别 (DEBUG/INFO/WARNING/ERROR){Colors.RESET}

{Colors.Dim}# config --set{Colors.RESET}
{Colors.GREEN}>>> python main.py --cli config --set confidence_threshold 0.3
[config] 已设置 confidence_threshold = 0.3{Colors.RESET}
""",
    }

    if command in examples:
        print(examples[command])
    else:
        print(f"{Colors.RED}未知的命令: {command}{Colors.RESET}")


def print_error_help(error_type: str) -> None:
    """打印错误信息和帮助"""
    error_messages = {
        "no_command": f"""
{Colors.RED}错误: 未指定命令{Colors.RESET}

请指定要执行的命令。输入以下命令之一:
  {Colors.GREEN}scan{Colors.RESET}         - 执行货架检测
  {Colors.GREEN}list-alerts{Colors.RESET}  - 查询告警记录
  {Colors.GREEN}stats{Colors.RESET}        - 获取统计信息
  {Colors.GREEN}config{Colors.RESET}       - 管理系统配置

查看帮助: {Colors.YELLOW}python main.py --cli --help{Colors.RESET}
""",
        "invalid_date": f"""
{Colors.RED}错误: 无效的日期格式{Colors.RESET}

日期格式应为: {Colors.YELLOW}YYYY-MM-DD{Colors.RESET}
例如: 2026-04-08

查看帮助: {Colors.YELLOW}python main.py --cli list-alerts --help{Colors.RESET}
""",
        "invalid_value": f"""
{Colors.RED}错误: 无效的参数值{Colors.RESET}

请检查参数值是否在有效范围内:
  - confidence_threshold: 0.0 ~ 1.0
  - position_tolerance: 0.0 ~ 1.0
  - camera_interval: > 0

查看帮助: {Colors.YELLOW}python main.py --cli config --help{Colors.RESET}
""",
        "unknown_command": f"""
{Colors.RED}错误: 未知命令{Colors.RESET}

可用命令:
  {Colors.GREEN}scan{Colors.RESET}         - 执行货架检测
  {Colors.GREEN}list-alerts{Colors.RESET}  - 查询告警记录
  {Colors.GREEN}stats{Colors.RESET}        - 获取统计信息
  {Colors.GREEN}config{Colors.RESET}       - 管理系统配置

查看帮助: {Colors.YELLOW}python main.py --cli --help{Colors.RESET}
""",
    }

    if error_type in error_messages:
        print(error_messages[error_type])
    else:
        print(f"{Colors.RED}未知错误类型: {error_type}{Colors.RESET}")


def format_table(headers: list, rows: list, col_widths: Optional[list] = None) -> str:
    """格式化表格输出

    Args:
        headers: 表头列表
        rows: 行数据列表
        col_widths: 列宽列表（可选）

    Returns:
        格式化的表格字符串
    """
    if not rows:
        return ""

    # 计算列宽
    if col_widths is None:
        col_widths = [max(len(str(row[i])) for row in [headers] + rows) for i in range(len(headers))]

    # 确保表头宽度足够
    col_widths = [max(col_widths[i], len(headers[i])) for i in range(len(headers))]

    # 分隔线
    separator = "+" + "+".join("-" * (w + 2) for w in col_widths) + "+"

    # 格式化行
    def format_row(row_data):
        cells = [str(row_data[i]).ljust(col_widths[i]) for i in range(len(row_data))]
        return "|" + "|".join(f" {c} " for c in cells) + "|"

    # 构建表格
    lines = [separator]
    lines.append(format_row(headers))
    lines.append(separator)
    for row in rows:
        lines.append(format_row(row))
    lines.append(separator)

    return "\n".join(lines)


# 向外暴露的函数
def get_help(command: Optional[str] = None) -> None:
    """获取帮助信息

    Args:
        command: 命令名称（scan/list-alerts/stats/config），为 None 时显示主帮助
    """
    if command is None:
        print_main_help()
    elif command == "scan":
        print_scan_help()
    elif command == "list-alerts":
        print_list_alerts_help()
    elif command == "stats":
        print_stats_help()
    elif command == "config":
        print_config_help()
    else:
        print_error_help("unknown_command")
