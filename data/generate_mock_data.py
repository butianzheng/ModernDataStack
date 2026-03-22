"""生成模拟测试数据"""
import os
import random
import pandas as pd
from datetime import datetime, timedelta

random.seed(42)

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)))


def generate_orders(n=200):
    """生成模拟订单数据"""
    base_date = datetime(2025, 1, 1)
    statuses = ["OPEN", "IN_PROGRESS", "COMPLETED", "CANCELLED"]
    rows = []
    for i in range(1, n + 1):
        order_date = base_date + timedelta(days=random.randint(0, 365))
        update_time = order_date + timedelta(days=random.randint(0, 30))
        rows.append({
            "ORDER_ID": f"ORD-{i:05d}",
            "CUSTOMER_ID": f"CUST-{random.randint(1, 50):04d}",
            "ORDER_DATE": order_date.strftime("%Y-%m-%d"),
            "AMOUNT": round(random.uniform(1000, 100000), 2),
            "STATUS": random.choice(statuses),
            "UPDATE_TIME": update_time.strftime("%Y-%m-%d %H:%M:%S"),
        })
    df = pd.DataFrame(rows)
    path = os.path.join(DATA_DIR, "mock_orders.csv")
    df.to_csv(path, index=False)
    print(f"生成 {len(df)} 条 orders -> {path}")
    return df


def generate_process(order_ids, n_per_order=3):
    """生成模拟工序数据，引用 orders 的 ORDER_ID"""
    steps = ["CUTTING", "WELDING", "ASSEMBLY", "PAINTING", "INSPECTION", "PACKING"]
    rows = []
    pid = 1
    for oid in order_ids:
        num_steps = random.randint(2, min(n_per_order, len(steps)))
        selected_steps = random.sample(steps, num_steps)
        base_time = datetime(2025, 1, 1) + timedelta(days=random.randint(0, 365))
        for step in selected_steps:
            start = base_time + timedelta(hours=random.randint(0, 48))
            end = start + timedelta(hours=random.randint(1, 24))
            status = random.choice(["PENDING", "RUNNING", "DONE", "FAILED"])
            rows.append({
                "PROCESS_ID": f"PRC-{pid:06d}",
                "ORDER_ID": oid,
                "STEP_NAME": step,
                "START_TIME": start.strftime("%Y-%m-%d %H:%M:%S"),
                "END_TIME": end.strftime("%Y-%m-%d %H:%M:%S"),
                "STATUS": status,
            })
            pid += 1
    df = pd.DataFrame(rows)
    path = os.path.join(DATA_DIR, "mock_process.csv")
    df.to_csv(path, index=False)
    print(f"生成 {len(df)} 条 process -> {path}")
    return df


def generate_materials(n=100):
    """生成模拟物料数据"""
    names = ["钢板", "铝材", "铜管", "螺栓", "轴承", "密封圈", "电机", "传感器",
             "控制器", "液压缸", "齿轮", "弹簧", "焊丝", "涂料", "润滑油"]
    units = ["KG", "PCS", "M", "L", "SET"]
    warehouses = ["WH-A", "WH-B", "WH-C"]
    rows = []
    for i in range(1, n + 1):
        update_time = datetime(2025, 1, 1) + timedelta(days=random.randint(0, 365))
        rows.append({
            "MATERIAL_ID": f"MAT-{i:04d}",
            "MATERIAL_NAME": random.choice(names),
            "QUANTITY": random.randint(10, 5000),
            "UNIT": random.choice(units),
            "WAREHOUSE": random.choice(warehouses),
            "UPDATE_TIME": update_time.strftime("%Y-%m-%d %H:%M:%S"),
        })
    df = pd.DataFrame(rows)
    path = os.path.join(DATA_DIR, "mock_materials.csv")
    df.to_csv(path, index=False)
    print(f"生成 {len(df)} 条 materials -> {path}")
    return df


def generate_capacity_plan(n=50):
    """生成模拟产能计划数据（Excel）"""
    lines = ["LINE-A", "LINE-B", "LINE-C", "LINE-D"]
    products = ["产品X", "产品Y", "产品Z", "产品W"]
    rows = []
    for i in range(1, n + 1):
        plan_date = datetime(2025, 1, 1) + timedelta(days=random.randint(0, 365))
        planned = random.randint(50, 500)
        actual = max(0, planned + random.randint(-50, 30))
        rows.append({
            "PLAN_ID": f"PLN-{i:04d}",
            "LINE_NAME": random.choice(lines),
            "PRODUCT": random.choice(products),
            "PLANNED_QTY": planned,
            "ACTUAL_QTY": actual,
            "PLAN_DATE": plan_date.strftime("%Y-%m-%d"),
        })
    df = pd.DataFrame(rows)
    path = os.path.join(DATA_DIR, "capacity_plan.xlsx")
    df.to_excel(path, index=False, sheet_name="Sheet1")
    print(f"生成 {len(df)} 条 capacity_plan -> {path}")
    return df


if __name__ == "__main__":
    orders_df = generate_orders()
    generate_process(orders_df["ORDER_ID"].tolist())
    generate_materials()
    generate_capacity_plan()
    print("模拟数据生成完成")
