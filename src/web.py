"""功能 20、21：Web 展示，两个页面。

- 功能 20：/mine?user_id=...  我的推荐（templates/mine.html）
- 功能 21：/item?item_id=...  商品详情与相似商品（templates/item.html）
"""

from __future__ import annotations

from fastapi import FastAPI

app = FastAPI(title="goods-loop")


def create_app(cfg: dict) -> FastAPI:
    """挂载静态目录、注册两个页面路由，启动：uv run uvicorn web:app --reload --port 8888。"""
    raise NotImplementedError("功能 20、21：Web 页面，待实现")
