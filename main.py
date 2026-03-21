import matplotlib.pyplot as plt
import config
from ev_core import EVWorld

# 解决中文显示
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'WenQuanYi Micro Hei']
plt.rcParams['axes.unicode_minus'] = False


# ===================== 可视化模块 =====================
def draw_world(world: EVWorld):
    """可视化渲染"""
    plt.clf()
    plt.title(f"新能源物流调度系统 | Tick {world.global_tick} | 总得分 {world.total_score:.0f}")
    plt.xlim(0, config.CANVAS_WIDTH)
    plt.ylim(0, config.CANVAS_HEIGHT)

    # 绘制路网
    for u in world.network.adj_list:
        x1, y1 = world.network.node_positions[u]
        for v in world.network.adj_list[u]:
            x2, y2 = world.network.node_positions[v]
            plt.plot([x1, x2], [y1, y2], c='lightgray', lw=1)

    # 绘制节点
    task_nodes = {t.target_node_id for t in world.task_manager.tasks.values() if t.status != "已完成"}
    for nid, (x, y) in world.network.node_positions.items():
        node_type = world.network.get_node_type(nid)
        degree = world.network.get_node_degree(nid)

        if node_type == "warehouse":
            plt.scatter(x, y, c='crimson', s=700, marker='^', zorder=5, label="仓库")
            plt.text(x, y, "仓", c='white', fontsize=12, ha='center', va='center', weight='bold')

        elif node_type == "charge":
            queue_len = len(world.charge_stations.get(nid, []))
            plt.scatter(x, y, c='gold', s=300, zorder=4, label="充电站" if nid % 5 == 0 else "")
            plt.text(x, y, f"CS\n排队{queue_len}", fontsize=8, ha='center', va='center')

        else:
            # 普通节点（按任务状态上色）
            if nid in task_nodes:
                task = next(
                    t for t in world.task_manager.tasks.values() if t.target_node_id == nid and t.status != "已完成")
                color = 'red' if task.status == "超时" else 'darkorange'
            else:
                color = 'limegreen'

            # 节点度分类
            if degree >= 8:
                cat = "高"
            elif degree >= 4:
                cat = "中"
            else:
                cat = "低"

            plt.scatter(x, y, c=color, s=220, zorder=3, label="普通节点" if nid == 1 else "")
            plt.text(x, y, f"{nid}\n{cat}", fontsize=9, ha='center', va='center', weight='bold')

    # 绘制车辆
    for vehicle in world.get_all_vehicles():
        if vehicle.is_visible:  # 直接判断即可，不需要 hasattr
            x, y = world.network.node_positions[vehicle.current_node_id]
            plt.scatter(x, y, c='blue', s=300, marker='s', zorder=6, label="车辆" if vehicle.vehicle_id == 1 else "")
            plt.text(x, y, f"{vehicle.vehicle_id}\n{vehicle.status[:2]}",
                     fontsize=8, ha='center', va='center', color='white', weight='bold')

    plt.legend(loc="upper right", fontsize=9)
    plt.pause(0.1)


# ===================== 接口调用示例 =====================
def api_demo(world: EVWorld):
    """封装接口调用示例（供组员参考）"""
    print("\n=== 接口调用示例 ===")

    # 1. 获取所有车辆
    vehicles = world.get_all_vehicles()
    print(f"当前车辆数：{len(vehicles)}")

    # 2. 获取所有任务
    tasks = world.get_all_tasks()
    print(f"当前任务数：{len(tasks)}")

    # 3. 分配任务示例（给1号车分配第一个待分配任务）
    available_tasks = world.task_manager.get_available_tasks()
    if available_tasks and vehicles:
        task_id = available_tasks[0].task_id
        vehicle_id = vehicles[0].vehicle_id
        success = world.assign_task_to_vehicle(vehicle_id, task_id)
        print(f"分配任务{task_id}给车辆{vehicle_id}：{'成功' if success else '失败'}")

    # 4. 车辆公式调用示例
    if vehicles:
        vehicle = vehicles[0]
        # 计算行驶耗时
        travel_time = vehicle.calc_travel_time(100)
        # 计算耗电量
        consume = vehicle.calc_battery_consume(100, 1.0)
        print(f"车辆{vehicle.vehicle_id}：100像素耗时{travel_time}Tick，耗电{consume:.2f}")


# ===================== 主程序 =====================
if __name__ == "__main__":
    # 初始化世界
    world = EVWorld()
    world.create_world(scale="medium")

    # 初始化可视化
    plt.ion()
    plt.figure(figsize=(8, 6))

    # 运行仿真
    try:
        tick_counter = 0
        while world.step():
            draw_world(world)
            # 每100Tick打印一次接口示例
            if tick_counter % 100 == 0:
                api_demo(world)
            tick_counter += 1
    except KeyboardInterrupt:
        print("\n仿真被手动终止")
    finally:
        plt.ioff()
        plt.show()

        # 最终统计
        print("\n=== 仿真结束统计 ===")
        print(f"总模拟Tick：{world.global_tick}")
        print(f"总任务数：{len(world.get_all_tasks())}")
        print(f"总得分：{world.total_score:.2f}")
        print(f"完成任务数：{len([t for t in world.get_all_tasks() if t.status == '已完成'])}")
        print(f"超时任务数：{len([t for t in world.get_all_tasks() if t.status == '超时'])}")