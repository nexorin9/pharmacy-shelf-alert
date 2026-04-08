"""告警通知模块 - 支持邮件/钉钉webhook通知"""
import json
import smtplib
import time
from abc import ABC, abstractmethod
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import List, Optional
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

from ..models.alert import Alert, AlertSeverity


class Notifier(ABC):
    """通知器基类"""

    def __init__(self, min_severity: AlertSeverity = AlertSeverity.WARNING):
        """初始化通知器

        Args:
            min_severity: 最小告警等级阈值，低于此等级的告警将被过滤（默认 WARNING）
        """
        self.min_severity = min_severity
        self._last_send_time: Optional[float] = None
        self._min_interval: float = 60.0  # 默认最小通知间隔（秒）

    def _should_notify(self, alerts: List[Alert]) -> bool:
        """判断是否应该发送通知

        Args:
            alerts: 告警列表

        Returns:
            是否应该发送通知
        """
        # 过滤出符合等级要求的告警
        filtered = self._filter_by_severity(alerts)
        if not filtered:
            return False

        # 检查通知频率控制
        if self._min_interval > 0 and self._last_send_time is not None:
            elapsed = time.time() - self._last_send_time
            if elapsed < self._min_interval:
                return False

        return True

    def _filter_by_severity(self, alerts: List[Alert]) -> List[Alert]:
        """根据告警等级过滤

        Args:
            alerts: 告警列表

        Returns:
            过滤后的告警列表
        """
        severity_order = {
            AlertSeverity.INFO: 0,
            AlertSeverity.WARNING: 1,
            AlertSeverity.CRITICAL: 2,
        }
        min_level = severity_order.get(self.min_severity, 0)

        return [
            alert for alert in alerts
            if severity_order.get(alert.severity, 0) >= min_level
        ]

    def _update_last_send_time(self) -> None:
        """更新最后发送时间"""
        self._last_send_time = time.time()

    def set_min_interval(self, interval: float) -> None:
        """设置最小通知间隔（秒）

        Args:
            interval: 最小间隔（秒），设为0则关闭频率控制
        """
        self._min_interval = interval

    @abstractmethod
    def send(self, alerts: List[Alert]) -> bool:
        """发送通知

        Args:
            alerts: 告警列表（已按等级过滤）

        Returns:
            是否发送成功
        """
        pass

    def notify(self, alerts: List[Alert]) -> bool:
        """发送通知（带过滤和频率控制）

        Args:
            alerts: 告警列表

        Returns:
            是否发送成功或已跳过（False表示失败，True表示成功或已跳过）
        """
        if not self._should_notify(alerts):
            return True  # 静默跳过，不算失败

        filtered = self._filter_by_severity(alerts)
        if not filtered:
            return True

        result = self.send(filtered)
        if result:
            self._update_last_send_time()
        return result


