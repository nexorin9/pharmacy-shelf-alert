# 药房错位视觉预警系统

药房货架药品错位检测与预警系统。

## 项目简介

本系统读取药房货架照片或视频流，用 YOLOv8 目标检测识别药盒位置，与库存系统比对，标记摆放异常并生成告警。提供 CLI 批量查询和 Streamlit 可视化仪表盘。

**核心功能**：
- 摄像头实时采集或目录批量读取货架图片
- YOLOv8 目标检测识别药盒位置
- 自动比对预期货架布局，检测药品错位
- MISSING（缺失）、EXTRA（多余）、MISPLACED（错位）三种告警
- CLI 工具和 Web 可视化界面

## 功能特性

- **图像采集**：支持摄像头实时采集和目录批量读取
- **药品检测**：基于 YOLOv8 的药品检测与识别
- **货架比对**：检测结果与预期货架布局对比，生成告警
- **告警管理**：三种告警类型，支持 SQLite 持久化存储
- **CLI 工具**：`scan`、`list-alerts`、`stats`、`config` 等命令
- **Web 仪表盘**：Streamlit 可视化界面，实时监控货架状态
- **通知支持**：邮件通知、钉钉 Webhook 通知
- **数据导出**：支持 JSON、CSV、PDF 格式导出检测结果

## 技术栈

