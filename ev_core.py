import random
import math
import heapq
from dataclasses import dataclass, field
from typing import List, Dict, Tuple, Optional, Union, Callable
import config

# 类型别名
NodeID = int
TaskID = int
VehicleID = int
Distance = float
Battery = float
Weight = float


# ===================== 1. 路网模块（封装接口） =====================
class RoadNetwork:
    """路网管理类：提供最短路径、节点管理等接口"""

    def __init__(self):
        self.adj_list: Dict[NodeID, Dict[NodeID, Distance]] = {}
        self.node_positions: Dict[NodeID, Tuple[float, float]] = {}
        self.node_types: Dict[NodeID, str] = {}  # warehouse/normal/charge

    def add_node(self, node_id: NodeID, pos: Tuple[float, float], node_type: str = "normal") -> None:
        """添加节点"""
        self.adj_list[node_id] = {}
        self.node_positions[node_id] = pos
        self.node_types[node_id] = node_type

    def add_edge(self, u: NodeID, v: NodeID) -> None:
        """添加双向边（计算欧氏距离）"""
        dx = self.node_positions[u][0] - self.node_positions[v][0]
        dy = self.node_positions[u][1] - self.node_positions[v][1]
        dist = math.hypot(dx, dy)
        self.adj_list[u][v] = dist
        self.adj_list[v][u] = dist

    def get_neighbors(self, node_id: NodeID) -> List[NodeID]:
        """获取节点邻居（计算节点度）"""
        return list(self.adj_list[node_id].keys())

    def get_node_type(self, node_id: NodeID) -> str:
        """获取节点类型"""
        return self.node_types.get(node_id, "normal")

    def get_node_degree(self, node_id: NodeID) -> int:
        """获取节点度"""
        return len(self.get_neighbors(node_id))

    def shortest_path(self, start: NodeID, end: NodeID) -> Tuple[List[NodeID], Distance]:
        """
        Dijkstra最短路径算法（封装接口）
        :return: (路径列表, 总距离)
        """
        if start not in self.adj_list or end not in self.adj_list:
            return [], float('inf')

        dist = {n: float('inf') for n in self.adj_list}
        prev = {n: None for n in self.adj_list}
        dist[start] = 0
        heap = [(0, start)]
        visited = set()

        while heap:
            d, u = heapq.heappop(heap)
            if u in visited:
                continue
            if u == end:
                break
            visited.add(u)
            for v, w in self.adj_list[u].items():
                if dist[v] > d + w:
                    dist[v] = d + w
                    prev[v] = u
                    heapq.heappush(heap, (dist[v], v))

        # 重构路径
        path = []
        cur = end
        while cur is not None:
            path.append(cur)
            cur = prev[cur]
        path.reverse()

        return path, dist[end]

    def get_all_nodes_by_type(self, node_type: str) -> List[NodeID]:
        """获取指定类型的所有节点"""
        return [n for n, t in self.node_types.items() if t == node_type]


# ===================== 2. 任务模块（封装接口） =====================
@dataclass
class Task:
    """任务类：封装任务属性和状态"""
    task_id: TaskID
    target_node_id: NodeID
    weight: Weight
    create_tick: int
    deadline: int
    parent_id: Optional[TaskID] = None  # 父任务ID（拆分后）
    status: str = "待分配"
    arrive_tick: Optional[int] = None

    @property
    def is_overdue(self) -> bool:
        """判断任务是否超时"""
        return config.GLOBAL_TICK > self.deadline

    @property
    def is_split(self) -> bool:
        """判断是否为拆分后的子任务"""
        return self.parent_id is not None


