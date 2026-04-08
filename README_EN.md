# Pharmacy Shelf Misplacement Visual Alert System

A drug shelf misalignment detection and alert system for pharmacies.

## Project Overview

This system reads pharmacy shelf photos or video streams, uses YOLOv8 object detection to identify drug box positions, compares them with the inventory system, marks placement anomalies, and generates alerts. It provides a CLI for batch queries and a Streamlit visualization dashboard.

**Core Features**:
- Real-time camera capture or batch reading of shelf images from directory
- YOLOv8 object detection for drug box position identification
- Automatic comparison with expected shelf layout to detect drug misplacements
- Three alert types: MISSING, EXTRA, MISPLACED
- CLI tools and Web visualization interface

## Features

- **Image Capture**: Supports real-time camera capture and batch reading from directory
- **Drug Detection**: YOLOv8-based drug detection and recognition
- **Shelf Comparison**: Compares detection results with expected shelf layout to generate alerts
- **Alert Management**: Three alert types with SQLite persistent storage
- **CLI Tools**: Commands including `scan`, `list-alerts`, `stats`, `config`
- **Web Dashboard**: Streamlit visualization interface for real-time shelf monitoring
- **Notification Support**: Email notifications, DingTalk Webhook notifications
- **Data Export**: Supports exporting detection results in JSON, CSV, PDF formats

## Tech Stack

