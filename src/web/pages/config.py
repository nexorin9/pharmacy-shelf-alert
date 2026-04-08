"""配置管理页面"""
import sys
import json
import yaml
from pathlib import Path
from datetime import datetime

# 添加项目根目录到 path
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

import streamlit as st
import pandas as pd

from src.cli.config import get_config_manager, ConfigManager
from src.models.shelf import Shelf, ShelfPosition, load_shelf_layout, save_shelf_layout
from src.models.drug import Drug
from src.models.drug_repository import DrugRepository


def get_config() -> ConfigManager:
    """获取配置管理器实例"""
    if "config_manager" not in st.session_state:
        st.session_state.config_manager = get_config_manager()
    return st.session_state.config_manager


def get_drug_repo():
    """获取药品仓库实例"""
    if "drug_repo" not in st.session_state:
        config = get_config()
        drug_dir = project_root / config.get_drug_data_dir()
        st.session_state.drug_repo = DrugRepository(str(drug_dir))
    return st.session_state.drug_repo


def load_shelf_layouts() -> list:
    """加载所有货架布局"""
    config = get_config()
    layout_dir = project_root / config.get_shelf_layout_dir()
    layouts = []
    if layout_dir.exists():
        for yaml_file in layout_dir.glob("*.yaml"):
            try:
                shelf = load_shelf_layout(str(yaml_file))
                layouts.append(shelf)
            except Exception:
                pass
    return layouts


def load_drugs() -> list:
    """加载所有药品"""
    drug_repo = get_drug_repo()
    return drug_repo.load_all()


def render_model_config():
    """渲染模型配置区域"""
    st.subheader("🤖 模型配置")

    config = get_config()

    col1, col2 = st.columns([3, 1])

    with col1:
        model_path = st.text_input(
            "模型路径",
            value=config.get_model_path(),
            help="YOLOv8 模型文件路径（如 yolov8n.pt）"
        )

    with col2:
        st.write("")  # 空白对齐
        st.write("")  # 空白对齐
        if st.button("💾 保存", key="save_model_path"):
            config.set("model_path", model_path)
            if config.save_config():
                st.success("模型路径已保存")
            else:
                st.error("保存失败")

    # 模型文件检查
    model_file = project_root / model_path
    if model_file.exists():
        st.success(f"✅ 模型文件存在: {model_path}")
    else:
        if model_path.startswith("yolov8"):
            st.info(f"ℹ️ 将使用 ultralytics 自动下载模型: {model_path}")
        else:
            st.warning(f"⚠️ 模型文件不存在: {model_path}")


def render_alert_threshold_config():
    """渲染告警阈值配置"""
    st.subheader("⚠️ 告警阈值配置")

    config = get_config()

    col1, col2 = st.columns(2)

    with col1:
        confidence = st.slider(
            "置信度阈值",
            min_value=0.0,
            max_value=1.0,
            value=config.get_confidence_threshold(),
            step=0.05,
            help="检测置信度低于此值时过滤掉"
        )

    with col2:
        position_tolerance = st.slider(
            "位置偏差容限",
            min_value=0.0,
            max_value=0.5,
            value=config.get_position_tolerance(),
            step=0.05,
            help="药品位置偏差超过此值时判定为错位"
        )

    col3, col4 = st.columns(2)

    with col3:
        severity_threshold = st.selectbox(
            "告警严重等级阈值",
            options=["INFO", "WARNING", "CRITICAL"],
            index=["INFO", "WARNING", "CRITICAL"].index(config.get("alert_severity_threshold", "INFO")),
            help="只记录此等级及以上的告警"
        )

    with col4:
        camera_interval = st.number_input(
            "摄像头检测间隔（秒）",
            min_value=0.5,
            max_value=60.0,
            value=config.get_camera_interval(),
            step=0.5,
            help="实时检测时每次检测的间隔"
        )

    if st.button("💾 保存阈值配置", key="save_threshold"):
        config.set("confidence_threshold", confidence)
        config.set("position_tolerance", position_tolerance)
        config.set("alert_severity_threshold", severity_threshold)
        config.set("camera_interval", camera_interval)
        if config.save_config():
            st.success("阈值配置已保存")
        else:
            st.error("保存失败")


