# ===================== 全局时间配置 =====================
GLOBAL_TICK: int = 0
MAX_TICK: int = 1440  # 模拟一天24小时（分钟）

# ===================== 地图路网配置 =====================
CANVAS_WIDTH: int = 800
CANVAS_HEIGHT: int = 600
MIN_NODE_DISTANCE: int = 100  # 普通节点最小间距（像素）
MIN_CS_DISTANCE: int = 120    # 充电站最小间距（像素）
CONNECTION_MAX_DIST: int = 280# 节点连接最大距离（像素）
MAX_GENERATE_ATTEMPTS: int = 500  # 节点生成最大尝试次数

# ===================== 车辆核心公式常量 =====================
MAX_LOAD: float = 1.0           # 单车载重上限（吨）
MAX_BATTERY: float = 1000.0     # 电池满电容量（电量单位）
SPEED: float = 5.0              # 每Tick行驶距离（像素）

# 公式2：动态耗电系数
C_BASE: float = 0.1             # 空车基础耗电率（电量/像素）
C_DRAG: float = 0.05            # 重量拖拽系数（电量/(像素·吨)）

# 公式3：充电系数
R_CHARGE: float = 20.0          # 充电速率（电量/Tick）
MAX_SLOTS: int = 3              # 充电站最大充电桩数

# ===================== 任务收益公式常量 =====================
GAMMA: float = 0.1              # 公式4：基础收益转化系数
ALPHA: float = 2.0              # 公式5：提前奖励系数
BETA: float = 3.0               # 公式6：超时惩罚系数
PENALTY_BATTERY_DEPLETION: float = 1000  # 电量耗尽惩罚值

# ===================== 任务属性 =====================
TASK_ID_COUNTER: int = 0
WEIGHT_MEAN: float = 1.0        # 均值：1吨
WEIGHT_STD: float = 0.3         # 标准差：0.3吨（标准正态分布）
# 不再用 MIN/MAX 截断，而是通过动态加车处理超重
SPLIT_THRESHOLD: float = 1.0    # 单车载重上限（超过就拆分）

# 任务时限公式
DEADLINE_PER_PIXEL: float = 0.8 # 每像素所需Tick
SAFE_MARGIN: int = 25           # 安全缓冲Tick

# ===================== 权重配置 =====================
TIME_WEIGHTS = {
    "peak_morning": (420, 540),  # 早高峰7:00-9:00
    "peak_evening": (1020, 1140),# 晚高峰17:00-19:00
    "normal": (0, 1440)
}
TIME_WEIGHT_VALUES = {
    "peak_morning": 4.0,
    "peak_evening": 4.0,
    "normal": 0.8
}

NODE_DEGREE_CATEGORIES = {
    "high": (8, float('inf')),
    "medium": (4, 8),
    "low": (0, 4)
}
NODE_WEIGHT_VALUES = {
    "high": 3.0,
    "medium": 1.5,
    "low": 0.3
}

BASE_TASK_PROB: float = 0.015    # 任务生成基础概率

# ===================== 状态枚举 =====================
class VehicleStatus:
    IDLE = "空闲"
    MOVING = "行驶中"
    CHARGING = "充电中"
    RETURNING = "返回中"
    QUEUING = "排队中"