class TaskManager:
    """任务管理器：封装任务生成、拆分、状态管理接口"""

    def __init__(self, network: RoadNetwork):
        self.network = network
        self.tasks: Dict[TaskID, Task] = {}
        self.task_id_counter = config.TASK_ID_COUNTER

    def split_task(self, parent_task: Task) -> List[Task]:
        """
        动态拆分超重任务：
        - 单车载重上限 = SPLIT_THRESHOLD
        - 3.4 吨 → 4 辆车（1+1+1+0.4）
        - 1.2 吨 → 2 辆车（1+0.2）
        """
        max_load = config.SPLIT_THRESHOLD
        total_weight = parent_task.weight
        if total_weight <= max_load:
            return [parent_task]

        # 计算需要的车辆数（向上取整）
        num_vehicles = math.ceil(total_weight / max_load)
        subtasks = []
        remaining_weight = total_weight

        for i in range(num_vehicles):
            # 最后一辆车装剩余重量，其他车装满
            if i == num_vehicles - 1:
                w = remaining_weight
            else:
                w = min(max_load, remaining_weight)
                remaining_weight -= w

            subtask = Task(
                task_id=self._generate_task_id(),
                target_node_id=parent_task.target_node_id,
                weight=w,
                create_tick=parent_task.create_tick,
                deadline=parent_task.deadline,
                parent_id=parent_task.task_id
            )
            subtasks.append(subtask)
        return subtasks

    def compute_safe_deadline(self, target_node: NodeID, current_tick: int) -> int:
        """
        计算安全截止时间接口（公式：距离×耗时系数+缓冲）
        :param target_node: 任务节点
        :param current_tick: 当前Tick
        :return: 安全截止时间
        """
        _, dist = self.network.shortest_path(0, target_node)
        ticks_needed = dist * config.DEADLINE_PER_PIXEL
        return current_tick + int(ticks_needed) + config.SAFE_MARGIN

    def generate_task(self, current_tick: int) -> Optional[TaskID]:
        """
        生成任务接口（带权重控制）
        :param current_tick: 当前Tick
        :return: 生成的任务ID（None表示未生成）
        """
        # 每Tick最多生成1个任务
        if any(t.create_tick == current_tick for t in self.tasks.values()):
            return None

        # 获取可用节点（无未完成任务的普通节点）
        available_nodes = self._get_available_nodes()
        if not available_nodes:
            return None

        # 计算时间权重和节点权重
        time_weight = self._get_time_weight(current_tick)
        node_weights = [self._get_node_weight(n) for n in available_nodes]
        total_weight = sum(node_weights)

        if total_weight == 0:
            return None

        # 概率判断
        prob = config.BASE_TASK_PROB * time_weight
        if random.random() > prob:
            return None

        # 选择目标节点
        target_node = random.choices(available_nodes, weights=node_weights, k=1)[0]

        # 生成包裹重量（正态分布）
        weight = random.normalvariate(config.WEIGHT_MEAN, config.WEIGHT_STD)
        weight = max(config.WEIGHT_MIN, min(config.WEIGHT_MAX, weight))

        # 计算安全截止时间
        deadline = self.compute_safe_deadline(target_node, current_tick)

        # 创建父任务
        parent_task = Task(
            task_id=self._generate_task_id(),
            target_node_id=target_node,
            weight=weight,
            create_tick=current_tick,
            deadline=deadline
        )

        # 拆分任务并保存
        subtasks = self.split_task(parent_task)
        for task in subtasks:
            self.tasks[task.task_id] = task

        print(
            f"📌 Tick{current_tick} 生成任务{parent_task.task_id} | 重量{weight:.2f}吨 | 拆分为{len(subtasks)}个子任务")
        return parent_task.task_id

    def update_task_status(self, task_id: TaskID, status: str, arrive_tick: Optional[int] = None) -> None:
        """更新任务状态接口"""
        if task_id in self.tasks:
            self.tasks[task_id].status = status
            if arrive_tick:
                self.tasks[task_id].arrive_tick = arrive_tick

    def get_available_tasks(self) -> List[Task]:
        """获取所有待分配任务接口"""
        return [t for t in self.tasks.values() if t.status == "待分配"]

    # 内部辅助方法
    def _generate_task_id(self) -> TaskID:
        self.task_id_counter += 1
        config.TASK_ID_COUNTER = self.task_id_counter
        return self.task_id_counter

    def _get_available_nodes(self) -> List[NodeID]:
        used_nodes = {t.target_node_id for t in self.tasks.values() if t.status != "已完成"}
        return [n for n in self.network.get_all_nodes_by_type("normal") if n not in used_nodes]

    def _get_time_weight(self, tick: int) -> float:
        if 420 <= tick < 540 or 1020 <= tick < 1140:
            return config.TIME_WEIGHT_VALUES["peak_morning"]
        return config.TIME_WEIGHT_VALUES["normal"]

    def _get_node_weight(self, node_id: NodeID) -> float:
        degree = self.network.get_node_degree(node_id)
        if degree >= 8:
            return config.NODE_WEIGHT_VALUES["high"]
        elif degree >= 4:
            return config.NODE_WEIGHT_VALUES["medium"]
        else:
            return config.NODE_WEIGHT_VALUES["low"]