def render_notification_config():
    """渲染通知配置"""
    st.subheader("📬 通知配置")

    config = get_config()

    notification_enabled = st.checkbox(
        "启用通知",
        value=config.get("notification_enabled", False),
        help="启用后将发送告警通知"
    )

    if notification_enabled:
        st.markdown("#### 邮件通知")

        col1, col2 = st.columns(2)
        with col1:
            email_enabled = st.checkbox(
                "启用邮件通知",
                value=config.get("email_notification", {}).get("enabled", False)
            )
            smtp_host = st.text_input(
                "SMTP 服务器",
                value=config.get("email_notification", {}).get("smtp_host", "")
            )
            smtp_port = st.number_input(
                "SMTP 端口",
                value=config.get("email_notification", {}).get("smtp_port", 587),
                min_value=1,
                max_value=65535
            )

        with col2:
            smtp_user = st.text_input(
                "SMTP 用户",
                value=config.get("email_notification", {}).get("smtp_user", "")
            )
            smtp_password = st.text_input(
                "SMTP 密码",
                value=config.get("email_notification", {}).get("smtp_password", ""),
                type="password"
            )
            from_addr = st.text_input(
                "发件人地址",
                value=config.get("email_notification", {}).get("from_addr", "")
            )

        to_addrs = st.text_input(
            "收件人地址（多个用逗号分隔）",
            value=",".join(config.get("email_notification", {}).get("to_addrs", []))
        )

        st.markdown("#### 钉钉通知")

        col3, col4 = st.columns(2)
        with col3:
            dingtalk_enabled = st.checkbox(
                "启用钉钉通知",
                value=config.get("dingtalk_notification", {}).get("enabled", False)
            )

        with col4:
            webhook_url = st.text_input(
                "钉钉 Webhook URL",
                value=config.get("dingtalk_notification", {}).get("webhook_url", ""),
                help="在钉钉群中添加自定义机器人获取 Webhook 地址"
            )

        if st.button("💾 保存通知配置", key="save_notification"):
            config.set("notification_enabled", notification_enabled)
            config.set("email_notification", {
                "enabled": email_enabled,
                "smtp_host": smtp_host,
                "smtp_port": smtp_port,
                "smtp_user": smtp_user,
                "smtp_password": smtp_password,
                "from_addr": from_addr,
                "to_addrs": [x.strip() for x in to_addrs.split(",") if x.strip()],
            })
            config.set("dingtalk_notification", {
                "enabled": dingtalk_enabled,
                "webhook_url": webhook_url,
            })
            if config.save_config():
                st.success("通知配置已保存")
            else:
                st.error("保存失败")
    else:
        if st.button("💾 保存通知设置", key="save_notification_disabled"):
            config.set("notification_enabled", False)
            if config.save_config():
                st.success("通知配置已保存")
            else:
                st.error("保存失败")


