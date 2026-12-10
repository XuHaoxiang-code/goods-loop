"""功能 22：一键入口，从原始数据一路跑到网页。

用法：
    uv run python src/main.py

执行顺序（先切分、后训练，避免数据泄漏）：
    1 读数据 → 2 质检 → 3 清洗 → 15 切分
    → 4、5 画像 → 6 评分矩阵 → 7、8 相似度
    → 9 内容推荐 / 10 协同过滤 / 11 兜底 → 12 合并与理由
    → 16 指标 → 17 对比结论 → 13、14 图表 → 18、19 入库
    → 20、21 起服务（http://127.0.0.1:8000）
"""

from __future__ import annotations

import argparse


def main() -> None:
    parser = argparse.ArgumentParser(description="校园好物循环智能推荐系统：一键启动")
    parser.add_argument("--config", default="config.yaml", help="配置文件路径")
    args = parser.parse_args()

    # TODO: 读取配置后按上述顺序调用各模块，最后 uvicorn.run(app, host, port)
    raise NotImplementedError(f"功能 22：一键流程（config={args.config}），待实现")


if __name__ == "__main__":
    main()