# ===================== 3. 车辆模块（封装所有公式接口） =====================
@dataclass
class Vehicle:
    """车辆类：封装所有公式计算接口"""
    vehicle_id: VehicleID
    current_node_id: NodeID = 0
    battery: Battery = config.MAX_BATTERY
    max_load: Weight = config.MAX_LOAD
    load: Weight = 0.0
    status: str = config.VehicleStatus.IDLE
    assigned_task: Optional[Task] = None
    path: List[NodeID] = field(default_factory=list)
    queue_ticks: int = 0  # 充电站排队时间
    is_visible: bool = True

    # 公式1：行驶耗时计算（接口）
    def calc_travel_time(self, distance: Distance) -> int:
        """
        公式1：T = ceil(D / V)
        :param distance: 行驶距离（像素）
        :return: 所需时间（Tick）
        """
        return math.ceil(distance / config.SPEED)

    # 公式2：动态耗电量计算（接口）
    def calc_battery_consume(self, distance: Distance, cargo_weight: Weight = 0.0) -> Battery:
        """
        公式2：C = D × (C_base + C_drag × W_cargo)
        :param distance: 行驶距离（像素）
        :param cargo_weight: 货物重量（吨）
        :return: 耗电量（电量单位）
        """
        return distance * (config.C_BASE + cargo_weight * config.C_DRAG)

    # 公式3：充电耗时计算（接口）
    def calc_charge_time(self, target_battery: Battery = config.MAX_BATTERY) -> int:
        """
        公式3：T_charge = queue_ticks + ceil((B_max - B_current) / R_charge)
        :param target_battery: 目标电量
        :return: 总充电时间（Tick）
        """
        need_charge = max(0, target_battery - self.battery)
        charge_ticks = math.ceil(need_charge / config.R_CHARGE)
        return self.queue_ticks + charge_ticks

    # 公式4-6：任务收益计算（接口）
    def calc_task_score(self, task: Task, shortest_distance: Distance) -> float:
        """
        公式4-6：Score = W×D×γ + max(0, T_deadline-T_arrive)×α - max(0, T_arrive-T_deadline)×β
        :param task: 任务对象
        :param shortest_distance: 仓库到任务节点的最短距离
        :return: 任务得分（收益/惩罚）
        """
        # 基础收益
        base_score = task.weight * shortest_distance * config.GAMMA

        # 电量耗尽惩罚
        if self.battery <= 0:
            return -config.PENALTY_BATTERY_DEPLETION

        # 提前奖励/超时惩罚
        if task.arrive_tick is None:
            bonus = 0
            penalty = config.PENALTY_BATTERY_DEPLETION
        else:
            bonus = max(0, task.deadline - task.arrive_tick) * config.ALPHA
            penalty = max(0, task.arrive_tick - task.deadline) * config.BETA

        return base_score + bonus - penalty

    # 移动接口（沿边行驶）
    def move_step(self, network: RoadNetwork) -> bool:
        """
        车辆移动一步（严格沿边）
        :param network: 路网对象
        :return: 是否移动成功
        """
        if self.status not in [config.VehicleStatus.MOVING, config.VehicleStatus.RETURNING] or len(self.path) < 2:
            return False

        next_node = self.path[1]
        edge_length = network.adj_list[self.current_node_id][next_node]

        # 计算本Tick行驶距离
        move_distance = min(config.SPEED, edge_length)

        # 计算耗电量（公式2）
        consume = self.calc_battery_consume(move_distance, self.load)
        self.battery = max(0.0, self.battery - consume)

        # 更新位置
        if edge_length <= config.SPEED:
            self.current_node_id = next_node
            self.path = self.path[1:]

        return True

    # 电量预判接口
    def is_battery_enough(self, network: RoadNetwork, target_node: NodeID, cargo_weight: Weight) -> bool:
        """
        预判电量是否足够完成任务+返回
        :param network: 路网对象
        :param target_node: 目标节点
        :param cargo_weight: 货物重量
        :return: 是否足够
        """
        # 计算去程+返程距离
        _, d1 = network.shortest_path(self.current_node_id, target_node)
        _, d2 = network.shortest_path(target_node, 0)
        total_dist = d1 + d2

        # 计算总耗电量（预留20%余量）
        total_consume = self.calc_battery_consume(total_dist, cargo_weight) * 1.2

        return self.battery >= total_consume