def render_shelf_layout_management():
    """渲染货架布局管理"""
    st.subheader("📦 货架布局管理")

    # 加载现有货架
    layouts = load_shelf_layouts()
    layout_names = [f"{s.id} - {s.name}" for s in layouts]
    layout_map = {f"{s.id} - {s.name}": s for s in layouts}

    tab_view, tab_add, tab_edit = st.tabs(["查看货架", "添加货架", "编辑货架"])

    with tab_view:
        if not layouts:
            st.info("暂无货架布局，请先添加货架。")
        else:
            selected_layout_name = st.selectbox(
                "选择货架",
                options=layout_names,
                key="view_shelf_select"
            )

            if selected_layout_name:
                selected_shelf = layout_map[selected_layout_name]

                st.markdown(f"**货架ID:** {selected_shelf.id}")
                st.markdown(f"**货架名称:** {selected_shelf.name}")
                st.markdown(f"**尺寸:** {selected_shelf.rows} 行 × {selected_shelf.cols} 列")
                st.markdown(f"**格子尺寸:** {selected_shelf.cell_width}mm × {selected_shelf.cell_height}mm")

                # 显示位置映射表
                positions_data = []
                for row in range(1, selected_shelf.rows + 1):
                    for col in range(1, selected_shelf.cols + 1):
                        pos = selected_shelf.get_position(row, col)
                        positions_data.append({
                            "行": row,
                            "列": col,
                            "药品ID": pos.drug_id if pos and pos.drug_id else "（空）"
                        })

                df = pd.DataFrame(positions_data)
                st.dataframe(df, use_container_width=True, hide_index=True)

                if st.button("🗑️ 删除此货架", key="delete_shelf_view"):
                    config = get_config()
                    layout_dir = project_root / config.get_shelf_layout_dir()
                    shelf_file = layout_dir / f"{selected_shelf.id}.yaml"
                    if shelf_file.exists():
                        shelf_file.unlink()
                        st.success(f"货架 {selected_shelf.id} 已删除")
                        st.rerun()
                    else:
                        st.error("货架文件不存在")

    with tab_add:
        with st.form("add_shelf_form"):
            shelf_id = st.text_input("货架ID", help="唯一标识，如 A1").strip()
            shelf_name = st.text_input("货架名称", help="显示名称，如 主货架").strip()
            rows = st.number_input("行数", min_value=1, max_value=20, value=4)
            cols = st.number_input("列数", min_value=1, max_value=20, value=6)
            cell_width = st.number_input("格子宽度(mm)", min_value=1, max_value=500, value=100)
            cell_height = st.number_input("格子高度(mm)", min_value=1, max_value=500, value=50)

            st.markdown("#### 药品位置映射（可选）")
            st.caption("输入格式：行,列,药品ID（每行一个）")

            positions_text = st.text_area(
                "位置映射",
                height=150,
                placeholder="1,1,drug_001\n1,2,drug_002\n...",
                help="定义每个位置的药品，空行会被忽略"
            )

            submitted = st.form_submit_button("➕ 添加货架")

            if submitted:
                if not shelf_id:
                    st.error("货架ID不能为空")
                elif any(s.id == shelf_id for s in layouts):
                    st.error(f"货架ID {shelf_id} 已存在")
                else:
                    # 创建货架对象
                    positions = {}
                    for line in positions_text.strip().split("\n"):
                        line = line.strip()
                        if not line:
                            continue
                        parts = line.split(",")
                        if len(parts) >= 3:
                            r, c, drug_id = int(parts[0].strip()), int(parts[1].strip()), parts[2].strip()
                            positions[(r, c)] = ShelfPosition(row=r, col=c, drug_id=drug_id)

                    shelf = Shelf(
                        id=shelf_id,
                        name=shelf_name or shelf_id,
                        rows=rows,
                        cols=cols,
                        cell_width=cell_width,
                        cell_height=cell_height,
                        positions=positions,
                    )

                    # 保存
                    config = get_config()
                    layout_dir = project_root / config.get_shelf_layout_dir()
                    layout_dir.mkdir(parents=True, exist_ok=True)
                    save_shelf_layout(shelf, layout_dir / f"{shelf_id}.yaml")

                    st.success(f"货架 {shelf_id} 已添加")
                    st.rerun()

    with tab_edit:
        if not layouts:
            st.info("暂无货架布局可编辑。")
        else:
            edit_layout_name = st.selectbox(
                "选择要编辑的货架",
                options=layout_names,
                key="edit_shelf_select"
            )

            if edit_layout_name:
                edit_shelf = layout_map[edit_layout_name]

                with st.form("edit_shelf_form"):
                    new_id = st.text_input("货架ID", value=edit_shelf.id).strip()
                    new_name = st.text_input("货架名称", value=edit_shelf.name).strip()
                    new_rows = st.number_input("行数", min_value=1, max_value=20, value=edit_shelf.rows)
                    new_cols = st.number_input("列数", min_value=1, max_value=20, value=edit_shelf.cols)
                    new_cell_width = st.number_input("格子宽度(mm)", min_value=1, max_value=500, value=int(edit_shelf.cell_width))
                    new_cell_height = st.number_input("格子高度(mm)", min_value=1, max_value=500, value=int(edit_shelf.cell_height))

                    # 显示当前映射供编辑参考
                    current_positions = []
                    for (r, c), pos in sorted(edit_shelf.positions.items()):
                        current_positions.append(f"{r},{c},{pos.drug_id or ''}")

                    st.markdown("#### 药品位置映射")
                    new_positions_text = st.text_area(
                        "位置映射（行,列,药品ID）",
                        value="\n".join(current_positions),
                        height=150
                    )

                    submitted = st.form_submit_button("💾 保存修改")

                    if submitted:
                        old_id = edit_shelf.id

                        # 解析新位置
                        new_positions = {}
                        for line in new_positions_text.strip().split("\n"):
                            line = line.strip()
                            if not line:
                                continue
                            parts = line.split(",")
                            if len(parts) >= 3:
                                r, c = int(parts[0].strip()), int(parts[1].strip())
                                drug_id = parts[2].strip() if parts[2].strip() else None
                                new_positions[(r, c)] = ShelfPosition(row=r, col=c, drug_id=drug_id)

                        new_shelf = Shelf(
                            id=new_id,
                            name=new_name or new_id,
                            rows=new_rows,
                            cols=new_cols,
                            cell_width=new_cell_width,
                            cell_height=new_cell_height,
                            positions=new_positions,
                        )

                        config = get_config()
                        layout_dir = project_root / config.get_shelf_layout_dir()

                        # 如果ID变更，删除旧文件
                        if old_id != new_id:
                            old_file = layout_dir / f"{old_id}.yaml"
                            if old_file.exists():
                                old_file.unlink()

                        save_shelf_layout(new_shelf, layout_dir / f"{new_id}.yaml")
                        st.success(f"货架 {new_id} 已保存")
                        st.rerun()


