# ===================== 全局时间配置 =====================
GLOBAL_TICK: int = 0
MAX_TICK: int = 1440

# ===================== 任务属性 =====================
TASK_ID_COUNTER: int = 0
WEIGHT_MEAN: float = 40.0
WEIGHT_STD: float = 20.0

# 新增变量：货物重量单位与截断范围
WEIGHT_UNIT: str = "kg"
WEIGHT_MIN: float = 10.0
WEIGHT_MAX: float = 150.0

# ===================== 权重配置 =====================
TIME_WEIGHT_VALUES = {
    "low": 0.25,
    "peak": 3.5,
    "cooldown": 1.2,
}

NODE_DEGREE_CATEGORIES = {
    "high": (8, float("inf")),
    "medium": (4, 8),
    "low": (0, 4),
}

NODE_WEIGHT_VALUES = {
    "high": 3.0,
    "medium": 1.5,
    "low": 0.3,
}

BASE_TASK_PROB: float = 0.08

# 新增变量：任务涌现阶段。比例之和应为 1.0。
TASK_TIME_PHASES = {
    "low": (0.0, 0.2),
    "peak": (0.2, 0.6),
    "cooldown": (0.6, 1.0),
}

# 新增变量：单个 Tick 内最多生成的任务数，避免高峰期无限爆发。
MAX_TASKS_PER_TICK: int = 4
