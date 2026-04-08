"""告警存储模块 - SQLite数据库存储"""
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from ..models import Alert, AlertType, AlertSeverity, Position


class AlertStore:
    """告警存储管理器

    使用SQLite数据库存储和查询告警记录
    """

    def __init__(self, db_path: str = "data/alerts.db"):
        """初始化告警存储

        Args:
            db_path: SQLite数据库文件路径
        """
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn: Optional[sqlite3.Connection] = None
        # 自动创建数据库表
        self.init_db()

    def _get_connection(self) -> sqlite3.Connection:
        """获取数据库连接（懒加载）"""
        if self._conn is None:
            self._conn = sqlite3.connect(str(self.db_path))
            self._conn.row_factory = sqlite3.Row
        return self._conn

    def close(self) -> None:
        """关闭数据库连接"""
        if self._conn:
            self._conn.close()
            self._conn = None

    def init_db(self) -> None:
        """创建数据库表"""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS alerts (
                id TEXT PRIMARY KEY,
                drug_id TEXT NOT NULL,
                drug_name TEXT NOT NULL,
                expected_shelf_id TEXT,
                expected_row INTEGER,
                expected_col INTEGER,
                actual_shelf_id TEXT,
                actual_row INTEGER,
                actual_col INTEGER,
                alert_type TEXT NOT NULL,
                severity TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                description TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_alerts_timestamp
            ON alerts(timestamp)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_alerts_shelf
            ON alerts(expected_shelf_id)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_alerts_drug_id
            ON alerts(drug_id)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_alerts_severity
            ON alerts(severity)
        """)

        conn.commit()

    def save_alert(self, alert: Alert) -> None:
        """插入告警记录

        Args:
            alert: Alert 实例
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        expected_shelf_id = None
        expected_row = None
        expected_col = None
        if alert.expected_position:
            expected_shelf_id = alert.expected_position.shelf_id
            expected_row = alert.expected_position.row
            expected_col = alert.expected_position.col

        actual_shelf_id = None
        actual_row = None
        actual_col = None
        if alert.actual_position:
            actual_shelf_id = alert.actual_position.shelf_id
            actual_row = alert.actual_position.row
            actual_col = alert.actual_position.col

        cursor.execute("""
            INSERT OR REPLACE INTO alerts (
                id, drug_id, drug_name,
                expected_shelf_id, expected_row, expected_col,
                actual_shelf_id, actual_row, actual_col,
                alert_type, severity, timestamp, description
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            alert.id,
            alert.drug_id,
            alert.drug_name,
            expected_shelf_id,
            expected_row,
            expected_col,
            actual_shelf_id,
            actual_row,
            actual_col,
            alert.alert_type.value,
            alert.severity.value,
            alert.timestamp.isoformat(),
            alert.description,
        ))

        conn.commit()

    def save_alerts(self, alerts: list[Alert]) -> None:
        """批量插入告警记录

        Args:
            alerts: Alert 列表
        """
        for alert in alerts:
            self.save_alert(alert)

    def _row_to_alert(self, row: sqlite3.Row) -> Alert:
        """将数据库行转换为 Alert 实例"""
        expected_position = None
        if row["expected_shelf_id"]:
            expected_position = Position(
                shelf_id=row["expected_shelf_id"],
                row=row["expected_row"] or 0,
                col=row["expected_col"] or 0,
            )

        actual_position = None
        if row["actual_shelf_id"]:
            actual_position = Position(
                shelf_id=row["actual_shelf_id"],
                row=row["actual_row"] or 0,
                col=row["actual_col"] or 0,
            )

        return Alert(
            id=row["id"],
            drug_id=row["drug_id"],
            drug_name=row["drug_name"],
            expected_position=expected_position,
            actual_position=actual_position,
            alert_type=AlertType(row["alert_type"]),
            severity=AlertSeverity(row["severity"]),
            timestamp=datetime.fromisoformat(row["timestamp"]),
            description=row["description"],
        )

    def get_alerts_by_date(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> list[Alert]:
        """按日期范围查询告警

        Args:
            start_date: 开始日期（包含），如果为None则查询所有更早的
            end_date: 结束日期（包含），如果为None则查询到当前时间

        Returns:
            Alert 列表
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        query = "SELECT * FROM alerts WHERE 1=1"
        params = []

        if start_date:
            query += " AND timestamp >= ?"
            params.append(start_date.isoformat())

        if end_date:
            query += " AND timestamp <= ?"
            params.append(end_date.isoformat())

        query += " ORDER BY timestamp DESC"

        cursor.execute(query, params)
        rows = cursor.fetchall()

        return [self._row_to_alert(row) for row in rows]

    def get_alerts_by_shelf(self, shelf_id: str) -> list[Alert]:
        """按货架ID查询告警

        Args:
            shelf_id: 货架ID

        Returns:
            Alert 列表
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT * FROM alerts
            WHERE expected_shelf_id = ?
            ORDER BY timestamp DESC
        """, (shelf_id,))

        rows = cursor.fetchall()
        return [self._row_to_alert(row) for row in rows]

    def get_alerts_by_drug(self, drug_id: str) -> list[Alert]:
        """按药品ID查询告警

        Args:
            drug_id: 药品ID

        Returns:
            Alert 列表
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT * FROM alerts
            WHERE drug_id = ?
            ORDER BY timestamp DESC
        """, (drug_id,))

        rows = cursor.fetchall()
        return [self._row_to_alert(row) for row in rows]

    def get_alerts_by_type(self, alert_type: AlertType) -> list[Alert]:
        """按告警类型查询告警

        Args:
            alert_type: 告警类型

        Returns:
            Alert 列表
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT * FROM alerts
            WHERE alert_type = ?
            ORDER BY timestamp DESC
        """, (alert_type.value,))

        rows = cursor.fetchall()
        return [self._row_to_alert(row) for row in rows]

    def get_alerts_by_severity(self, severity: AlertSeverity) -> list[Alert]:
        """按严重等级查询告警

        Args:
            severity: 告警严重等级

        Returns:
            Alert 列表
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT * FROM alerts
            WHERE severity = ?
            ORDER BY timestamp DESC
        """, (severity.value,))

        rows = cursor.fetchall()
        return [self._row_to_alert(row) for row in rows]

    def get_alert_stats(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> dict:
        """获取告警统计摘要

        Args:
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            统计信息字典
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        where_clause = "1=1"
        params = []

        if start_date:
            where_clause += " AND timestamp >= ?"
            params.append(start_date.isoformat())

        if end_date:
            where_clause += " AND timestamp <= ?"
            params.append(end_date.isoformat())

        cursor.execute(f"""
            SELECT
                COUNT(*) as total_count,
                SUM(CASE WHEN alert_type = 'MISSING' THEN 1 ELSE 0 END) as missing_count,
                SUM(CASE WHEN alert_type = 'EXTRA' THEN 1 ELSE 0 END) as extra_count,
                SUM(CASE WHEN alert_type = 'MISPLACED' THEN 1 ELSE 0 END) as misplaced_count,
                SUM(CASE WHEN severity = 'CRITICAL' THEN 1 ELSE 0 END) as critical_count,
                SUM(CASE WHEN severity = 'WARNING' THEN 1 ELSE 0 END) as warning_count,
                SUM(CASE WHEN severity = 'INFO' THEN 1 ELSE 0 END) as info_count,
                COUNT(DISTINCT drug_id) as unique_drugs,
                COUNT(DISTINCT expected_shelf_id) as unique_shelves
            FROM alerts
            WHERE {where_clause}
        """, params)

        row = cursor.fetchone()

        return {
            "total_count": row["total_count"] or 0,
            "missing_count": row["missing_count"] or 0,
            "extra_count": row["extra_count"] or 0,
            "misplaced_count": row["misplaced_count"] or 0,
            "critical_count": row["critical_count"] or 0,
            "warning_count": row["warning_count"] or 0,
            "info_count": row["info_count"] or 0,
            "unique_drugs": row["unique_drugs"] or 0,
            "unique_shelves": row["unique_shelves"] or 0,
        }

    def get_daily_stats(
        self,
        days: int = 7,
        end_date: Optional[datetime] = None,
    ) -> list[dict]:
        """获取每日告警统计

        Args:
            days: 统计天数
            end_date: 结束日期（默认为当前时间）

        Returns:
            每日统计列表
        """
        if end_date is None:
            end_date = datetime.now()

        start_date = end_date - timedelta(days=days)

        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                DATE(timestamp) as date,
                COUNT(*) as count,
                SUM(CASE WHEN alert_type = 'MISSING' THEN 1 ELSE 0 END) as missing,
                SUM(CASE WHEN alert_type = 'EXTRA' THEN 1 ELSE 0 END) as extra,
                SUM(CASE WHEN alert_type = 'MISPLACED' THEN 1 ELSE 0 END) as misplaced
            FROM alerts
            WHERE timestamp >= ? AND timestamp <= ?
            GROUP BY DATE(timestamp)
            ORDER BY date ASC
        """, (start_date.isoformat(), end_date.isoformat()))

        rows = cursor.fetchall()
        return [dict(row) for row in rows]

    def delete_alert(self, alert_id: str) -> bool:
        """删除指定告警

        Args:
            alert_id: 告警ID

        Returns:
            是否成功删除
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("DELETE FROM alerts WHERE id = ?", (alert_id,))
        deleted = cursor.rowcount > 0
        conn.commit()

        return deleted

    def clear_old_alerts(self, days: int = 30) -> int:
        """清除指定天数之前的告警

        Args:
            days: 保留天数

        Returns:
            删除的告警数量
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        cutoff_date = datetime.now() - timedelta(days=days)

        cursor.execute("""
            DELETE FROM alerts
            WHERE timestamp < ?
        """, (cutoff_date.isoformat(),))

        deleted = cursor.rowcount
        conn.commit()

        return deleted

    def get_all_alerts(self, limit: int = 100, offset: int = 0) -> list[Alert]:
        """获取所有告警（分页）

        Args:
            limit: 返回数量限制
            offset: 偏移量

        Returns:
            Alert 列表
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT * FROM alerts
            ORDER BY timestamp DESC
            LIMIT ? OFFSET ?
        """, (limit, offset))

        rows = cursor.fetchall()
        return [self._row_to_alert(row) for row in rows]

    def __enter__(self):
        """上下文管理器入口"""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器退出"""
        self.close()