class EmailNotifier(Notifier):
    """邮件通知器"""

    def __init__(
        self,
        smtp_host: str,
        smtp_port: int,
        smtp_user: str,
        smtp_password: str,
        from_addr: str,
        to_addrs: List[str],
        min_severity: AlertSeverity = AlertSeverity.WARNING,
        min_interval: float = 60.0,
    ):
        """初始化邮件通知器

        Args:
            smtp_host: SMTP 服务器地址
            smtp_port: SMTP 端口
            smtp_user: SMTP 用户名
            smtp_password: SMTP 密码
            from_addr: 发件人地址
            to_addrs: 收件人地址列表
            min_severity: 最小告警等级阈值
            min_interval: 最小通知间隔（秒）
        """
        super().__init__(min_severity)
        self.smtp_host = smtp_host
        self.smtp_port = smtp_port
        self.smtp_user = smtp_user
        self.smtp_password = smtp_password
        self.from_addr = from_addr
        self.to_addrs = to_addrs
        self._min_interval = min_interval

    def _format_alerts_html(self, alerts: List[Alert]) -> str:
        """格式化告警为 HTML

        Args:
            alerts: 告警列表

        Returns:
            HTML 格式的告警内容
        """
        rows = []
        for alert in alerts:
            severity_color = {
                AlertSeverity.INFO: "#17a2b8",
                AlertSeverity.WARNING: "#ffc107",
                AlertSeverity.CRITICAL: "#dc3545",
            }.get(alert.severity, "#6c757d")

            rows.append(f"""
            <tr>
                <td style="padding: 8px; border: 1px solid #ddd;">
                    <span style="background-color: {severity_color}; color: white; padding: 2px 8px; border-radius: 3px;">
                        {alert.severity.value}
                    </span>
                </td>
                <td style="padding: 8px; border: 1px solid #ddd;">{alert.alert_type.value}</td>
                <td style="padding: 8px; border: 1px solid #ddd;">{alert.drug_name}</td>
                <td style="padding: 8px; border: 1px solid #ddd;">{alert.drug_id}</td>
                <td style="padding: 8px; border: 1px solid #ddd;">{alert.get_message()}</td>
                <td style="padding: 8px; border: 1px solid #ddd;">{alert.timestamp.strftime('%Y-%m-%d %H:%M:%S')}</td>
            </tr>
            """)

        html = f"""
        <html>
        <head>
            <style>
                table {{ border-collapse: collapse; width: 100%; }}
                th {{ background-color: #343a40; color: white; padding: 12px; text-align: left; }}
                td {{ padding: 8px; border: 1px solid #ddd; }}
            </style>
        </head>
        <body>
            <h2>药房货架告警通知</h2>
            <p>检测时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
            <p>告警数量: {len(alerts)}</p>
            <table>
                <tr>
                    <th>严重等级</th>
                    <th>告警类型</th>
                    <th>药品名称</th>
                    <th>药品ID</th>
                    <th>告警详情</th>
                    <th>时间</th>
                </tr>
                {''.join(rows)}
            </table>
        </body>
        </html>
        """
        return html

    def _format_alerts_text(self, alerts: List[Alert]) -> str:
        """格式化告警为纯文本

        Args:
            alerts: 告警列表

        Returns:
            纯文本格式的告警内容
        """
        lines = [
            "=" * 60,
            "药房货架告警通知",
            "=" * 60,
            f"检测时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"告警数量: {len(alerts)}",
            "-" * 60,
        ]

        for i, alert in enumerate(alerts, 1):
            lines.append(f"\n[{i}] {alert.severity.value} - {alert.alert_type.value}")
            lines.append(f"    药品: {alert.drug_name} ({alert.drug_id})")
            lines.append(f"    详情: {alert.get_message()}")
            lines.append(f"    时间: {alert.timestamp.strftime('%Y-%m-%d %H:%M:%S')}")

        lines.append("\n" + "=" * 60)
        return "\n".join(lines)

    def send(self, alerts: List[Alert]) -> bool:
        """发送邮件通知

        Args:
            alerts: 告警列表

        Returns:
            是否发送成功
        """
        if not alerts or not self.to_addrs:
            return False

        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = f"[药房告警] 检测到 {len(alerts)} 条告警 - {datetime.now().strftime('%m-%d %H:%M')}"
            msg["From"] = self.from_addr
            msg["To"] = ", ".join(self.to_addrs)

            # 添加纯文本和 HTML 两个版本
            text_part = MIMEText(self._format_alerts_text(alerts), "plain", "utf-8")
            html_part = MIMEText(self._format_alerts_html(alerts), "html", "utf-8")
            msg.attach(text_part)
            msg.attach(html_part)

            # 发送邮件
            with smtplib.SMTP(self.smtp_host, self.smtp_port) as server:
                server.ehlo()
                server.starttls()
                server.login(self.smtp_user, self.smtp_password)
                server.sendmail(self.from_addr, self.to_addrs, msg.as_string())

            return True

        except Exception as e:
            print(f"[EmailNotifier] 发送邮件失败: {e}")
            return False


