"""药品数据仓库 - 支持从 JSON 文件加载药品数据"""
import json
import os
from typing import List, Optional
from .drug import Drug


class DrugRepository:
    """药品仓库，负责从 JSON 文件加载和管理药品数据"""

    def __init__(self, data_dir: str = "data/drugs"):
        """初始化药品仓库

        Args:
            data_dir: 药品数据目录路径，相对于项目根目录
        """
        self.data_dir = data_dir

    def load_from_file(self, file_path: str) -> List[Drug]:
        """从 JSON 文件加载药品数据

        Args:
            file_path: JSON 文件路径

        Returns:
            List[Drug]: 药品列表
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"药品数据文件不存在: {file_path}")

        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        drugs = []
        for item in data:
            drugs.append(Drug.from_dict(item))
        return drugs

    def load_all(self) -> List[Drug]:
        """从默认目录加载所有药品数据

        Returns:
            List[Drug]: 所有药品列表
        """
        if not os.path.exists(self.data_dir):
            return []

        all_drugs = []
        for filename in os.listdir(self.data_dir):
            if filename.endswith(".json"):
                file_path = os.path.join(self.data_dir, filename)
                try:
                    drugs = self.load_from_file(file_path)
                    all_drugs.extend(drugs)
                except Exception as e:
                    print(f"加载药品文件失败 {filename}: {e}")
        return all_drugs

    def find_by_id(self, drug_id: str, drugs: Optional[List[Drug]] = None) -> Optional[Drug]:
        """根据ID查找药品

        Args:
            drug_id: 药品ID
            drugs: 药品列表，如果为None则从默认目录加载

        Returns:
            Optional[Drug]: 找到的药品，未找到返回None
        """
        if drugs is None:
            drugs = self.load_all()
        for drug in drugs:
            if drug.id == drug_id:
                return drug
        return None

    def find_by_barcode(self, barcode: str, drugs: Optional[List[Drug]] = None) -> Optional[Drug]:
        """根据条码查找药品

        Args:
            barcode: 药品条码
            drugs: 药品列表，如果为None则从默认目录加载

        Returns:
            Optional[Drug]: 找到的药品，未找到返回None
        """
        if drugs is None:
            drugs = self.load_all()
        for drug in drugs:
            if drug.barcode == barcode:
                return drug
        return None

    def find_by_shelf(self, shelf_id: str, drugs: Optional[List[Drug]] = None) -> List[Drug]:
        """查找指定货架上的所有药品

        Args:
            shelf_id: 货架ID
            drugs: 药品列表，如果为None则从默认目录加载

        Returns:
            List[Drug]: 该货架上的药品列表
        """
        if drugs is None:
            drugs = self.load_all()
        return [drug for drug in drugs if drug.shelf_position.startswith(f"{shelf_id}:")]