- Python 3.10+
- [YOLOv8](https://github.com/ultralytics/ultralytics) (Ultralytics)
- [OpenCV](https://opencv.org/) - Image processing
- [Streamlit](https://streamlit.io/) - Web interface
- [SQLAlchemy](https://www.sqlalchemy.org/) - SQLite database
- [Pillow](https://pillow.readthedocs.io/) - Image processing
- [PyYAML](https://pyyaml.org/) - Configuration file parsing

## System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     Pharmacy-Shelf-Alert                        │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────────┐    │
│  │   CLI Mode  │    │   Web Mode  │    │  Single Detection│    │
│  │  scan       │    │  Streamlit  │    │  --detect       │    │
│  │  list-alerts│    │  Dashboard  │    │  --image        │    │
│  │  stats      │    │             │    │                 │    │
│  │  config     │    │             │    │                 │    │
│  └──────┬──────┘    └──────┬──────┘    └────────┬────────┘    │
│         │                  │                   │              │
│         └──────────────────┼───────────────────┘              │
│                            │                                  │
│                   ┌────────▼────────┐                         │
│                   │ DetectionPipeline │                        │
│                   └────────┬────────┘                         │
│                            │                                  │
│    ┌───────────────────────┼───────────────────────┐          │
│    │                       │                       │          │
│    ▼                       ▼                       ▼          │
│ ┌──────────┐        ┌────────────┐        ┌─────────────┐      │
│ │  Capture │   ──▶  │  YOLOv8    │   ──▶  │ Recognizer  │      │
│ └──────────┘        └────────────┘        └──────┬──────┘      │
│                                                 │             │
│                            ┌────────────────────┼────────┐    │
│                            ▼                    ▼        │    │
│                   ┌─────────────┐        ┌──────────┐    │    │
│                   │ Comparison  │   ──▶  │AlertStore│    │    │
│                   │  Engine     │        └──────────┘    │    │
│                   └─────────────┘                       │    │
│                                                         │    │
└─────────────────────────────────────────────────────────┘    │

Data Layer:
┌─────────────┐  ┌─────────────┐  ┌─────────────────┐
│  Shelf      │  │   Drug      │  │   Alert DB      │
│  Layouts    │  │  Catalog    │  │   SQLite DB     │
│ YAML files  │  │ JSON files  │  └─────────────────┘
└─────────────┘  └─────────────┘
```

## Project Structure

```
pharmacy-shelf-alert/
├── app.py                      # Streamlit Web app entry point
├── main.py                     # Unified entry script
├── requirements.txt            # Python dependencies
├── config.yaml.example         # Configuration file example
├── .gitignore                  # Git ignore configuration
├── buymeacoffee.png            # Donation image
│
├── data/                       # Data directory
│   ├── alerts.db               # Alert database (generated at runtime)
│   ├── drugs/                  # Drug data
│   │   ├── sample_drugs.json   # Sample drug data
│   │   └── README.md           # Data format description
│   ├── shelf_layouts/          # Shelf layout configuration
│   │   ├── shelf_A1.yaml       # Main shelf (4 rows x 6 cols)
│   │   ├── shelf_A2.yaml       # Refrigerator (3 rows x 4 cols)
│   │   └── shelf_B1.yaml       # High-value cabinet (2 rows x 3 cols)
│   └── sample_images/          # Sample images
│       ├── README.md           # Image specification
│       └── *.jpg               # Sample shelf photos
│
├── src/                        # Source code
│   ├── models/                 # Data models
│   │   ├── drug.py             # Drug model
│   │   ├── shelf.py            # Shelf layout model
│   │   ├── detection.py        # Detection result model
│   │   └── alert.py            # Alert model
│   │
│   ├── detection/              # Detection module
│   │   ├── capture.py          # Image capture
│   │   ├── detector.py         # YOLOv8 detector wrapper
│   │   ├── recognizer.py       # Drug ID recognition
│   │   └── pipeline.py         # Detection pipeline integration
│   │
│   ├── comparison/             # Comparison engine
│   │   ├── engine.py           # Shelf comparison engine
│   │   ├── alert_store.py      # Alert storage
│   │   └── notifier.py         # Notification module
│   │
│   ├── cli/                    # CLI commands
│   │   ├── main.py             # CLI entry
│   │   └── config.py           # Configuration management
│   │
│   └── web/                    # Web interface
│       └── pages/              # Streamlit pages
│           ├── home.py         # Home page
│           ├── detection.py    # Real-time detection page
│           ├── shelf_status.py # Shelf status page
│           ├── alert_history.py# Alert history page
│           └── config.py       # Configuration page
│
├── pages/                      # Streamlit multi-page support
│   ├── home_page.py
│   ├── detection_page.py
│   ├── shelf_status_page.py
│   ├── alert_history_page.py
│   └── config_page.py
│
└── scripts/                    # Helper scripts
    ├── init_project.py        # Project initialization
    ├── train_model.py          # Model training
    └── annotate.py            # Data annotation
```

## Installation

### Requirements

- Python 3.10+
- pip package manager

### Steps

1. **Clone the project**
   ```bash
   cd pharmacy-shelf-alert
   ```

2. **Create virtual environment (recommended)**
   ```bash
   python -m venv venv
   source venv/bin/activate  # Linux/Mac
   # or
   .\venv\Scripts\activate   # Windows
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Download YOLOv8 model (auto-downloaded on first run)**
   ```bash
   # The yolov8n.pt model is auto-downloaded on first use
   # To manually download, place it in the project root
   ```

5. **Initialize configuration**
   ```bash
   cp config.yaml.example config.yaml
   # Edit config.yaml to set appropriate parameters
   ```

6. **Initialize database**
   ```bash
   python main.py --cli config --show
   # Database is auto-created on first run
   ```

### Docker Deployment (Recommended)

Docker and Docker Compose enable quick deployment with data persistence.

#### Requirements

- [Docker](https://docs.docker.com/get-docker/) 20.10+
- [Docker Compose](https://docs.docker.com/compose/install/) 2.0+

#### Quick Start

1. **Clone the project**
   ```bash
   cd pharmacy-shelf-alert
   ```

2. **Start containers**
   ```bash
   # CPU only version
   docker-compose up -d

   # Or with GPU support (requires NVIDIA Docker)
   docker-compose --profile gpu up -d
   ```

3. **Access Web interface**
   - Open browser to http://localhost:8501
   - CPU version uses port 8501
   - GPU version uses port 8502

4. **Stop services**
   ```bash
   docker-compose down
   ```

#### Data Persistence

Docker Compose auto-creates `pharmacy-data` volume for persistent storage of:
- Alert database `data/alerts.db`
- Shelf layout configuration `data/shelf_layouts/`
- Drug data `data/drugs/`

To backup data, simply backup the `data/` directory.

#### Custom Configuration

1. Copy configuration file:
   ```bash
   cp config.yaml.example config.yaml
   ```

2. After editing `config.yaml`, it is mounted as read-only inside the container via `docker-compose.yml`.

#### GPU Acceleration

To use GPU acceleration for YOLOv8 inference:

1. Ensure [NVIDIA Docker](https://github.com/NVIDIA/nvidia-docker) support is installed
2. Start with `--profile gpu`:
   ```bash
   docker-compose --profile gpu up -d
   ```
3. GPU version auto-uses CUDA acceleration

#### Building Custom Image

To modify default configuration or add extra dependencies:

```bash
# Build image
docker build -t pharmacy-shelf-alert:latest .

# Use custom image
docker-compose run --rm app python main.py --help
```

## Configuration

The configuration file `config.yaml` is located in the project root. Copy from `config.yaml.example` and modify before first run.

### Complete Configuration Reference

```yaml
# ========== Model Configuration ==========
# YOLOv8 model path (supports absolute and relative paths)
# Default uses yolov8n.pt (nano version, lightweight)
# Can be replaced with yolov8s.pt, yolov8m.pt for higher accuracy
model_path: yolov8n.pt

# Detection confidence threshold (0.0-1.0)
# Detection results below this value will be filtered out
# Recommended: 0.25 (low false positives) ~ 0.5 (high detection rate)
confidence_threshold: 0.25

# Shelf position tolerance (0.0-1.0)
# 0 means strict match, 1 means complete fuzzy match
# Used to handle minor deviations in drug placement
# Recommended: 0.1 ~ 0.3
position_tolerance: 0.1

# ========== Data Path Configuration ==========
# Alert database path (SQLite)
alert_db_path: data/alerts.db

# Drug data directory (JSON files)
drug_data_dir: data/drugs

# Shelf layout directory (YAML files)
shelf_layout_dir: data/shelf_layouts

# Sample images directory
sample_images_dir: data/sample_images

# ========== Real-time Detection Configuration ==========
# Camera detection interval (seconds)
# In real-time mode, detect once every specified seconds
camera_interval: 2.0

# Default camera ID
# 0 is usually the default webcam
camera_id: 0

# Max frames for real-time detection (null means unlimited)
max_frames: null

# ========== Alert Configuration ==========
# Alert severity threshold
# Options: INFO / WARNING / CRITICAL
# Only record and notify alerts at or above this level
alert_severity_threshold: INFO

# Enable notifications
notification_enabled: false

# ========== Email Notification Configuration ==========
email_notification:
  enabled: false
  smtp_host: smtp.example.com      # SMTP server address
  smtp_port: 587                    # SMTP port (587 for TLS)
  smtp_user: your_username         # Username
  smtp_password: your_password     # Password
  from_addr: noreply@example.com   # Sender address
  to_addrs:                         # Recipient address list
    - admin@example.com

# ========== DingTalk Notification Configuration ==========
dingtalk_notification:
  enabled: false
  # DingTalk group robot Webhook URL
  # How to create: DingTalk group → Smart Group Assistant → Add Bot → Choose "Custom"
  webhook_url: https://oapi.dingtalk.com/robot/send?access_token=YOUR_TOKEN

# ========== Logging Configuration ==========
# Log level: DEBUG / INFO / WARNING / ERROR / CRITICAL
log_level: INFO

# Log file path
log_file: logs/app.log
```

### Severity Threshold Description

| Threshold | MISSING | EXTRA | MISPLACED |
|-----------|---------|-------|-----------|
| INFO | ✓ | ✓ | ✓ |
| WARNING | ✓ | ✓ | ✗ |
| CRITICAL | ✓ | ✗ | ✗ |

## Usage

### Quick Start

```bash
# 1. View help
python main.py --help

# 2. Test detection with sample image
python main.py --detect --image data/sample_images/shelf_A1_normal_20260408_100000.jpg --shelf-id A1

# 3. Start Web interface
python main.py --web
# Access http://localhost:8501
```

### CLI Mode

CLI mode provides complete command-line tools supporting batch operations.

#### View Help

```bash
# Main help
python main.py --cli --help

# Detailed help for each command
python main.py --cli scan --help
python main.py --cli list-alerts --help
python main.py --cli stats --help
python main.py --cli config --help
```

#### scan Command - Execute Shelf Detection

```bash
# Single image detection
python main.py --cli scan --image path/to/image.jpg --shelf-id A1

# Batch detect entire directory
python main.py --cli scan --batch path/to/images/

# Real-time camera detection
python main.py --cli scan --camera --interval 3

# High sensitivity detection
python main.py --cli scan --image photo.jpg --confidence 0.15 --shelf-id A1

# Don't save alerts to database (view detection results only)
python main.py --cli scan --image photo.jpg --no-save
```

**scan command output example:**
```
[scan] Starting detection on single image: shelf_A1_normal.jpg
[scan] Detection complete, 0 alerts found

# When anomalies are found
[scan] Detection complete, 3 alerts found:
  - Missing (MISSING): 1
  - Extra (EXTRA): 1
  - Misplaced (MISPLACED): 1
```

#### list-alerts Command - Query Alert Records

```bash
# List all alerts (most recent 100)
python main.py --cli list-alerts

# Query by specific date
python main.py --cli list-alerts --date 2026-04-08

# Query date range
python main.py --cli list-alerts --start-date 2026-04-01 --end-date 2026-04-08

# Query specific shelf
python main.py --cli list-alerts --shelf A1

# Query missing alerts
python main.py --cli list-alerts --type MISSING

# Query critical alerts
python main.py --cli list-alerts --severity CRITICAL

# JSON format output
python main.py --cli list-alerts --format json --limit 50

# CSV format output
python main.py --cli list-alerts --format csv > alerts.csv
```

**list-alerts command output example:**
```
[list-alerts] 3 alert records found:
----------------------------------------------------------------------------------------------------
Time                   Type         Severity    Drug              Position
----------------------------------------------------------------------------------------------------
2026-04-08 10:30      MISSING     WARNING    Ibuprofen Capsules   (2, 3)
2026-04-08 10:30      EXTRA       INFO       Unknown Drug         (1, 2)
2026-04-08 10:30      MISPLACED   WARNING    Banlangen Granules   (3, 1)
```

#### stats Command - Get Alert Statistics

```bash
# Last 7 days statistics (default)
python main.py --cli stats

# Last 30 days statistics
python main.py --cli stats --days 30

# Specify date range
python main.py --cli stats --start-date 2026-04-01 --end-date 2026-04-08

# JSON format output
python main.py --cli stats --days 7 --format json
```

**stats command output example:**
```
[stats] Alert Statistics:
--------------------------------------------------
  Total Alerts:     156
  - Missing:        42
  - Extra:          38
  - Misplaced:      76
--------------------------------------------------
  Severity:
  - Critical:  23
  - Warning:    87
  - Info:       46
--------------------------------------------------
  Drugs Involved: 28
  Shelves Involved: 5
--------------------------------------------------
  Daily Trend (Last 7 Days):
    2026-04-02: Total=18, Missing=5, Extra=4, Misplaced=9
    2026-04-03: Total=25, Missing=7, Extra=6, Misplaced=12
    ...
```

#### config Command - Manage System Configuration

```bash
# Show current configuration
python main.py --cli config --show

# List all configurable items
python main.py --cli config --list

# Modify confidence threshold
python main.py --cli config --set confidence_threshold 0.3

# Modify position tolerance
python main.py --cli config --set position_tolerance 0.2

# Modify model path
python main.py --cli config --set model_path yolov8s.pt
```

**config command output example:**
```
[config] Current Configuration:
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

### Web Mode

Start Streamlit Web visualization interface:

```bash
python main.py --web
```

Access `http://localhost:8501` to use it.

**Web Page Description**:

| Page | Description |
|------|-------------|
| Home | System overview, key metrics, shelf status summary, recent alerts |
| Real-time Detection | Upload images or connect camera for detection, visualize results |
| Shelf Status | Health scores for each shelf, grid visualization |
| Alert History | Alert record query, filtering, export |
| Configuration | System parameter configuration, shelf layout management, drug catalog management |

### Usage Examples

#### Example 1: Detect Single Image

```bash
python main.py --detect --image data/sample_images/shelf_A1_normal_20260408_100000.jpg --shelf-id A1
```

Output:
```
[Detection] Image path: data/sample_images/shelf_A1_normal_20260408_100000.jpg
[Detection] Shelf ID: A1
[Detection] Confidence threshold: 0.25

[Result] No alerts detected, shelf status normal ✅
```

#### Example 2: Batch Detection and Report Generation

```bash
# Batch detection
python main.py --cli scan --batch data/sample_images/ --shelf-id A1

# View alert statistics
python main.py --cli stats --days 30 --format json
```

#### Example 3: Web Interface Real-time Monitoring

```bash
# Start Web service
python main.py --web

# In browser:
# 1. Select "Real-time Detection" page
# 2. Upload shelf photo or connect camera
# 3. View detection results and alerts
```

## Drug Data Format

Sample drug data `data/drugs/sample_drugs.json`:

```json
[
  {
    "id": "D001",
    "name": "Amoxicillin Capsules",
    "spec": "0.25g*24 capsules",
    "barcode": "6901234567890",
    "expected_shelf": "A1",
    "expected_row": 0,
    "expected_col": 0
  }
]
```

**Field Description**:

| Field | Description |
|-------|-------------|
| id | Drug unique identifier |
| name | Drug name |
| spec | Specification |
| barcode | Barcode (used for recognition) |
| expected_shelf | Expected shelf ID |
| expected_row | Expected row number (0-indexed) |
| expected_col | Expected column number (0-indexed) |

## Shelf Layout Format

Sample shelf layout `data/shelf_layouts/shelf_A1.yaml`:

```yaml
id: A1
name: Main Shelf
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

**Field Description**:

| Field | Description |
|-------|-------------|
| id | Shelf unique identifier |
| name | Shelf name |
| rows | Number of rows |
| cols | Number of columns |
| cell_size | Cell size in pixels |
| positions | Drug position mapping list |

## Alert Type Description

| Type | Description | Severity | Trigger Condition |
|------|-------------|---------|-------------------|
| MISSING | Drug missing | WARNING | Drug should be on shelf but not detected |
| EXTRA | Extra drug | INFO | Drug detected that should not be there |
| MISPLACED | Wrong position | WARNING | Drug is in the wrong position |

## FAQ

### Q: Error "ModuleNotFoundError" on startup
Ensure all dependencies are installed:
```bash
pip install -r requirements.txt
```

### Q: Detection results are inaccurate
- Adjust `confidence_threshold` to lower value to improve detection rate
- Adjust `position_tolerance` to increase position tolerance
- Ensure shelf layout configuration is correct

### Q: Camera cannot connect
- Check if camera ID is correct (default is 0)
- Try specifying a different camera ID: `--camera-id 1`

### Q: Alerts not saved properly
- Check if `data/alerts.db` has write permissions
- Check if `alert_db_path` configuration is correct

## Technical Support

- **Bug Reports**: Submit GitHub Issue
- **Feature Suggestions**: Submit GitHub Issue or Pull Request
- **Documentation**: Patches welcome

## License

MIT License