class DingTalkNotifier(Notifier):
    """钉钉 webhook 通知器"""

    def __init__(
        self,
        webhook_url: str,
        min_severity: AlertSeverity = AlertSeverity.WARNING,
        min_interval: float = 60.0,
        secret: Optional[str] = None,
    ):
        """初始化钉钉通知器

        Args:
            webhook_url: 钉钉 webhook 地址
            min_severity: 最小告警等级阈值
            min_interval: 最小通知间隔（秒）
            secret: 钉钉加签密钥（可选）
        """
        super().__init__(min_severity)
        self.webhook_url = webhook_url
        self.secret = secret
        self._min_interval = min_interval

    def _generate_sign(self) -> Optional[str]:
        """生成钉钉签名（如果配置了 secret）

        Returns:
            签名字符串或 None
        """
        if not self.secret:
            return None

        import hashlib
        import hmac
        import base64
        import urllib.parse

        timestamp = str(round(time.time() * 1000))
        secret_enc = self.secret.encode("utf-8")
        string_to_sign = f"{timestamp}\n{self.secret}"
        string_to_sign_enc = string_to_sign.encode("utf-8")
        hmac_code = hmac.new(secret_enc, string_to_sign_enc, hashlib.sha256).digest()
        sign = urllib.parse.quote_plus(base64.b64encode(hmac_code))
        return f"&timestamp={timestamp}&sign={sign}"

    def _build_markdown_content(self, alerts: List[Alert]) -> dict:
        """构建 Markdown 格式的消息内容

        Args:
            alerts: 告警列表

        Returns:
            钉钉消息 dict
        """
        # 按严重等级分组统计
        stats = {"CRITICAL": 0, "WARNING": 0, "INFO": 0}
        for alert in alerts:
            stats[alert.severity.value] = stats.get(alert.severity.value, 0) + 1

        # 构建告警详情
        alert_items = []
        for alert in alerts[:10]:  # 最多显示10条
            severity_emoji = {
                AlertSeverity.INFO: "ℹ️",
                AlertSeverity.WARNING: "⚠️",
                AlertSeverity.CRITICAL: "🚨",
            }.get(alert.severity, "❓")

            alert_items.append(f"- {severity_emoji} **{alert.drug_name}** ({alert.drug_id})\n  {alert.get_message()}")

        more_text = f"\n- ... 还有 {len(alerts) - 10} 条告警" if len(alerts) > 10 else ""

        content = f"""## 🚨 药房货架告警通知

**检测时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

### 告警统计
- 🔴 严重 (CRITICAL): {stats['CRITICAL']} 条
- 🟡 警告 (WARNING): {stats['WARNING']} 条
- 🔵 信息 (INFO): {stats['INFO']} 条

### 告警详情
{''.join(alert_items)}{more_text}
"""

        return {
            "msgtype": "markdown",
            "markdown": {
                "title": "药房货架告警通知",
                "text": content
            }
        }

    def _build_text_content(self, alerts: List[Alert]) -> dict:
        """构建文本格式的消息内容

        Args:
            alerts: 告警列表

        Returns:
            钉钉消息 dict
        """
        messages = [f"药房货架告警通知（{len(alerts)}条）："]
        for alert in alerts[:5]:  # 文本模式最多显示5条
            messages.append(f"• {alert.severity.value}: {alert.drug_name} - {alert.get_message()}")

        if len(alerts) > 5:
            messages.append(f"• ... 还有 {len(alerts) - 5} 条告警")

        return {
            "msgtype": "text",
            "text": {
                "content": "\n".join(messages)
            }
        }

    def send(self, alerts: List[Alert]) -> bool:
        """发送钉钉通知

        Args:
            alerts: 告警列表

        Returns:
            是否发送成功
        """
        if not alerts:
            return False

        try:
            # 根据告警数量选择消息格式
            if len(alerts) <= 3:
                payload = self._build_text_content(alerts)
            else:
                payload = self._build_markdown_content(alerts)

            # 添加签名（如果配置了 secret）
            url = self.webhook_url
            sign = self._generate_sign()
            if sign:
                url = f"{self.webhook_url}{sign}"

            # 发送请求
            data = json.dumps(payload).encode("utf-8")
            req = Request(url, data=data, headers={"Content-Type": "application/json"})

            with urlopen(req, timeout=10) as response:
                result = json.loads(response.read().decode("utf-8"))

            if result.get("errcode") == 0:
                return True
            else:
                print(f"[DingTalkNotifier] 钉钉返回错误: {result.get('errmsg')}")
                return False

        except HTTPError as e:
            print(f"[DingTalkNotifier] HTTP 错误: {e.code} - {e.reason}")
            return False
        except URLError as e:
            print(f"[DingTalkNotifier] URL 错误: {e.reason}")
            return False
        except Exception as e:
            print(f"[DingTalkNotifier] 发送失败: {e}")
            return False


