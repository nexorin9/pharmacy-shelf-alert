"""
性能基准测试 - 测试各模块性能：图像预处理、模型推理、货架比对引擎
"""
import os
import sys
import time
import json
import tempfile
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any

import numpy as np

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.detection.capture import ImageCapture
from src.detection.detector import DrugDetector, clear_model_cache
from src.comparison.engine import ShelfComparisonEngine
from src.models.detection import DetectionResult, DetectedBox
from src.models.shelf import Shelf, ShelfPosition


class BenchmarkResults:
    """基准测试结果收集器"""

    def __init__(self):
        self.results: Dict[str, List[float]] = {}
        self.metadata: Dict[str, Any] = {}

    def add_result(self, name: str, value: float):
        """添加单个测试结果"""
        if name not in self.results:
            self.results[name] = []
        self.results[name].append(value)

    def add_metadata(self, key: str, value: Any):
        """添加元数据"""
        self.metadata[key] = value

    def get_stats(self, name: str) -> Dict[str, float]:
        """获取某项测试的统计信息"""
        if name not in self.results or not self.results[name]:
            return {}

        values = self.results[name]
        if len(values) == 0:
            return {}

        if len(values) == 1:
            return {
                "count": 1,
                "min": values[0],
                "max": values[0],
                "mean": values[0],
                "median": values[0],
                "std": 0.0,
                "p95": values[0],
                "p99": values[0],
            }

        return {
            "count": len(values),
            "min": min(values),
            "max": max(values),
            "mean": np.mean(values),
            "median": np.median(values),
            "std": np.std(values),
            "p95": np.percentile(values, 95),
            "p99": np.percentile(values, 99),
        }

    def generate_report(self) -> str:
        """生成性能报告"""
        lines = []
        lines.append("=" * 70)
        lines.append("性能基准测试报告")
        lines.append(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("=" * 70)

        # 元数据
        if self.metadata:
            lines.append("\n【环境信息】")
            for key, value in self.metadata.items():
                lines.append(f"  {key}: {value}")

        # 各模块测试结果
        lines.append("\n【图像预处理吞吐量】")
        self._report_section(lines, "图像预处理", [
            "image_preprocess_single",
            "image_preprocess_batch_10",
            "image_preprocess_batch_50",
        ])

        lines.append("\n【YOLOv8 推理延迟】")
        self._report_section(lines, "模型推理", [
            "yolo_load_model",
            "yolo_inference_single",
            "yolo_inference_batch_10",
            "yolo_inference_batch_50",
        ])

        lines.append("\n【货架比对引擎性能】")
        self._report_section(lines, "比对引擎", [
            "comparison_single_empty",
            "comparison_single_normal",
            "comparison_single_missing",
            "comparison_single_extra",
            "comparison_single_mixed",
            "comparison_batch_100",
            "comparison_batch_500",
        ])

        # 性能建议
        lines.append("\n【性能优化建议】")
        lines.extend(self._generate_suggestions())

        lines.append("\n" + "=" * 70)
        return "\n".join(lines)

    def _report_section(self, lines: List[str], title: str, metric_names: List[str]):
        """输出报告分区"""
        lines.append(f"\n  {title}:")
        has_data = False
        for name in metric_names:
            stats = self.get_stats(name)
            if stats:
                has_data = True
                lines.append(f"    {name}:")
                lines.append(f"      次数: {stats['count']}")
                lines.append(f"      最小: {stats['min']*1000:.2f} ms")
                lines.append(f"      最大: {stats['max']*1000:.2f} ms")
                lines.append(f"      平均: {stats['mean']*1000:.2f} ms")
                lines.append(f"      中位数: {stats['median']*1000:.2f} ms")
                lines.append(f"      标准差: {stats['std']*1000:.2f} ms")
                lines.append(f"      P95: {stats['p95']*1000:.2f} ms")
                lines.append(f"      P99: {stats['p99']*1000:.2f} ms")
        if not has_data:
            lines.append(f"    (无数据)")

    def _generate_suggestions(self) -> List[str]:
        """生成性能优化建议"""
        suggestions = []

        # 分析预处理性能
        if "image_preprocess_single" in self.results:
            single_time = np.mean(self.results["image_preprocess_single"])
            if single_time > 0.1:
                suggestions.append("  - 图像预处理延迟较高，考虑使用更高效的图像库或减少不必要的变换")
            else:
                suggestions.append("  - 图像预处理性能良好")

        # 分析 YOLO 推理性能
        if "yolo_inference_single" in self.results:
            single_time = np.mean(self.results["yolo_inference_single"])
            if single_time > 0.5:
                suggestions.append("  - YOLOv8 单图推理延迟较高，建议使用 GPU 加速或考虑模型量化")
            elif single_time > 0.2:
                suggestions.append("  - YOLOv8 推理延迟中等，可考虑批量处理提升吞吐量")
            else:
                suggestions.append("  - YOLOv8 推理性能良好")

        # 分析批量处理效率
        if "yolo_inference_single" in self.results and "yolo_inference_batch_10" in self.results:
            single_time = np.mean(self.results["yolo_inference_single"])
            batch_time = np.mean(self.results["yolo_inference_batch_10"])
            batch_per_item = batch_time / 10
            if batch_per_item < single_time * 0.8:
                suggestions.append("  - 批量处理效率优于单图处理，建议批量场景使用批量推理")
            else:
                suggestions.append("  - 批量处理效率与单图相近，实时场景可考虑单图处理")

        # 分析比对引擎
        if "comparison_single_normal" in self.results:
            comp_time = np.mean(self.results["comparison_single_normal"])
            if comp_time > 0.1:
                suggestions.append("  - 货架比对引擎延迟较高，检查是否需要优化数据结构和缓存策略")
            else:
                suggestions.append("  - 货架比对引擎性能良好")

        return suggestions if suggestions else ["  - 所有模块性能正常"]


def create_test_image(width: int = 1280, height: int = 720) -> np.ndarray:
    """创建测试用合成图像"""
    # 生成一个带有随机噪点的彩色图像
    image = np.random.randint(0, 255, (height, width, 3), dtype=np.uint8)
    # 添加一些几何形状模拟药盒
    cv2 = None
    try:
        import cv2 as cv2
    except ImportError:
        pass
    if cv2 is not None:
        for _ in range(10):
            x, y = np.random.randint(0, width - 100), np.random.randint(0, height - 100)
            w, h = np.random.randint(50, 150), np.random.randint(50, 150)
            color = tuple(np.random.randint(0, 255, 3).tolist())
            cv2.rectangle(image, (x, y), (x + w, y + h), color, -1)
    return image


def create_test_shelf(rows: int = 4, cols: int = 6) -> Shelf:
    """创建测试用货架"""
    shelf = Shelf(
        id="BENCHMARK",
        name="Benchmark Test Shelf",
        rows=rows,
        cols=cols,
        cell_width=100.0,
        cell_height=80.0,
    )
    # 填充测试药品位置
    drug_id = 1
    for row in range(1, rows + 1):
        for col in range(1, cols + 1):
            if drug_id <= 20:  # 最多20个测试药品
                shelf.set_position(row, col, f"D{drug_id:03d}")
                drug_id += 1
    return shelf


def create_test_detection_result(
    num_boxes: int = 10,
    shelf_rows: int = 4,
    shelf_cols: int = 6,
    image_width: int = 1280,
    image_height: int = 720,
) -> DetectionResult:
    """创建测试用检测结果"""
    # 计算每个格子的像素大小
    cell_w = image_width / shelf_cols
    cell_h = image_height / shelf_rows

    detected_boxes = []
    for i in range(num_boxes):
        # 模拟检测框在图像上的分布
        row = (i % shelf_rows) + 1
        col = (i // shelf_rows) + 1
        center_x = (col - 0.5) * cell_w
        center_y = (row - 0.5) * cell_h

        box = DetectedBox(
            drug_id=f"D{(i % 20) + 1:03d}",
            x=center_x - cell_w * 0.4,
            y=center_y - cell_h * 0.4,
            w=cell_w * 0.8,
            h=cell_h * 0.8,
            confidence=0.85 + np.random.random() * 0.14,
        )
        detected_boxes.append(box)

    return DetectionResult(
        image_path="benchmark_test.jpg",
        timestamp=datetime.now(),
        detected_boxes=detected_boxes,
    )


def benchmark_image_preprocessing(br: BenchmarkResults, iterations: int = 100):
    """测试图像预处理吞吐量"""
    print("\n[基准测试] 图像预处理吞吐量...")

    test_images = [create_test_image() for _ in range(10)]

    # 单图预处理
    times = []
    for _ in range(iterations):
        image = test_images[_ % len(test_images)]
        start = time.perf_counter()
        ImageCapture.resize_and_normalize(image, target_size=(640, 640))
        times.append(time.perf_counter() - start)
    for t in times:
        br.add_result("image_preprocess_single", t)
    print(f"  单图预处理: {np.mean(times)*1000:.2f} ms/图")

    # 批量预处理 (10张)
    times = []
    for _ in range(iterations // 10):
        start = time.perf_counter()
        for img in test_images:
            ImageCapture.resize_and_normalize(img, target_size=(640, 640))
        times.append(time.perf_counter() - start)
    for t in times:
        br.add_result("image_preprocess_batch_10", t)
    print(f"  批量预处理(10张): {np.mean(times)*1000:.2f} ms/批")

    # 批量预处理 (50张)
    large_batch = test_images * 5
    times = []
    for _ in range(iterations // 50):
        start = time.perf_counter()
        for img in large_batch:
            ImageCapture.resize_and_normalize(img, target_size=(640, 640))
        times.append(time.perf_counter() - start)
    for t in times:
        br.add_result("image_preprocess_batch_50", t)
    print(f"  批量预处理(50张): {np.mean(times)*1000:.2f} ms/批")


def benchmark_yolo_inference(br: BenchmarkResults, iterations: int = 50):
    """测试 YOLOv8 推理延迟"""
    print("\n[基准测试] YOLOv8 推理延迟...")

    detector = DrugDetector()

    # 测试图像
    test_image = create_test_image()

    # 模型加载时间（仅记录，不计入推理统计）
    print("  加载 YOLOv8 模型...")
    start = time.perf_counter()
    detector.load_model()
    load_time = time.perf_counter() - start
    br.add_result("yolo_load_model", load_time)
    print(f"  模型加载: {load_time*1000:.2f} ms")

    # 单图推理
    print(f"  执行 {iterations} 次单图推理...")
    times = []
    for i in range(iterations):
        start = time.perf_counter()
        detector.detect(test_image)
        times.append(time.perf_counter() - start)
    for t in times:
        br.add_result("yolo_inference_single", t)
    print(f"  单图推理: {np.mean(times)*1000:.2f} ms/图")

    # 批量推理 (10张)
    batch_10 = [create_test_image() for _ in range(10)]
    times = []
    for _ in range(iterations // 10):
        start = time.perf_counter()
        detector.detect_batch(batch_10)
        times.append(time.perf_counter() - start)
    for t in times:
        br.add_result("yolo_inference_batch_10", t)
    print(f"  批量推理(10张): {np.mean(times)*1000:.2f} ms/批")

    # 批量推理 (50张)
    batch_50 = [create_test_image() for _ in range(50)]
    times = []
    for _ in range(iterations // 50):
        start = time.perf_counter()
        detector.detect_batch(batch_50)
        times.append(time.perf_counter() - start)
    for t in times:
        br.add_result("yolo_inference_batch_50", t)
    print(f"  批量推理(50张): {np.mean(times)*1000:.2f} ms/批")

    # 清理模型缓存
    clear_model_cache()


def benchmark_comparison_engine(br: BenchmarkResults, iterations: int = 100):
    """测试货架比对引擎性能"""
    print("\n[基准测试] 货架比对引擎性能...")

    engine = ShelfComparisonEngine(
        shelf_layout_dir=str(project_root / "data" / "shelf_layouts"),
        drug_data_dir=str(project_root / "data" / "drugs"),
    )

    test_shelf = create_test_shelf(rows=4, cols=6)

    # 场景1: 空检测结果
    print("  测试空检测结果比对...")
    empty_result = DetectionResult(
        image_path="benchmark_empty.jpg",
        timestamp=datetime.now(),
        detected_boxes=[],
    )
    times = []
    for _ in range(iterations):
        start = time.perf_counter()
        engine.compare(empty_result, shelf=test_shelf)
        times.append(time.perf_counter() - start)
    for t in times:
        br.add_result("comparison_single_empty", t)
    print(f"  空检测比对: {np.mean(times)*1000:.2f} ms/次")

    # 场景2: 正常场景（所有药品正确位置）
    print("  测试正常场景比对...")
    normal_result = create_test_detection_result(
        num_boxes=12, shelf_rows=4, shelf_cols=6
    )
    times = []
    for _ in range(iterations):
        start = time.perf_counter()
        engine.compare(normal_result, shelf=test_shelf)
        times.append(time.perf_counter() - start)
    for t in times:
        br.add_result("comparison_single_normal", t)
    print(f"  正常比对: {np.mean(times)*1000:.2f} ms/次")

    # 场景3: 缺失告警场景
    print("  测试缺失告警场景...")
    missing_result = create_test_detection_result(
        num_boxes=8, shelf_rows=4, shelf_cols=6  # 缺少4个药品
    )
    times = []
    for _ in range(iterations):
        start = time.perf_counter()
        engine.compare(missing_result, shelf=test_shelf)
        times.append(time.perf_counter() - start)
    for t in times:
        br.add_result("comparison_single_missing", t)
    print(f"  缺失告警比对: {np.mean(times)*1000:.2f} ms/次")

    # 场景4: 多余告警场景
    print("  测试多余告警场景...")
    extra_result = create_test_detection_result(
        num_boxes=16, shelf_rows=4, shelf_cols=6  # 多4个药品
    )
    times = []
    for _ in range(iterations):
        start = time.perf_counter()
        engine.compare(extra_result, shelf=test_shelf)
        times.append(time.perf_counter() - start)
    for t in times:
        br.add_result("comparison_single_extra", t)
    print(f"  多余告警比对: {np.mean(times)*1000:.2f} ms/次")

    # 场景5: 混合告警场景
    print("  测试混合告警场景...")
    mixed_result = create_test_detection_result(
        num_boxes=14, shelf_rows=4, shelf_cols=6  # 多2个，且位置可能错误
    )
    times = []
    for _ in range(iterations):
        start = time.perf_counter()
        engine.compare(mixed_result, shelf=test_shelf)
        times.append(time.perf_counter() - start)
    for t in times:
        br.add_result("comparison_single_mixed", t)
    print(f"  混合告警比对: {np.mean(times)*1000:.2f} ms/次")

    # 批量比对 (100次)
    print("  测试批量比对(100次)...")
    times = []
    batch_100_iterations = max(1, iterations // 100)
    for _ in range(batch_100_iterations):
        start = time.perf_counter()
        for _ in range(100):
            engine.compare(normal_result, shelf=test_shelf)
        times.append(time.perf_counter() - start)
    for t in times:
        br.add_result("comparison_batch_100", t)
    print(f"  批量比对(100次): {np.mean(times)*1000:.2f} ms")

    # 批量比对 (500次)
    print("  测试批量比对(500次)...")
    times = []
    batch_500_iterations = max(1, iterations // 500)
    for _ in range(batch_500_iterations):
        start = time.perf_counter()
        for _ in range(500):
            engine.compare(normal_result, shelf=test_shelf)
        times.append(time.perf_counter() - start)
    for t in times:
        br.add_result("comparison_batch_500", t)
    print(f"  批量比对(500次): {np.mean(times)*1000:.2f} ms")


def save_report(br: BenchmarkResults, output_path: str = None):
    """保存报告到文件"""
    report = br.generate_report()

    if output_path is None:
        output_path = project_root / "logs" / "benchmark_report.txt"
    else:
        output_path = Path(output_path)

    # 确保目录存在
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(report)

    print(f"\n报告已保存到: {output_path}")

    # 同时保存 JSON 格式的原始数据
    json_path = output_path.with_suffix(".json")
    json_data = {
        "metadata": br.metadata,
        "results": br.results,
    }
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(json_data, f, indent=2, ensure_ascii=False)
    print(f"JSON 数据已保存到: {json_path}")


def collect_metadata(br: BenchmarkResults):
    """收集环境元数据"""
    import platform
    import sys

    br.add_metadata("platform", platform.platform())
    br.add_metadata("python_version", sys.version)
    br.add_metadata("timestamp", datetime.now().isoformat())

    # 检查关键依赖
    deps = {}
    try:
        import cv2
        deps["opencv"] = cv2.__version__
    except ImportError:
        deps["opencv"] = "not installed"

    try:
        import numpy
        deps["numpy"] = numpy.__version__
    except ImportError:
        deps["numpy"] = "not installed"

    try:
        import ultralytics
        deps["ultralytics"] = ultralytics.__version__
    except ImportError:
        deps["ultralytics"] = "not installed"

    try:
        import torch
        deps["torch"] = torch.__version__
        deps["cuda_available"] = torch.cuda.is_available()
        if torch.cuda.is_available():
            deps["cuda_version"] = torch.version.cuda
    except ImportError:
        deps["torch"] = "not installed"

    br.add_metadata("dependencies", deps)


def main():
    """主函数"""
    print("=" * 70)
    print("药房错位预警系统 - 性能基准测试")
    print("=" * 70)

    # 创建结果收集器
    br = BenchmarkResults()

    # 收集环境信息
    collect_metadata(br)

    # 运行各项基准测试
    try:
        benchmark_image_preprocessing(br, iterations=100)
    except Exception as e:
        print(f"  [警告] 图像预处理基准测试失败: {e}")

    try:
        benchmark_yolo_inference(br, iterations=50)
    except Exception as e:
        print(f"  [警告] YOLOv8 推理基准测试失败: {e}")

    try:
        benchmark_comparison_engine(br, iterations=100)
    except Exception as e:
        print(f"  [警告] 比对引擎基准测试失败: {e}")

    # 生成并保存报告
    print("\n" + "=" * 70)
    report = br.generate_report()
    print(report)

    # 保存报告
    save_report(br)

    print("\n基准测试完成!")


if __name__ == "__main__":
    main()