- Python 3.10+
- [YOLOv8](https://github.com/ultralytics/ultralytics) (Ultralytics)
- [OpenCV](https://opencv.org/) - 图像处理
- [Streamlit](https://streamlit.io/) - Web 界面
- [SQLAlchemy](https://www.sqlalchemy.org/) - SQLite 数据库
- [Pillow](https://pillow.readthedocs.io/) - 图像处理
- [PyYAML](https://pyyaml.org/) - 配置文件解析

## 系统架构

```
┌─────────────────────────────────────────────────────────────────┐
│                     Pharmacy-Shelf-Alert                        │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────────┐    │
│  │   CLI 模式   │    │   Web 模式   │    │   单次检测模式    │    │
│  │  scan       │    │  Streamlit  │    │  --detect       │    │
│  │  list-alerts│    │  Dashboard  │    │  --image        │    │
│  │  stats      │    │             │    │                 │    │
│  │  config     │    │             │    │                 │    │
│  └──────┬──────┘    └──────┬──────┘    └────────┬────────┘    │
│         │                  │                   │              │
│         └──────────────────┼───────────────────┘              │
│                            │                                  │
│                   ┌────────▼────────┐                         │
│                   │  DetectionPipeline │                       │
│                   │  检测流程整合      │                        │
│                   └────────┬────────┘                         │
│                            │                                  │
│    ┌───────────────────────┼───────────────────────┐          │
│    │                       │                       │          │
│    ▼                       ▼                       ▼          │
│ ┌──────────┐        ┌────────────┐        ┌─────────────┐      │
│ │  图像采集  │   ──▶ │  YOLOv8    │   ──▶ │  药品识别    │      │
│ │ Capture  │        │  Detector  │        │ Recognizer  │      │
│ └──────────┘        └────────────┘        └──────┬──────┘      │
│                                                 │             │
│                            ┌────────────────────┼────────┐    │
│                            ▼                    ▼        │    │
│                   ┌─────────────┐        ┌──────────┐    │    │
│                   │  货架比对    │   ──▶  │  告警存储  │    │    │
│                   │  Comparison │        │AlertStore│    │    │
│                   │  Engine     │        └──────────┘    │    │
│                   └─────────────┘                       │    │
│                                                         │    │
└─────────────────────────────────────────────────────────┘    │

数据层：
┌─────────────┐  ┌─────────────┐  ┌─────────────────┐
│  货架布局    │  │  药品目录    │  │   告警数据库     │
│ YAML 文件    │  │  JSON 文件   │  │   SQLite DB     │
└─────────────┘  └─────────────┘  └─────────────────┘
```

## 项目结构

```
pharmacy-shelf-alert/
├── app.py                      # Streamlit Web 应用入口
├── main.py                     # 统一入口脚本
├── requirements.txt            # Python 依赖
├── config.yaml.example         # 配置文件示例
├── .gitignore                  # Git 忽略配置
├── buymeacoffee.png            # 打赏图片
│
├── data/                       # 数据目录
│   ├── alerts.db               # 告警数据库（运行时生成）
│   ├── drugs/                  # 药品数据
│   │   ├── sample_drugs.json   # 示例药品数据
│   │   └── README.md           # 数据格式说明
│   ├── shelf_layouts/          # 货架布局配置
│   │   ├── shelf_A1.yaml       # 主货架（4行6列）
│   │   ├── shelf_A2.yaml       # 冷藏柜（3行4列）
│   │   └── shelf_B1.yaml       # 高价值药品柜（2行3列）
│   └── sample_images/          # 示例图片
│       ├── README.md           # 图片规范说明
│       └── *.jpg               # 示例货架照片
│
├── src/                        # 源代码
│   ├── models/                 # 数据模型
│   │   ├── drug.py             # 药品模型
│   │   ├── shelf.py            # 货架布局模型
│   │   ├── detection.py        # 检测结果模型
│   │   └── alert.py            # 告警模型
│   │
│   ├── detection/              # 检测模块
│   │   ├── capture.py          # 图像采集
│   │   ├── detector.py         # YOLOv8 检测器封装
│   │   ├── recognizer.py       # 药品ID识别
│   │   └── pipeline.py         # 检测流程整合
│   │
│   ├── comparison/             # 比对引擎
│   │   ├── engine.py           # 货架比对引擎
│   │   ├── alert_store.py       # 告警存储
│   │   └── notifier.py         # 通知模块
│   │
│   ├── cli/                    # CLI 命令
│   │   ├── main.py             # CLI 入口
│   │   └── config.py           # 配置管理
│   │
│   └── web/                    # Web 界面
│       └── pages/              # Streamlit 页面
│           ├── home.py         # 主页
│           ├── detection.py    # 实时检测页
│           ├── shelf_status.py # 货架状态页
│           ├── alert_history.py# 告警历史页
│           └── config.py       # 配置管理页
│
├── pages/                      # Streamlit 多页面支持
│   ├── home_page.py
│   ├── detection_page.py
│   ├── shelf_status_page.py
│   ├── alert_history_page.py
│   └── config_page.py
│
└── scripts/                    # 辅助脚本
    ├── init_project.py        # 项目初始化
    ├── train_model.py          # 模型训练
    └── annotate.py            # 数据标注
```

## 安装

### 环境要求

- Python 3.10+
- pip 包管理器

### 步骤

1. **克隆项目**
   ```bash
   cd pharmacy-shelf-alert
   ```

2. **创建虚拟环境（推荐）**
   ```bash
   python -m venv venv
   source venv/bin/activate  # Linux/Mac
   # 或
   .\venv\Scripts\activate   # Windows
   ```

3. **安装依赖**
   ```bash
   pip install -r requirements.txt
   ```

4. **下载 YOLOv8 模型（首次运行自动下载）**
   ```bash
   # 首次使用时会自动下载 yolov8n.pt 模型
   # 如需手动下载，放置到项目根目录
   ```

5. **初始化配置**
   ```bash
   cp config.yaml.example config.yaml
   # 编辑 config.yaml 设置合适的参数
   ```

6. **初始化数据库**
   ```bash
   python main.py --cli config --show
   # 数据库会在首次运行时自动创建
   ```

### Docker 部署（推荐）

使用 Docker 和 Docker Compose 可以快速部署本系统，支持数据持久化。

#### 环境要求

- [Docker](https://docs.docker.com/get-docker/) 20.10+
- [Docker Compose](https://docs.docker.com/compose/install/) 2.0+

#### 快速启动

1. **克隆项目**
   ```bash
   cd pharmacy-shelf-alert
   ```

2. **启动容器**
   ```bash
   # 仅 CPU 版本
   docker-compose up -d

   # 或带 GPU 支持（需要 NVIDIA Docker）
   docker-compose --profile gpu up -d
   ```

3. **访问 Web 界面**
   - 打开浏览器访问 http://localhost:8501
   - CPU 版本使用 8501 端口
   - GPU 版本使用 8502 端口

4. **停止服务**
   ```bash
   docker-compose down
   ```

#### 数据持久化

Docker Compose 会自动创建 `pharmacy-data` 卷，持久化存储：
- 告警数据库 `data/alerts.db`
- 货架布局配置 `data/shelf_layouts/`
- 药品数据 `data/drugs/`

如需备份数据，直接备份 `data/` 目录即可。

#### 自定义配置

1. 复制配置文件：
   ```bash
   cp config.yaml.example config.yaml
   ```

2. 编辑 `config.yaml` 后，在 `docker-compose.yml` 中已配置为只读挂载到容器内。

#### GPU 加速

如需使用 GPU 加速 YOLOv8 推理：

1. 确保已安装 [NVIDIA Docker](https://github.com/NVIDIA/nvidia-docker) 支持
2. 使用 `--profile gpu` 启动：
   ```bash
   docker-compose --profile gpu up -d
   ```
3. GPU 版本会自动使用 CUDA 加速

#### 构建自定义镜像

如需修改默认配置或添加额外依赖：

```bash
# 构建镜像
docker build -t pharmacy-shelf-alert:latest .

# 使用自定义镜像
docker-compose run --rm app python main.py --help
```

## 配置说明

配置文件 `config.yaml` 位于项目根目录，首次运行前需从 `config.yaml.example` 复制并修改。

### 完整配置项说明

```yaml
# ========== 模型配置 ==========
# YOLOv8 模型路径（支持绝对路径和相对路径）
# 默认使用 yolov8n.pt（nano 版本，轻量级）
# 可替换为 yolov8s.pt、yolov8m.pt 等更高精度模型
model_path: yolov8n.pt

# 检测置信度阈值 (0.0-1.0)
# 低于此值的检测结果将被过滤掉
# 推荐值：0.25（低误检）~ 0.5（高检出）
confidence_threshold: 0.25

# 货架位置容差 (0.0-1.0)
# 0 表示严格匹配，1 表示完全模糊匹配
# 用于处理药品摆放的微小偏差
# 推荐值：0.1 ~ 0.3
position_tolerance: 0.1

# ========== 数据路径配置 ==========
# 告警数据库路径（SQLite）
alert_db_path: data/alerts.db

# 药品数据目录（JSON 文件）
drug_data_dir: data/drugs

# 货架布局目录（YAML 文件）
shelf_layout_dir: data/shelf_layouts

# 示例图片目录
sample_images_dir: data/sample_images

# ========== 实时检测配置 ==========
# 摄像头检测间隔（秒）
# 实时模式下每隔指定秒数检测一次
camera_interval: 2.0

# 默认摄像头 ID
# 0 通常是默认 webcam
camera_id: 0

# 实时检测最大帧数（null 表示无限）
max_frames: null

# ========== 告警配置 ==========
# 告警严重等级阈值
# 可选值：INFO / WARNING / CRITICAL
# 只记录和通知此等级及以上的告警
alert_severity_threshold: INFO

# 是否启用通知
notification_enabled: false

# ========== 邮件通知配置 ==========
email_notification:
  enabled: false
  smtp_host: smtp.example.com      # SMTP 服务器地址
  smtp_port: 587                    # SMTP 端口（587 为 TLS）
  smtp_user: your_username         # 用户名
  smtp_password: your_password     # 密码
  from_addr: noreply@example.com   # 发件人地址
  to_addrs:                         # 收件人地址列表
    - admin@example.com

# ========== 钉钉通知配置 ==========
dingtalk_notification:
  enabled: false
  # 钉钉群机器人 Webhook 地址
  # 创建方式：钉钉群 → 智能群助手 → 添加机器人 → 选择"自定义"
  webhook_url: https://oapi.dingtalk.com/robot/send?access_token=YOUR_TOKEN

# ========== 日志配置 ==========
# 日志级别: DEBUG / INFO / WARNING / ERROR / CRITICAL
log_level: INFO

# 日志文件路径
log_file: logs/app.log
```

### 严重等级阈值说明

| 阈值 | MISSING | EXTRA | MISPLACED |
|------|---------|-------|-----------|
| INFO | ✓ | ✓ | ✓ |
| WARNING | ✓ | ✓ | ✗ |
| CRITICAL | ✓ | ✗ | ✗ |

## 使用

### 快速开始

```bash
# 1. 查看帮助
python main.py --help

# 2. 使用示例图片测试检测功能
python main.py --detect --image data/sample_images/shelf_A1_normal_20260408_100000.jpg --shelf-id A1

# 3. 启动 Web 界面
python main.py --web
# 访问 http://localhost:8501
```

### CLI 模式

CLI 模式提供完整的命令行工具，支持批量操作。

#### 查看帮助

```bash
# 主帮助
python main.py --cli --help

# 各命令详细帮助
python main.py --cli scan --help
python main.py --cli list-alerts --help
python main.py --cli stats --help
python main.py --cli config --help
```

#### scan 命令 - 执行货架检测

```bash
# 单图检测
python main.py --cli scan --image path/to/image.jpg --shelf-id A1

# 批量检测整个目录
python main.py --cli scan --batch path/to/images/

# 实时摄像头检测
python main.py --cli scan --camera --interval 3

# 高灵敏度检测
python main.py --cli scan --image photo.jpg --confidence 0.15 --shelf-id A1

# 不保存告警到数据库（仅查看检测结果）
python main.py --cli scan --image photo.jpg --no-save
```

**scan 命令输出示例：**
```
[scan] 开始检测单张图片: shelf_A1_normal.jpg
[scan] 检测完成，共 0 条告警

# 发现异常时
[scan] 检测完成，共 3 条告警:
  - 缺失 (MISSING): 1
  - 多余 (EXTRA): 1
  - 错位 (MISPLACED): 1
```

#### list-alerts 命令 - 查询告警记录

```bash
# 列出所有告警（最近100条）
python main.py --cli list-alerts

# 查询指定日期
python main.py --cli list-alerts --date 2026-04-08

# 查询日期范围
python main.py --cli list-alerts --start-date 2026-04-01 --end-date 2026-04-08

# 查询特定货架
python main.py --cli list-alerts --shelf A1

# 查询缺失告警
python main.py --cli list-alerts --type MISSING

# 查询严重告警
python main.py --cli list-alerts --severity CRITICAL

# JSON 格式输出
python main.py --cli list-alerts --format json --limit 50

# CSV 格式输出
python main.py --cli list-alerts --format csv > alerts.csv
```

**list-alerts 命令输出示例：**
```
[list-alerts] 共 3 条告警记录:
----------------------------------------------------------------------------------------------------
时间                   类型         严重性     药品             位置
----------------------------------------------------------------------------------------------------
2026-04-08 10:30      MISSING     WARNING    布洛芬胶囊        (2, 3)
2026-04-08 10:30      EXTRA       INFO       未知药品          (1, 2)
2026-04-08 10:30      MISPLACED   WARNING    板蓝根颗粒        (3, 1)
```

#### stats 命令 - 获取告警统计

```bash
# 最近7天统计（默认）
python main.py --cli stats

# 最近30天统计
python main.py --cli stats --days 30

# 指定日期范围
python main.py --cli stats --start-date 2026-04-01 --end-date 2026-04-08

# JSON 格式输出
python main.py --cli stats --days 7 --format json
```

**stats 命令输出示例：**
```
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
    ...
```

#### config 命令 - 管理系统配置

```bash
# 显示当前配置
python main.py --cli config --show

# 列出所有可配置项
python main.py --cli config --list

# 修改置信度阈值
python main.py --cli config --set confidence_threshold 0.3

# 修改位置容差
python main.py --cli config --set position_tolerance 0.2

# 修改模型路径
python main.py --cli config --set model_path yolov8s.pt
```

**config 命令输出示例：**
```
[config] 当前配置:
  model_path: yolov8n.pt
  confidence_threshold: 0.25
  position_tolerance: 0.1
  alert_db_path: data/alerts.db
  drug_data_dir: data/drugs
  shelf_layout_dir: data/shelf_layouts
  camera_interval: 2.0
  camera_id: 0
  log_level: INFO
```

### Web 模式

启动 Streamlit Web 可视化界面：

```bash
python main.py --web
```

访问 `http://localhost:8501` 即可使用。

**Web 页面说明**：

| 页面 | 说明 |
|------|------|
| 首页 | 系统概览、关键指标、货架状态摘要、最近告警 |
| 实时检测 | 上传图片或连接摄像头进行检测，结果可视化 |
| 货架状态 | 各货架健康度评分，网格可视化 |
| 告警历史 | 告警记录查询、筛选、导出 |
| 配置管理 | 系统参数配置、货架布局管理、药品目录管理 |

### 使用示例

#### 示例1：检测单张图片

```bash
python main.py --detect --image data/sample_images/shelf_A1_normal_20260408_100000.jpg --shelf-id A1
```

输出示例：
```
[检测] 图片路径: data/sample_images/shelf_A1_normal_20260408_100000.jpg
[检测] 货架ID: A1
[检测] 置信度阈值: 0.25

[结果] 未检测到告警，货架状态正常 ✅
```

#### 示例2：批量检测并生成报告

```bash
# 批量检测
python main.py --cli scan --batch data/sample_images/ --shelf-id A1

# 查看告警统计
python main.py --cli stats --days 30 --format json
```

#### 示例3：Web 界面实时监控

```bash
# 启动 Web 服务
python main.py --web

# 在浏览器中：
# 1. 选择"实时检测"页面
# 2. 上传货架照片或连接摄像头
# 3. 查看检测结果和告警
```

## 药品数据格式

示例药品数据 `data/drugs/sample_drugs.json`：

```json
[
  {
    "id": "D001",
    "name": "阿莫西林胶囊",
    "spec": "0.25g*24粒",
    "barcode": "6901234567890",
    "expected_shelf": "A1",
    "expected_row": 0,
    "expected_col": 0
  }
]
```

**字段说明**：

| 字段 | 说明 |
|------|------|
| id | 药品唯一标识 |
| name | 药品名称 |
| spec | 规格 |
| barcode | 条码（用于识别） |
| expected_shelf | 预期货架 ID |
| expected_row | 预期行号（从0开始） |
| expected_col | 预期列号（从0开始） |

## 货架布局格式

示例货架布局 `data/shelf_layouts/shelf_A1.yaml`：

```yaml
id: A1
name: 主货架
rows: 4
cols: 6
cell_size:
  width: 100
  height: 80
positions:
  - drug_id: D001
    row: 0
    col: 0
  - drug_id: D002
    row: 0
    col: 1
  # ...
```

**字段说明**：

| 字段 | 说明 |
|------|------|
| id | 货架唯一标识 |
| name | 货架名称 |
| rows | 行数 |
| cols | 列数 |
| cell_size | 每个格子尺寸（像素） |
| positions | 药品位置映射列表 |

## 告警类型说明

| 类型 | 说明 | 严重等级 | 触发条件 |
|------|------|---------|----------|
| MISSING | 药品缺失 | WARNING | 货架上应有药品但未检测到 |
| EXTRA | 多余药品 | INFO | 货架上检测到不应有的药品 |
| MISPLACED | 位置错误 | WARNING | 药品在错误的位置 |

## 常见问题

### Q: 启动报错 "ModuleNotFoundError"
确保已安装所有依赖：
```bash
pip install -r requirements.txt
```

### Q: 检测结果不准确
- 调整 `confidence_threshold` 降低阈值提高检出率
- 调整 `position_tolerance` 增加位置容差
- 确保货架布局配置正确

### Q: 摄像头无法连接
- 检查摄像头 ID 是否正确（默认 0）
- 尝试指定其他摄像头 ID：`--camera-id 1`

### Q: 告警未正常保存
- 检查 `data/alerts.db` 是否有写入权限
- 检查 `alert_db_path` 配置是否正确

## 技术支持

- **问题反馈**：提交 GitHub Issue
- **功能建议**：提交 GitHub Issue 或 Pull Request
- **文档改进**：欢迎提交文档补丁

## 许可证

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