# ===================== 4. 主世界（封装整体接口） =====================
class EVWorld:
    """主世界类：对外提供统一接口"""

    def __init__(self):
        self.network = RoadNetwork()
        self.task_manager = TaskManager(self.network)
        self.vehicles: Dict[VehicleID, Vehicle] = {}
        self.charge_stations: Dict[NodeID, List[Vehicle]] = {}  # 充电站排队队列
        self.global_tick = config.GLOBAL_TICK
        self.total_score = 0.0

    def create_world(self, scale: str = "medium") -> None:
        """
        创建世界接口
        :param scale: 规模（small/medium/large）
        """
        scale_config = {
            "small": {"n": 10, "cs": 1, "v": 5},
            "medium": {"n": 20, "cs": 2, "v": 10},
            "large": {"n": 50, "cs": 4, "v": 20}
        }[scale]

        # 1. 创建仓库（0号节点）
        self.network.add_node(0, (config.CANVAS_WIDTH / 2, config.CANVAS_HEIGHT / 2), "warehouse")

        # 2. 创建普通节点
        node_id = 1
        while node_id <= scale_config["n"]:
            pos = self._generate_valid_position(config.MIN_NODE_DISTANCE)
            self.network.add_node(node_id, pos, "normal")
            node_id += 1

        # 3. 创建充电站（不与仓库重合+不互相直连）
        cs_nodes = []
        cs_id = scale_config["n"] + 1
        target_cs_num = scale_config["cs"]  # 目标充电站数量

        while len(cs_nodes) < target_cs_num:
            success = False
            for _ in range(config.MAX_GENERATE_ATTEMPTS):
                cs_pos = self._generate_valid_position(config.MIN_CS_DISTANCE)
                temp_id = cs_id
                self.network.add_node(temp_id, cs_pos, "charge")

                # 检查1：与仓库距离是否足够
                dist_to_warehouse = math.hypot(
                    cs_pos[0] - self.network.node_positions[0][0],
                    cs_pos[1] - self.network.node_positions[0][1]
                )
                if dist_to_warehouse < config.MIN_CS_DISTANCE:
                    del self.network.node_positions[temp_id]
                    del self.network.adj_list[temp_id]
                    del self.network.node_types[temp_id]
                    continue

                # 检查2：与已存在的充电站是否直连
                conflict = False
                for existing_cs in cs_nodes:
                    path, _ = self.network.shortest_path(temp_id, existing_cs)
                    if len(path) == 2:  # 直连（中间无其他节点）
                        conflict = True
                        break
                if conflict:
                    del self.network.node_positions[temp_id]
                    del self.network.adj_list[temp_id]
                    del self.network.node_types[temp_id]
                    continue

                # 无冲突，保留充电站
                cs_nodes.append(temp_id)
                self.charge_stations[temp_id] = []
                cs_id += 1
                success = True
                break
            if not success:
                print(f"⚠️  仅生成了 {len(cs_nodes)}/{target_cs_num} 个充电站（剩余位置不足）")
                break

        # 4. 创建路网连接
        nodes = list(self.network.node_positions.keys())
        for i in nodes:
            for j in nodes:
                if i < j:
                    dist = math.hypot(
                        self.network.node_positions[i][0] - self.network.node_positions[j][0],
                        self.network.node_positions[i][1] - self.network.node_positions[j][1]
                    )
                    if dist < config.CONNECTION_MAX_DIST:
                        self.network.add_edge(i, j)

        # 5. 创建车辆（初始电量保底）
        self._init_vehicles_with_safe_battery(scale_config["v"])

    def step(self) -> bool:
        """
        世界步进接口
        :return: 是否继续运行
        """
        self.global_tick += 1
        config.GLOBAL_TICK = self.global_tick

        # 1. 处理充电
        self._process_charging()

        # 2. 更新任务状态（超时）
        for task in self.task_manager.tasks.values():
            if task.status == "待分配" and task.is_overdue:
                self.task_manager.update_task_status(task.task_id, "超时")

        # 3. 生成新任务
        self.task_manager.generate_task(self.global_tick)

        # 4. 移动所有车辆
        self._move_all_vehicles()

        # 5. 检查任务完成
        self._check_task_completion()

        # 6. 电量预判+充电逻辑
        self._battery_check_and_charge()

        return self.global_tick < config.MAX_TICK

    # 对外封装接口
    def get_vehicle(self, vehicle_id: VehicleID) -> Optional[Vehicle]:
        """获取指定车辆"""
        return self.vehicles.get(vehicle_id)

    def assign_task_to_vehicle(self, vehicle_id: VehicleID, task_id: TaskID) -> bool:
        """
        分配任务给车辆接口
        :param vehicle_id: 车辆ID
        :param task_id: 任务ID
        :return: 是否分配成功
        """
        vehicle = self.get_vehicle(vehicle_id)
        task = self.task_manager.tasks.get(task_id)

        if not vehicle or not task or task.status != "待分配":
            return False

        # 计算最短路径
        path, _ = self.network.shortest_path(vehicle.current_node_id, task.target_node_id)
        vehicle.path = path
        vehicle.assigned_task = task
        vehicle.load = task.weight
        vehicle.status = config.VehicleStatus.MOVING
        self.task_manager.update_task_status(task_id, "执行中")

        return True

    def get_task(self, task_id: TaskID) -> Optional[Task]:
        """获取指定任务"""
        return self.task_manager.tasks.get(task_id)

    def get_all_tasks(self) -> List[Task]:
        """获取所有任务"""
        return list(self.task_manager.tasks.values())

    def get_all_vehicles(self) -> List[Vehicle]:
        """获取所有车辆"""
        return list(self.vehicles.values())

    # 内部辅助方法
    def _generate_valid_position(self, min_dist: float) -> Tuple[float, float]:
        for _ in range(config.MAX_GENERATE_ATTEMPTS):
            x = random.uniform(50, config.CANVAS_WIDTH - 50)
            y = random.uniform(50, config.CANVAS_HEIGHT - 50)
            if all(math.hypot(x - px, y - py) >= min_dist for px, py in self.network.node_positions.values()):
                return (x, y)
        return (config.CANVAS_WIDTH / 2, config.CANVAS_HEIGHT / 2)

    def _init_vehicles_with_safe_battery(self, vehicle_num: int) -> None:
        """初始化车辆（电量保底：覆盖最长路径）"""
        # 计算最长路径耗电量
        max_consume = 0.0
        normal_nodes = self.network.get_all_nodes_by_type("normal")
        cs_nodes = self.network.get_all_nodes_by_type("charge")

        for node in normal_nodes:
            # 仓库→节点→最近充电桩
            _, d1 = self.network.shortest_path(0, node)
            if cs_nodes:
                min_cs_dist = min([self.network.shortest_path(node, cs)[1] for cs in cs_nodes])
                total_dist = d1 + min_cs_dist
                # 计算满载耗电量
                consume = Vehicle(0).calc_battery_consume(total_dist, config.MAX_LOAD)
                max_consume = max(max_consume, consume)

        # 初始电量：最大消耗×1.1（10%余量）
        init_battery = max(config.MAX_BATTERY, max_consume * 1.1)

        # 创建车辆
        for vid in range(1, vehicle_num + 1):
            self.vehicles[vid] = Vehicle(
                vehicle_id=vid,
                battery=init_battery,
                is_visible=True
            )

    def _process_charging(self) -> None:
        """处理充电站充电逻辑"""
        for cs_node, queue in self.charge_stations.items():
            # 充电位：前MAX_SLOTS辆车充电
            charging_vehicles = queue[:config.MAX_SLOTS]
            waiting_vehicles = queue[config.MAX_SLOTS:]

            # 充电
            for vehicle in charging_vehicles:
                vehicle.battery = min(config.MAX_BATTERY, vehicle.battery + config.R_CHARGE)
                vehicle.status = config.VehicleStatus.CHARGING
                vehicle.queue_ticks = max(0, vehicle.queue_ticks - 1)

            # 排队
            for vehicle in waiting_vehicles:
                vehicle.status = config.VehicleStatus.QUEUING
                vehicle.queue_ticks += 1

            # 更新队列（移除充满电的车辆）
            self.charge_stations[cs_node] = [v for v in queue if v.battery < config.MAX_BATTERY]

    def _move_all_vehicles(self) -> None:
        """移动所有车辆"""
        for vehicle in self.vehicles.values():
            vehicle.move_step(self.network)

    def _check_task_completion(self) -> None:
        """检查任务完成状态"""
        for vehicle in self.vehicles.values():
            if vehicle.assigned_task and len(vehicle.path) == 0:
                # 任务完成
                task = vehicle.assigned_task
                self.task_manager.update_task_status(task.task_id, "已完成", self.global_tick)

                # 计算任务得分
                _, shortest_dist = self.network.shortest_path(0, task.target_node_id)
                score = vehicle.calc_task_score(task, shortest_dist)
                self.total_score += score

                # 重置车辆状态
                vehicle.load = 0.0
                vehicle.assigned_task = None
                vehicle.status = config.VehicleStatus.IDLE

    def _battery_check_and_charge(self) -> None:
        """电量预判+充电逻辑"""
        for vehicle in self.vehicles.values():
            if vehicle.status != config.VehicleStatus.IDLE or vehicle.current_node_id == 0:
                continue

            # 获取可用任务
            available_tasks = self.task_manager.get_available_tasks()
            if not available_tasks:
                # 无任务：返回仓库
                path, _ = self.network.shortest_path(vehicle.current_node_id, 0)
                vehicle.path = path
                vehicle.status = config.VehicleStatus.RETURNING
                continue

            # 预判下一个任务电量
            next_task = available_tasks[0]
            if not vehicle.is_battery_enough(self.network, next_task.target_node_id, next_task.weight):
                # 电量不足：去最近充电桩
                cs_nodes = self.network.get_all_nodes_by_type("charge")
                if cs_nodes:
                    # 找最近充电桩
                    cs_node = min(cs_nodes, key=lambda cs: self.network.shortest_path(vehicle.current_node_id, cs)[1])
                    path, _ = self.network.shortest_path(vehicle.current_node_id, cs_node)
                    vehicle.path = path
                    vehicle.status = config.VehicleStatus.MOVING
                    # 加入充电站队列
                    self.charge_stations[cs_node].append(vehicle)
                    continue

            # 电量足够：返回仓库
            path, _ = self.network.shortest_path(vehicle.current_node_id, 0)
            vehicle.path = path
            vehicle.status = config.VehicleStatus.RETURNING