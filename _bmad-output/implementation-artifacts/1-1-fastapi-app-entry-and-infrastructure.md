# Story 1.1: FastAPI 应用入口与基础设施

Status: done

## Story

As a 开发者（Tristan），
I want 搭建 FastAPI 应用入口，包含依赖注入、后台任务状态管理骨架、DB settings 表和 SQLite WAL 模式，
So that 后续所有 API 端点有统一的应用框架和运行基础。

## Acceptance Criteria

**AC-1: FastAPI 应用启动**
**Given** 现有项目已有 pyproject.toml 和 src/ 目录结构
**When** 执行 `make dev-api`
**Then** FastAPI 应用在 localhost:8000 启动成功，访问 /docs 可看到 OpenAPI 文档页

**AC-2: FastAPI app 实例与 CORS**
**Given** FastAPI 应用已创建
**When** 查看 `src/api/main.py`
**Then** 创建 FastAPI app 实例，配置 CORS（允许 localhost:5173）

**AC-3: 依赖注入**
**Given** FastAPI 应用已创建
**When** 查看 `src/api/deps.py`
**Then** 提供 `get_db_session` 依赖注入函数，供 router 使用

**AC-4: 后台任务状态管理骨架**
**Given** FastAPI 应用已创建
**When** 查看 `src/api/tasks.py`
**Then** 提供后台任务状态管理骨架（内存 dict + get/set 函数）

**AC-5: Settings 表与迁移**
**Given** 现有数据库已有 Alembic 迁移体系
**When** 查看 `src/db/models/setting.py` 和对应迁移
**Then** 创建 settings 表（key VARCHAR PK, value TEXT JSON, category VARCHAR, updated_at DATETIME, description VARCHAR），含 Alembic 迁移

**AC-6: SQLite WAL 模式**
**Given** 现有 `src/db/session.py` 管理数据库连接
**When** 应用启动或首次获取 session 时
**Then** `src/db/session.py` 启用 SQLite WAL 模式（`PRAGMA journal_mode=WAL`）

**AC-7: Setting Pydantic schemas**
**Given** 需要为 settings 提供 API 数据格式定义
**When** 查看 `src/schemas/setting.py`
**Then** 定义 SettingItem、SettingUpdate Pydantic schema

**AC-8: 新增依赖**
**Given** 现有 pyproject.toml 管理依赖
**When** 查看 pyproject.toml
**Then** 新增 fastapi、uvicorn 依赖

**AC-9: Makefile 扩展**
**Given** 现有 Makefile 管理开发命令
**When** 查看 Makefile
**Then** 新增 `dev-api` 命令：`uv run uvicorn src.api.main:app --reload --port 8000`

**AC-10: .gitignore 扩展**
**Given** 现有 .gitignore 管理忽略文件
**When** 查看 .gitignore
**Then** 扩展 web/node_modules、web/dist

**AC-11: CLI 兼容性**
**Given** 现有 CLI 命令正常运行
**When** 完成所有修改后
**Then** 现有 CLI 命令（make fetch-rss, make dedup 等）功能不受影响

## Tasks / Subtasks

### Task 1: 添加 FastAPI 和 uvicorn 依赖 [AC-8] [x]

1.1. 在 `pyproject.toml` 的 `dependencies` 中新增：
  - `"fastapi>=0.115.0"`
  - `"uvicorn[standard]>=0.34.0"`

1.2. 运行 `uv sync` 安装依赖

**测试：** `uv run python -c "import fastapi; import uvicorn; print('OK')"` 成功

### Task 2: 创建 FastAPI 应用入口 [AC-1, AC-2] [x]

2.1. 创建 `src/api/__init__.py`（空文件）

2.2. 创建 `src/api/routers/__init__.py`（空文件）