def render_drug_catalog_management():
    """渲染药品目录管理"""
    st.subheader("💊 药品目录管理")

    # 加载现有药品
    drugs = load_drugs()

    tab_list, tab_import, tab_export = st.tabs(["查看药品", "导入药品", "导出药品"])

    with tab_list:
        if not drugs:
            st.info("暂无药品数据，请先导入。")
        else:
            st.caption(f"共 {len(drugs)} 种药品")

            # 转为 DataFrame 显示
            drug_data = []
            for drug in drugs:
                drug_data.append({
                    "ID": drug.id,
                    "名称": drug.name,
                    "规格": drug.spec,
                    "货架位置": drug.shelf_position,
                    "条码": drug.barcode,
                })

            df = pd.DataFrame(drug_data)
            st.dataframe(df, use_container_width=True, hide_index=True)

            # 删除药品
            st.markdown("#### 删除药品")
            drug_options = [f"{d.id} - {d.name}" for d in drugs]
            selected_drug = st.selectbox("选择要删除的药品", options=["（选择药品）"] + drug_options, key="delete_drug_select")

            if selected_drug != "（选择药品）":
                drug_id = selected_drug.split(" - ")[0]
                if st.button("🗑️ 删除选中药品", key="delete_drug_btn"):
                    # 从所有 JSON 文件中移除该药品
                    config = get_config()
                    drug_dir = project_root / config.get_drug_data_dir()

                    for json_file in drug_dir.glob("*.json"):
                        try:
                            with open(json_file, "r", encoding="utf-8") as f:
                                data = json.load(f)

                            original_len = len(data)
                            data = [d for d in data if d.get("id") != drug_id]

                            if len(data) < original_len:
                                with open(json_file, "w", encoding="utf-8") as f:
                                    json.dump(data, f, ensure_ascii=False, indent=2)
                                st.success(f"药品 {drug_id} 已删除")
                                st.rerun()
                        except Exception:
                            pass

                    st.error("未找到该药品的记录")

    with tab_import:
        with st.form("import_drug_form"):
            st.markdown("#### 导入药品（JSON）")
            st.caption("支持两种格式：单个药品对象或药品数组")

            import_text = st.text_area(
                "粘贴 JSON 数据",
                height=200,
                placeholder='[\n  {"id": "drug_001", "name": "阿莫西林", "spec": "0.5g*12片", "shelf_position": "A1:1:1", "barcode": "6901234567890"},\n  {"id": "drug_002", "name": "布洛芬", "spec": "0.2g*20片", "shelf_position": "A1:1:2", "barcode": "6901234567891"}\n]'
            )

            file_upload = st.file_uploader("或上传 JSON 文件", type=["json"])

            submitted = st.form_submit_button("📥 导入")

            if submitted:
                json_data = None

                # 优先使用文件上传
                if file_upload is not None:
                    try:
                        json_data = json.load(file_upload)
                    except Exception as e:
                        st.error(f"文件解析失败: {e}")
                        json_data = None
                elif import_text.strip():
                    try:
                        json_data = json.loads(import_text)
                    except Exception as e:
                        st.error(f"JSON 解析失败: {e}")
                        json_data = None

                if json_data is not None:
                    # 统一为数组格式
                    if isinstance(json_data, dict):
                        json_data = [json_data]

                    # 验证并导入
                    imported_count = 0
                    errors = []

                    config = get_config()
                    drug_dir = project_root / config.get_drug_data_dir()
                    drug_dir.mkdir(parents=True, exist_ok=True)

                    # 保存到 drug_catalogue.json
                    catalog_file = drug_dir / "drug_catalogue.json"

                    # 读取现有数据
                    existing_drugs = {}
                    if catalog_file.exists():
                        try:
                            existing_data = json.load(open(catalog_file, "r", encoding="utf-8"))
                            for d in existing_data:
                                existing_drugs[d["id"]] = d
                        except Exception:
                            pass

                    for item in json_data:
                        try:
                            # 验证必要字段
                            required = ["id", "name", "spec", "shelf_position", "barcode"]
                            if not all(k in item for k in required):
                                errors.append(f"药品缺少必要字段: {item.get('id', 'unknown')}")
                                continue

                            # 检查冲突
                            if item["id"] in existing_drugs:
                                errors.append(f"药品ID {item['id']} 已存在，将跳过")

                            existing_drugs[item["id"]] = item
                            imported_count += 1
                        except Exception as e:
                            errors.append(f"处理 {item.get('id', 'unknown')} 时出错: {e}")

                    # 保存
                    with open(catalog_file, "w", encoding="utf-8") as f:
                        json.dump(list(existing_drugs.values()), f, ensure_ascii=False, indent=2)

                    if imported_count > 0:
                        st.success(f"成功导入 {imported_count} 种药品")
                    if errors:
                        for err in errors[:5]:
                            st.warning(err)
                    if len(errors) > 5:
                        st.warning(f"还有 {len(errors) - 5} 个警告...")

                    st.rerun()

    with tab_export:
        st.markdown("#### 导出药品目录")

        if not drugs:
            st.info("暂无药品可导出")
        else:
            # 导出为 JSON
            export_data = [drug.to_dict() for drug in drugs]
            json_str = json.dumps(export_data, ensure_ascii=False, indent=2)

            col1, col2 = st.columns(2)

            with col1:
                st.download_button(
                    label="📥 下载 JSON",
                    data=json_str,
                    file_name=f"drug_catalogue_{datetime.now().strftime('%Y%m%d')}.json",
                    mime="application/json",
                    help="导出药品目录为 JSON 文件"
                )

            with col2:
                # CSV 格式
                df = pd.DataFrame([drug.to_dict() for drug in drugs])
                csv_str = df.to_csv(index=False).encode("utf-8-sig")
                st.download_button(
                    label="📥 下载 CSV",
                    data=csv_str,
                    file_name=f"drug_catalogue_{datetime.now().strftime('%Y%m%d')}.csv",
                    mime="text/csv",
                    help="导出药品目录为 CSV 文件"
                )

            st.markdown("#### 预览")
            st.dataframe(df, use_container_width=True, hide_index=True)


