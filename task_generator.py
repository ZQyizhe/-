import random
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Protocol, Tuple

import config

NodeID = int
TaskID = int
Coordinate = Tuple[float, float]


class RoadNetworkLike(Protocol):
    node_positions: Dict[NodeID, Coordinate]

    def get_all_nodes_by_type(self, node_type: str) -> List[NodeID]:
        ...

    def get_node_degree(self, node_id: NodeID) -> int:
        ...


@dataclass
class GeneratedTask:
    """主循环可直接消费的动态任务数据。"""

    task_id: TaskID
    create_tick: int
    node_id: NodeID
    coordinate: Coordinate
    weight: float
    weight_unit: str = config.WEIGHT_UNIT

    def as_list(self) -> List[object]:
        """返回题目要求的 [产生时间, 坐标, 重量] 形式。"""
        return [self.create_tick, self.coordinate, self.weight]


class TaskGenerator:
    """
    动态任务生成器。

    - 时间权重：前 20% 低频，中间 40% 高峰，最后 40% 逐渐平息。
    - 位置权重：按节点度划分低/中/高频，核心节点更容易产生任务。
    - 重量生成：正态分布，默认均值 40kg，标准差 20kg，并截断到 10kg~150kg。
    """

    def __init__(
        self,
        network: RoadNetworkLike,
        seed: Optional[int] = None,
        normal_node_type: str = "normal",
    ) -> None:
        self.network = network
        self.normal_node_type = normal_node_type
        self.random = random.Random(seed)
        self.task_id_counter = config.TASK_ID_COUNTER

    def generate(self, current_tick: int) -> List[GeneratedTask]:
        """根据当前 Tick 生成 0 到多个任务。"""
        candidate_nodes = self._get_candidate_nodes()
        if not candidate_nodes:
            return []

        task_count = self._sample_task_count(current_tick)
        if task_count <= 0:
            return []

        task_count = min(task_count, len(candidate_nodes), config.MAX_TASKS_PER_TICK)
        node_weights = [self._node_weight(node_id) for node_id in candidate_nodes]
        selected_nodes = self._weighted_sample_without_replacement(candidate_nodes, node_weights, task_count)

        return [self._build_task(current_tick, node_id) for node_id in selected_nodes]

    def generate_as_lists(self, current_tick: int) -> List[List[object]]:
        """返回题目指定的 [产生时间, 坐标, 重量] 任务列表。"""
        return [task.as_list() for task in self.generate(current_tick)]

    def _sample_task_count(self, current_tick: int) -> int:
        # 使用已有 BASE_TASK_PROB，并叠加时间阶段权重。高峰期允许一个 Tick 多任务涌现。
        expected = config.BASE_TASK_PROB * self._time_weight(current_tick) * config.MAX_TASKS_PER_TICK
        count = 0
        while expected > 1:
            count += 1
            expected -= 1
        if self.random.random() < expected:
            count += 1
        return count

    def _build_task(self, current_tick: int, node_id: NodeID) -> GeneratedTask:
        self.task_id_counter += 1
        config.TASK_ID_COUNTER = self.task_id_counter
        return GeneratedTask(
            task_id=self.task_id_counter,
            create_tick=current_tick,
            node_id=node_id,
            coordinate=self.network.node_positions[node_id],
            weight=self._sample_weight(),
        )

    def _sample_weight(self) -> float:
        weight = self.random.gauss(config.WEIGHT_MEAN, config.WEIGHT_STD)
        weight = max(config.WEIGHT_MIN, min(config.WEIGHT_MAX, weight))
        return round(weight, 2)

    def _time_weight(self, current_tick: int) -> float:
        progress = current_tick / max(1, config.MAX_TICK)
        low_start, low_end = config.TASK_TIME_PHASES["low"]
        peak_start, peak_end = config.TASK_TIME_PHASES["peak"]
        cooldown_start, cooldown_end = config.TASK_TIME_PHASES["cooldown"]

        if low_start <= progress < low_end:
            return config.TIME_WEIGHT_VALUES["low"]
        if peak_start <= progress < peak_end:
            return config.TIME_WEIGHT_VALUES["peak"]
        if cooldown_start <= progress <= cooldown_end:
            phase_progress = (progress - cooldown_start) / max(1e-9, cooldown_end - cooldown_start)
            peak = config.TIME_WEIGHT_VALUES["peak"]
            cooldown = config.TIME_WEIGHT_VALUES["cooldown"]
            return peak + (cooldown - peak) * phase_progress
        return config.TIME_WEIGHT_VALUES["low"]

    def _node_weight(self, node_id: NodeID) -> float:
        degree = self.network.get_node_degree(node_id)
        if degree >= config.NODE_DEGREE_CATEGORIES["high"][0]:
            return config.NODE_WEIGHT_VALUES["high"]
        if degree >= config.NODE_DEGREE_CATEGORIES["medium"][0]:
            return config.NODE_WEIGHT_VALUES["medium"]
        return config.NODE_WEIGHT_VALUES["low"]

    def _get_candidate_nodes(self) -> List[NodeID]:
        if hasattr(self.network, "get_all_nodes_by_type"):
            nodes = self.network.get_all_nodes_by_type(self.normal_node_type)
            if nodes:
                return nodes
        return list(self.network.node_positions.keys())

    def _weighted_sample_without_replacement(
        self,
        items: List[NodeID],
        weights: List[float],
        count: int,
    ) -> List[NodeID]:
        pool = list(zip(items, weights))
        selected: List[NodeID] = []
        for _ in range(count):
            total_weight = sum(weight for _, weight in pool)
            if total_weight <= 0:
                break
            pick = self.random.uniform(0, total_weight)
            acc = 0.0
            for index, (item, weight) in enumerate(pool):
                acc += weight
                if acc >= pick:
                    selected.append(item)
                    pool.pop(index)
                    break
        return selected