2.3. 创建 `src/api/main.py`，内容：
  - 导入 FastAPI，创建 app 实例，设置 title="ai-post API"、version="0.1.0"
  - 配置 CORSMiddleware：
    - `allow_origins=["http://localhost:5173"]`
    - `allow_credentials=True`
    - `allow_methods=["*"]`
    - `allow_headers=["*"]`
  - 添加一个健康检查端点 `GET /api/v1/health` 返回 `{"status": "ok"}`
  - 预留 router include 位置（注释）

**测试：**
- 运行 `uv run uvicorn src.api.main:app --port 8000`，访问 `http://localhost:8000/docs` 能看到 OpenAPI 文档
- 访问 `http://localhost:8000/api/v1/health` 返回 `{"status": "ok"}`

### Task 3: 创建依赖注入模块 [AC-3] [x]

3.1. 创建 `src/api/deps.py`，内容：
  - 导入现有 `src/db/session` 中的引擎和 session 工厂
  - 定义 `get_db_session()` 函数作为 FastAPI Depends 使用：
    ```python
    from collections.abc import Generator
    from sqlalchemy.orm import Session
    from src.db.session import _get_session_factory

    def get_db_session() -> Generator[Session, None, None]:
        factory = _get_session_factory()
        session = factory()
        try:
            yield session
        finally:
            session.close()
    ```
  - 定义类型别名 `DbSession = Annotated[Session, Depends(get_db_session)]` 方便 router 使用

**测试：** 编写 `tests/test_api_deps.py`：
- 测试 `get_db_session` 返回有效 Session 并在退出时关闭
- 使用 SQLite 内存数据库

### Task 4: 创建后台任务状态管理骨架 [AC-4] [x]

4.1. 创建 `src/api/tasks.py`，内容：
  ```python
  from datetime import datetime

  # In-memory task status store
  # Structure: {task_id: {"status": "running"|"completed"|"failed", "step": str, "started_at": str, "finished_at": str|None, "result": dict|None, "error": str|None}}
  _task_store: dict[str, dict] = {}

  def generate_task_id(step: str) -> str:
      """Generate a task ID based on step name and timestamp."""

  def get_task_status(task_id: str) -> dict | None:
      """Get status of a specific task."""

  def set_task_status(task_id: str, status: str, result: dict | None = None, error: str | None = None) -> None:
      """Update task status."""

  def is_step_running(step: str) -> tuple[bool, str | None]:
      """Check if a step is currently running. Returns (is_running, task_id)."""

  def get_all_step_statuses() -> dict[str, dict]:
      """Get latest status for all steps."""
  ```

**测试：** 编写 `tests/test_api_tasks.py`：
- 测试 `generate_task_id` 生成唯一 ID
- 测试 `set_task_status` / `get_task_status` 读写正确
- 测试 `is_step_running` 在有 running 任务时返回 True
- 测试 `get_all_step_statuses` 返回所有步骤最新状态

### Task 5: 创建 Setting 数据库模型 [AC-5] [x]

5.1. 创建 `src/db/models/setting.py`：
  ```python
  from datetime import datetime
  from sqlalchemy import DateTime, String, Text, func
  from sqlalchemy.orm import Mapped, mapped_column
  from src.db.models.base import Base

  class Setting(Base):
      __tablename__ = "settings"

      key: Mapped[str] = mapped_column(String(255), primary_key=True)
      value: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON encoded
      category: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
      updated_at: Mapped[datetime] = mapped_column(
          DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
      )
      description: Mapped[str | None] = mapped_column(String(500), nullable=True)
  ```

5.2. 在 `src/db/models/__init__.py` 中添加 Setting 的导入和 `__all__` 导出

5.3. 创建 Alembic 迁移文件 `src/db/migrations/versions/202603120001_add_settings_table.py`：
  - revision ID: `"202603120001"`
  - down_revision: `"202603040004"`（当前最新迁移）
  - 遵循现有迁移文件风格（参照 `202603040004_add_materials_table.py`）
  - 使用 `op.create_table()` 创建 settings 表
  - 使用 `op.create_index()` 为 category 列创建索引
  - downgrade 中 drop_index 和 drop_table