class NotificationManager:
    """通知管理器 - 统一管理多种通知器"""

    def __init__(self):
        """初始化通知管理器"""
        self._notifiers: List[Notifier] = []

    def add_notifier(self, notifier: Notifier) -> None:
        """添加通知器

        Args:
            notifier: 通知器实例
        """
        self._notifiers.append(notifier)

    def remove_notifier(self, notifier: Notifier) -> None:
        """移除通知器

        Args:
            notifier: 通知器实例
        """
        if notifier in self._notifiers:
            self._notifiers.remove(notifier)

    def clear_notifiers(self) -> None:
        """清空所有通知器"""
        self._notifiers.clear()

    def notify(self, alerts: List[Alert]) -> dict:
        """发送通知到所有通知器

        Args:
            alerts: 告警列表

        Returns:
            各通知器的发送结果 dict {notifier_name: success}
        """
        results = {}
        for notifier in self._notifiers:
            name = notifier.__class__.__name__
            results[name] = notifier.notify(alerts)
        return results

    def notify_all(self, alerts: List[Alert]) -> bool:
        """发送通知到所有通知器（任一成功即返回True）

        Args:
            alerts: 告警列表

        Returns:
            是否有任意通知器成功
        """
        results = self.notify(alerts)
        return any(results.values())


def create_notifiers_from_config(config_manager) -> NotificationManager:
    """从配置创建通知管理器

    Args:
        config_manager: ConfigManager 实例

    Returns:
        配置好的 NotificationManager
    """
    manager = NotificationManager()

    # 获取通知开关
    notification_enabled = config_manager.get("notification_enabled", False)
    if not notification_enabled:
        return manager

    # 获取最小告警等级
    severity_str = config_manager.get("alert_severity_threshold", "WARNING")
    try:
        min_severity = AlertSeverity[severity_str.upper()]
    except KeyError:
        min_severity = AlertSeverity.WARNING

    # 获取通知间隔
    min_interval = config_manager.get("notification_min_interval", 60.0)

    # 添加邮件通知器
    email_config = config_manager.get("email_notification", {})
    if email_config.get("enabled"):
        try:
            email_notifier = EmailNotifier(
                smtp_host=email_config.get("smtp_host", ""),
                smtp_port=int(email_config.get("smtp_port", 587)),
                smtp_user=email_config.get("smtp_user", ""),
                smtp_password=email_config.get("smtp_password", ""),
                from_addr=email_config.get("from_addr", ""),
                to_addrs=email_config.get("to_addrs", []),
                min_severity=min_severity,
                min_interval=min_interval,
            )
            manager.add_notifier(email_notifier)
        except Exception as e:
            print(f"[NotificationManager] 创建邮件通知器失败: {e}")

    # 添加钉钉通知器
    dingtalk_config = config_manager.get("dingtalk_notification", {})
    if dingtalk_config.get("enabled"):
        try:
            dingtalk_notifier = DingTalkNotifier(
                webhook_url=dingtalk_config.get("webhook_url", ""),
                min_severity=min_severity,
                min_interval=min_interval,
                secret=dingtalk_config.get("secret"),
            )
            manager.add_notifier(dingtalk_notifier)
        except Exception as e:
            print(f"[NotificationManager] 创建钉钉通知器失败: {e}")

    return manager
