"""独立 Job: 加载 capacity_plan 数据"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from ingestion.jobs.run_all_sources import run_source_by_name

if __name__ == "__main__":
    r = run_source_by_name("capacity_plan")
    print(f"capacity_plan: {r['status']}" + (f" ({r['rows']} 行)" if r['status'] == 'success' else f" ({r['error']})"))