**测试：**
- 运行 `uv run alembic upgrade head` 成功
- 运行 `uv run alembic downgrade -1` 再 `upgrade head` 成功（迁移可逆）

### Task 6: 创建 Setting Pydantic schemas [AC-7] [x]

6.1. 创建 `src/schemas/setting.py`：
  ```python
  from datetime import datetime
  from pydantic import BaseModel

  class SettingItem(BaseModel):
      """Single setting item for API response."""
      key: str
      value: str | None  # JSON encoded string
      category: str
      updated_at: datetime
      description: str | None

  class SettingUpdate(BaseModel):
      """Single setting update for API request."""
      key: str
      value: str  # JSON encoded string
  ```

**测试：** 编写 `tests/test_schemas_setting.py`：
- 测试 SettingItem 序列化/反序列化
- 测试 SettingUpdate 验证

### Task 7: 启用 SQLite WAL 模式 [AC-6] [x]

7.1. 修改 `src/db/session.py`，在 `create_engine_from_settings` 函数中添加 `event.listen` 在连接时执行 `PRAGMA journal_mode=WAL`：
  ```python
  from sqlalchemy import Engine, create_engine, event

  def create_engine_from_settings(settings: Settings) -> Engine:
      engine = create_engine(settings.database_url, future=True)
      # Enable WAL mode for SQLite to support concurrent reads/writes
      if settings.database_url.startswith("sqlite"):
          @event.listens_for(engine, "connect")
          def set_sqlite_wal(dbapi_conn, connection_record):
              cursor = dbapi_conn.cursor()
              cursor.execute("PRAGMA journal_mode=WAL")
              cursor.close()
      return engine
  ```

**测试：** 编写 `tests/test_db_session_wal.py`：
- 创建 SQLite 文件数据库（临时目录）
- 通过 session 执行 `PRAGMA journal_mode` 查询，验证返回 "wal"
- 注意：SQLite 内存数据库不支持 WAL，测试需用文件数据库

### Task 8: 扩展 Makefile [AC-9] [x]

8.1. 在 Makefile 中添加：
  ```makefile
  dev-api:
  	uv run uvicorn src.api.main:app --reload --port 8000
  ```

8.2. 更新 `.PHONY` 行，添加 `dev-api`

**测试：** 运行 `make dev-api`，FastAPI 在 8000 端口启动

### Task 9: 扩展 .gitignore [AC-10] [x]

9.1. 在 `.gitignore` 中添加：
  ```
  # Web Frontend
  web/node_modules/
  web/dist/
  ```

**测试：** `git status` 不显示这些目录（目前还没有 web/ 目录，确认格式正确即可）

### Task 10: CLI 兼容性验证 [AC-11] [x]

10.1. 运行以下命令验证无报错（不需要实际执行完整管道，验证 import 和启动不报错即可）：
  - `uv run python -c "from src.db.session import get_db_session; print('OK')"`
  - `uv run python -c "from src.config.settings import get_settings; print('OK')"`
  - `uv run python -c "from src.db.models import Base, Setting; print('OK')"`
  - 运行 `make lint` 通过

**测试：** 所有现有测试 `make test` 通过

## Dev Notes

### 架构约束（必须遵循）

1. **API 层边界：** `src/api/routers/` 只做 HTTP 参数解析和调用 service，不含业务逻辑。本 Story 只搭骨架，不创建具体 router（除 health check）
2. **Service 层边界：** `src/services/` 封装业务逻辑，接收 db_session 参数，返回 dict 或 Pydantic schema，不返回 SQLAlchemy model。本 Story 不创建 service（后续 Story 开始）
3. **全链路 snake_case：** API JSON 字段用 snake_case，Pydantic schema 字段用 snake_case
4. **Router 不含业务逻辑：** 只做参数解析和调用 service
5. **依赖注入模式：** Router 通过 `Depends(get_db_session)` 获取 session，传给 service

