"""功能 22：一键入口，按顺序串联全部流程。

用法：
    uv run python src/main.py            # 执行全部环节
    uv run python src/main.py --step clean
"""

from __future__ import annotations

import argparse

STEPS = [
    "load",       # 1  读数据
    "quality",    # 2  质检
    "clean",      # 3  清洗落盘
    "profile",    # 4、5 画像与标签
    "matrix",     # 6  评分矩阵
    "similarity", # 7、8 相似度与近邻
    "recommend",  # 9、10、11、12 内容推荐 + 协同过滤 + 兜底 + 合并
    "metrics",    # 15、16 切分与指标
    "charts",     # 13、14 图表
    "db",         # 18、19 建库入库与查询
    "web",        # 20、21 页面（单独启动 uvicorn，不在一键流程内）
]


def main() -> None:
    parser = argparse.ArgumentParser(description="goods-loop 一键流水线")
    parser.add_argument(
        "--step",
        default="all",
        choices=["all", *STEPS],
        help="只执行某一环节，默认执行全部",
    )
    parser.add_argument("--config", default="config.yaml", help="配置文件路径")
    args = parser.parse_args()

    # TODO: 读取配置，按 STEPS 顺序调用各模块入口函数，打印每一步耗时与产物路径
    raise NotImplementedError(f"功能 22：一键流程（step={args.step}），待实现")


if __name__ == "__main__":
    main()
