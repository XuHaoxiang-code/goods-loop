# Agent 指南



## 后端开发命令（使用 `uv`）

```bash


# 安装依赖（含开发依赖）
uv sync --group dev

# 添加依赖
uv add <package>

# 添加开发依赖
uv add --dev <package>

# 运行开发服务器（需先配置 .env）
uv run uvicorn main:app --reload --host 0.0.0.0 --port 8888

# 代码检查
uv run ruff check app/

# 代码格式化
uv run ruff format app/

# 运行测试
uv run pytest

# 激活虚拟环境
source .venv/bin/activate
```

> **注意**：后端要求 Python 3.11 到 3.14 之间，推荐使用 `.python-version` 中指定的版本。



## 约定式提交

1. 采用Git“约定式提交”将本次操作涉及的所有文件全部提交到本地仓库
2. 提交时使用的描述信息(注释)必须使用汉字，不要使用英文，格式举例如下：

```
feat(task_manager): 新增训练任务中断恢复与checkpoint清理逻辑

- 新增 _recover_interrupted_tasks() 方法，启动时自动处理因进程重启中断的任务

	- 有 checkpoint 的 running/paused 任务标记为 paused 等待手动恢复

	- 无 checkpoint 的 running 任务标记为 failed

- 新增 _clean_resume_checkpoint() 方法，任务完成/删除时清理恢复用 checkpoint

- 修改训练启动逻辑，存在 checkpoint 时自动加载续训

- 修改 delete_task 流程，删除时附带清理 checkpoint
```

3. 不要一次性提交所有文件，要分类或分模块或者按功能作用来分类提交
4. 提交时仅仅提交当前分支即可，不要涉及其它分支，如果涉及其它分支但你不确定如何处理，可以问我，经我确定后再提交