### 现有代码模式分析

**db/session.py 当前实现：**
- 使用 `create_engine` + `sessionmaker` + generator 模式
- `get_db_session()` 是一个 generator，yield session，finally 中 close
- `_get_engine()` 使用 `@lru_cache(maxsize=1)` 缓存引擎实例
- WAL 模式需要通过 SQLAlchemy event listener 在连接级别设置

**Model 定义模式：**
- 继承 `Base`（`DeclarativeBase`）
- 使用 `Mapped[T]` + `mapped_column()` 声明字段（SQLAlchemy 2.0 风格）
- 枚举字段用 `StrEnum` + `SqlEnum(..., native_enum=False)`
- `created_at` / `updated_at` 使用 `DateTime(timezone=True)` + `server_default=func.now()`
- 每个 model 有 `__repr__` 方法
- 模型文件在 `src/db/models/` 下按领域拆分，通过 `__init__.py` 统一导出

**Schema 定义模式：**
- 放在 `src/schemas/` 目录
- 使用 `pydantic.BaseModel`
- 与 SQLAlchemy model 严格分开
- 现有 `src/schemas/source.py` 用于配置验证（FeedsConfigFile），不是 API 响应 schema

**Alembic 迁移模式：**
- 文件命名：`{YYYYMMDD}{序号}_{描述}.py`（如 `202603040004_add_materials_table.py`）
- revision 格式：`"202603040004"`
- 使用 `op.create_table()` / `op.create_index()`
- `render_as_batch=True` 已在 `env.py` 中全局启用
- down_revision 指向前一个迁移

**config/settings.py 模式：**
- 使用 `pydantic_settings.BaseSettings`
- 从 `.env` 加载配置
- `get_settings()` 每次创建新实例（不缓存）

### 技术栈版本要求

- Python >=3.12, <3.13
- FastAPI >=0.115.0
- uvicorn[standard] >=0.34.0
- SQLAlchemy 2.0 风格（已有）
- Alembic（已有，render_as_batch=True）

### 测试标准

- 测试框架：pytest
- 测试数据库：SQLite 内存模式（`sqlite:///:memory:`），WAL 测试除外需用文件
- 测试文件命名：`test_*.py`，函数命名：`test_动词_场景`
- 本 Story 新增测试文件：
  - `tests/test_api_deps.py`
  - `tests/test_api_tasks.py`
  - `tests/test_schemas_setting.py`
  - `tests/test_db_session_wal.py`
- 所有测试通过 `make test` 运行
- 所有代码通过 `make lint` 检查

### Project Structure Notes

本 Story 创建的文件对齐架构文档中的项目结构：

```
src/
├── api/                    # 新增目录
│   ├── __init__.py
│   ├── main.py             # FastAPI app 入口 + CORS
│   ├── deps.py             # 依赖注入：get_db_session
│   ├── tasks.py            # 后台任务状态管理（内存 dict）
│   └── routers/
│       └── __init__.py     # 空，后续 Story 添加具体 router
├── db/
│   ├── session.py          # 修改：添加 WAL 模式
│   ├── models/
│   │   ├── __init__.py     # 修改：导出 Setting
│   │   └── setting.py      # 新增：Settings 表 model
│   └── migrations/
│       └── versions/
│           └── 202603120001_add_settings_table.py  # 新增迁移
├── schemas/
│   └── setting.py          # 新增：SettingItem, SettingUpdate
```

修改的现有文件：
- `pyproject.toml` — 添加 fastapi、uvicorn 依赖
- `Makefile` — 添加 dev-api 命令
- `.gitignore` — 添加 web/ 相关忽略
- `src/db/session.py` — 添加 WAL 模式
- `src/db/models/__init__.py` — 导出 Setting

### References

