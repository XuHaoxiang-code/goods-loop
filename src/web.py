"""功能 20、21：Web 展示，两个页面。

- 功能 20：/mine?user_id=...  上半评分记录，下半 Top-10 推荐（含理由）
- 功能 21：/item?item_id=...  物品信息、标签、均分、评分人数、相似 6 件物品

启动方式由功能 22 的 src/main.py 负责，默认监听 127.0.0.1:8000。
"""

from __future__ import annotations

from fastapi import FastAPI


def create_app(cfg: dict) -> FastAPI:
    """创建 FastAPI 应用：挂载 /static 静态目录，注册 /mine、/item 两个页面路由。"""
    raise NotImplementedError("功能 20、21：两个页面，待实现")