def render_system_config():
    """渲染系统配置"""
    st.subheader("⚙️ 系统配置")

    config = get_config()

    col1, col2 = st.columns(2)

    with col1:
        camera_id = st.number_input(
            "默认摄像头ID",
            min_value=0,
            max_value=10,
            value=config.get("camera_id", 0),
            help="用于实时检测的默认摄像头"
        )

    with col2:
        log_level = st.selectbox(
            "日志级别",
            options=["DEBUG", "INFO", "WARNING", "ERROR"],
            index=["DEBUG", "INFO", "WARNING", "ERROR"].index(config.get("log_level", "INFO"))
        )

    st.markdown("#### 数据目录")

    col3, col4 = st.columns(2)

    with col3:
        alert_db_path = st.text_input(
            "告警数据库路径",
            value=config.get_alert_db_path()
        )

    with col4:
        sample_images_dir = st.text_input(
            "示例图片目录",
            value=config.get("sample_images_dir", "data/sample_images")
        )

    if st.button("💾 保存系统配置", key="save_system_config"):
        config.set("camera_id", camera_id)
        config.set("log_level", log_level)
        config.set("alert_db_path", alert_db_path)
        config.set("sample_images_dir", sample_images_dir)
        if config.save_config():
            st.success("系统配置已保存")
        else:
            st.error("保存失败")

    st.markdown("---")

    # 重置配置
    st.markdown("#### 重置配置")

    if st.button("🔄 重置为默认配置", key="reset_config"):
        config.reset_to_default()
        if config.save_config():
            st.success("配置已重置为默认值")
            st.rerun()
        else:
            st.error("重置失败")


def main():
    """配置管理页面主函数"""
    st.title("⚙️ 配置管理")
    st.markdown("---")

    # 侧边栏导航（通过 tabs 实现主导航）
    tab_model, tab_alert, tab_notification, tab_shelf, tab_drug, tab_system = st.tabs([
        "🤖 模型",
        "⚠️ 告警阈值",
        "📬 通知",
        "📦 货架布局",
        "💊 药品目录",
        "⚙️ 系统",
    ])

    with tab_model:
        render_model_config()

    with tab_alert:
        render_alert_threshold_config()

    with tab_notification:
        render_notification_config()

    with tab_shelf:
        render_shelf_layout_management()

    with tab_drug:
        render_drug_catalog_management()

    with tab_system:
        render_system_config()


if __name__ == "__main__":
    main()