- Epic 定义：`_bmad-output/planning-artifacts/epics-web.md` — Epic 1 > Story 1.1
- 架构文档：`_bmad-output/planning-artifacts/architecture-web.md` — Decision 1-5、Project Structure、Implementation Patterns
- UX 设计：`_bmad-output/planning-artifacts/ux-design-specification.md` — 与本 Story 无直接 UX 关联（基础设施）
- PRD：`_bmad-output/planning-artifacts/prd.md` — NFR1（CLI 兼容性）、NFR2（无锁冲突）
- 项目上下文：`_bmad-output/project-context.md` — Technology Stack、Python Rules、Framework-Specific Rules、Testing Rules
- 现有代码参考：
  - `src/db/session.py` — session 管理模式
  - `src/db/models/topic.py` — model 定义模式参照
  - `src/db/models/material.py` — model 定义模式参照
  - `src/db/migrations/versions/202603040004_add_materials_table.py` — 迁移文件模式参照
  - `src/schemas/source.py` — schema 定义模式参照
  - `src/config/settings.py` — 配置管理模式

## Dev Agent Record

### Agent Model Used
Claude Opus 4.6

### Debug Log References
N/A

### Completion Notes List
- 所有 10 个 Task 按顺序完成，所有 AC 满足
- 新代码全部通过 ruff lint 检查（无 warning/error）
- 新增 4 个测试文件共 19 个测试，全部通过
- Alembic 迁移可正向执行也可回滚
- WAL 模式通过 event listener 在 SQLite 文件数据库上验证通过
- CLI 兼容性验证通过（session/settings/models 导入正常）
- 完整测试套件中 2 个失败均为 pre-existing（test_llm_provider 和 test_project_structure），与本 story 无关

### Code Review Record (adversarial)

**Reviewer:** Claude Opus 4.6 (adversarial code review)
**Date:** 2026-03-12

**审查结果：PASS（1 个 MEDIUM 问题已修复）**

**修复的问题：**
- MEDIUM: `tests/test_api_deps.py` 中 `test_get_db_session_closes_session_on_exit` 没有实际断言。改为 mock-based 测试，验证 `session.close()` 确实被调用。

**确认通过项：**
- 11 个 AC 全部满足，实际代码与 story 描述一致
- File List 与实际 git 变更匹配
- Setting model 遵循现有 model 模式（Mapped[T] + mapped_column + __repr__）
- 迁移文件风格与现有一致，upgrade/downgrade 对称
- Pydantic schema 字段 snake_case
- WAL 模式仅对 sqlite 启用
- 依赖注入模式正确（generator yield + finally close）
- 后台任务骨架函数签名合理
- Router 不含业务逻辑（仅 health check）
- CORS 配置正确
- 19 个测试全部有实际断言
- ruff lint 全部通过
- 完整测试套件 427 passed（2 个 pre-existing 失败与本 story 无关）

### File List

**新增文件：**
- `src/api/__init__.py`
- `src/api/main.py` — FastAPI app 入口 + CORS + health check
- `src/api/deps.py` — 依赖注入 get_db_session + DbSession 类型别名
- `src/api/tasks.py` — 后台任务状态管理骨架（内存 dict）
- `src/api/routers/__init__.py`
- `src/db/models/setting.py` — Setting 数据库模型
- `src/db/migrations/versions/202603120001_add_settings_table.py` — settings 表迁移
- `src/schemas/setting.py` — SettingItem, SettingUpdate Pydantic schemas
- `tests/test_api_deps.py` — 2 tests
- `tests/test_api_tasks.py` — 11 tests
- `tests/test_schemas_setting.py` — 5 tests
- `tests/test_db_session_wal.py` — 1 test

**修改文件：**
- `pyproject.toml` — 添加 fastapi, uvicorn 依赖
- `Makefile` — 添加 dev-api 命令
- `.gitignore` — 添加 web/node_modules/, web/dist/
- `src/db/session.py` — 添加 SQLite WAL 模式 event listener
- `src/db/models/__init__.py` — 导出 Setting
