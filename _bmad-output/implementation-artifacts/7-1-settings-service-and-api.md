# Story 7.1: Settings Service 与配置 API

Status: done

## Story

As a 开发者（Tristan），
I want 提供运行时配置读写的 service 和 API，
So that 前端可以查看和修改系统配置。

## Acceptance Criteria

**AC-1: Settings Service — 读取配置**
**Given** Story 1.1 已创建 DB settings 表（key VARCHAR PK, value TEXT JSON, category VARCHAR, updated_at DATETIME, description VARCHAR）
**When** 调用 `get_settings(db_session, category)`
**Then** 按 category 返回该分类下所有配置项列表

**AC-2: Settings Service — 批量更新配置**
**Given** Settings 表中已有配置项
**When** 调用 `update_settings(db_session, updates)`
**Then** 批量更新配置项，value 为空（None 或空字符串）的项跳过不覆盖，更新后 updated_at 时间戳自动刷新

**AC-3: GET /api/v1/settings — api_keys 脱敏**
**Given** Settings 表中有 category="api_keys" 的配置项
**When** 请求 `GET /api/v1/settings?category=api_keys`
**Then** 返回的 value 做脱敏处理（如 `sk-****abcd`，保留前缀和末 4 位），其他 category 返回原始值

**AC-4: PUT /api/v1/settings — 批量写入**
**Given** Settings API 已就绪
**When** 请求 `PUT /api/v1/settings`，body 为 `[{key, value}, ...]`
**Then** 批量更新对应配置项，空值跳过不覆盖，返回更新后的配置列表

**AC-5: Settings Router 注册**
**Given** FastAPI 应用已有 router 注册机制（`src/api/main.py`）
**When** 查看 `src/api/main.py`
**Then** 已注册 settings router，`GET/PUT /api/v1/settings` 可访问

**AC-6: 初始化默认配置数据**
**Given** 应用首次部署或数据库重建
**When** 执行 seed 脚本或 Alembic 数据迁移
**Then** settings 表预置默认配置项：llm 类别（default_model、fallback_chain）、pricing 类别（各模型价格参数）、api_keys 类别（占位项）

**AC-7: Settings Pydantic Schema 扩展**
**Given** Story 1.1 已创建 SettingItem、SettingUpdate schema
**When** 查看 `src/schemas/setting.py`
**Then** 新增 `SettingsResponse` schema（包含 data: list[SettingItem]），确保 API 响应格式与其他 router 一致

## Tasks / Subtasks

### Task 1: 扩展 Setting Pydantic Schema [AC-7]

1.1. 修改 `src/schemas/setting.py`，新增：
  ```python
  class SettingsResponse(BaseModel):
      """Settings list API response."""
      data: list[SettingItem]
  ```

1.2. 现有 `SettingItem` 和 `SettingUpdate` 保持不变

**测试：** `tests/test_schemas_setting.py` 中新增测试验证 SettingsResponse 序列化

### Task 2: 创建 Settings Service [AC-1, AC-2, AC-3]

2.1. 创建 `src/services/settings_service.py`，内容：
  ```python
  import json
  import re

  from sqlalchemy import select
  from sqlalchemy.orm import Session

  from src.db.models.setting import Setting
  from src.schemas.setting import SettingItem, SettingsResponse


  def get_settings(db: Session, category: str | None = None) -> SettingsResponse:
      """Get settings, optionally filtered by category.

      For api_keys category, values are masked for security.

      Args:
          db: SQLAlchemy session.
          category: Optional category filter (llm, pricing, api_keys).

      Returns:
          SettingsResponse with settings list.
      """
      stmt = select(Setting).order_by(Setting.key.asc())
      if category:
          stmt = stmt.where(Setting.category == category)
      settings = db.scalars(stmt).all()

      items = [_setting_to_item(s, mask=(category == "api_keys" or s.category == "api_keys")) for s in settings]
      return SettingsResponse(data=items)


  def update_settings(db: Session, updates: list[dict]) -> SettingsResponse:
      """Batch update settings. Skip items with empty values.

      Args:
          db: SQLAlchemy session.
          updates: List of {key, value} dicts.

      Returns:
          SettingsResponse with updated settings for affected categories.
      """
      updated_categories: set[str] = set()
      for item in updates:
          key = item.get("key", "")
          value = item.get("value")
          # Skip empty values
          if not value and value != 0 and value is not False:
              continue
          setting = db.get(Setting, key)
          if setting is None:
              continue
          setting.value = value if isinstance(value, str) else json.dumps(value)
          updated_categories.add(setting.category)

      db.commit()

      # Return all updated settings grouped by affected categories
      stmt = select(Setting).order_by(Setting.key.asc())
      if updated_categories:
          stmt = stmt.where(Setting.category.in_(updated_categories))
      settings = db.scalars(stmt).all()
      items = [_setting_to_item(s, mask=(s.category == "api_keys")) for s in settings]
      return SettingsResponse(data=items)


  def _setting_to_item(setting: Setting, *, mask: bool = False) -> SettingItem:
      """Convert a Setting ORM object to SettingItem schema.

      Args:
          setting: Setting ORM object.
          mask: Whether to mask the value (for api_keys).
      """
      value = setting.value
      if mask and value:
          value = _mask_api_key(value)
      return SettingItem(
          key=setting.key,
          value=value,
          category=setting.category,
          updated_at=setting.updated_at,
          description=setting.description,
      )


  def _mask_api_key(value: str) -> str:
      """Mask an API key value, keeping prefix and last 4 chars.

      Handles JSON-encoded strings (strips quotes) and plain strings.
      Examples:
          "sk-proj-abc123xyz" -> "sk-proj-****xyz"
          '"sk-abc123xyz"'   -> '"sk-****xyz"'
      """
      # Try to parse as JSON string first
      try:
          parsed = json.loads(value)
          if isinstance(parsed, str):
              masked = _mask_plain_key(parsed)
              return json.dumps(masked)
      except (json.JSONDecodeError, TypeError):
          pass
      return _mask_plain_key(value)


  def _mask_plain_key(key: str) -> str:
      """Mask a plain API key string."""
      if len(key) <= 8:
          return "****" + key[-4:] if len(key) >= 4 else "****"
      # Find prefix (e.g., "sk-", "sk-proj-")
      prefix_match = re.match(r"^([a-zA-Z]+-(?:[a-zA-Z]+-)?)", key)
      if prefix_match:
          prefix = prefix_match.group(1)
          suffix = key[-4:]
          return f"{prefix}****{suffix}"
      # No recognizable prefix: show first 4 and last 4
      return key[:4] + "****" + key[-4:]
  ```

**测试：** 编写 `tests/test_settings_service.py`：
- 测试 `get_settings` 不带 category 返回全部
- 测试 `get_settings` 带 category 过滤返回
- 测试 `get_settings` category="api_keys" 时 value 被脱敏
- 测试 `update_settings` 正常更新
- 测试 `update_settings` 空值跳过
- 测试 `update_settings` key 不存在时跳过
- 测试 `_mask_api_key` 各种格式脱敏正确
- 测试 `_mask_plain_key` 短 key 和长 key

### Task 3: 创建 Settings Router [AC-4, AC-5]

3.1. 创建 `src/api/routers/settings.py`：
  ```python
  from fastapi import APIRouter

  from src.api.deps import DbSession
  from src.schemas.setting import SettingUpdate, SettingsResponse
  from src.services.settings_service import get_settings, update_settings

  router = APIRouter(prefix="/api/v1/settings", tags=["settings"])


  @router.get("", response_model=SettingsResponse)
  def get_all_settings(db: DbSession, category: str | None = None) -> SettingsResponse:
      """Get settings, optionally filtered by category.

      Category values: llm, pricing, api_keys.
      API keys are automatically masked in the response.
      """
      return get_settings(db, category=category)


  @router.put("", response_model=SettingsResponse)
  def update_all_settings(db: DbSession, updates: list[SettingUpdate]) -> SettingsResponse:
      """Batch update settings. Empty values are skipped."""
      return update_settings(db, [u.model_dump() for u in updates])
  ```

3.2. 修改 `src/api/main.py`，添加 settings router 导入和注册：
  ```python
  from src.api.routers.settings import router as settings_router
  # ...
  app.include_router(settings_router)
  ```

**测试：** 编写 `tests/test_api_settings.py`：
- 使用 FastAPI TestClient
- 测试 `GET /api/v1/settings` 返回所有配置
- 测试 `GET /api/v1/settings?category=llm` 过滤
- 测试 `GET /api/v1/settings?category=api_keys` 脱敏
- 测试 `PUT /api/v1/settings` 正常更新
- 测试 `PUT /api/v1/settings` 空值跳过

### Task 4: 创建默认配置数据 Seed 脚本 [AC-6]

4.1. 创建 `src/db/seed_settings.py`，定义默认配置项列表并提供 `seed_default_settings(db_session)` 函数：
  ```python
  import json

  from sqlalchemy.orm import Session

  from src.db.models.setting import Setting

  DEFAULT_SETTINGS = [
      # LLM configuration
      {
          "key": "llm.default_model",
          "value": json.dumps("MiniMax-M2.5"),
          "category": "llm",
          "description": "Default LLM model for all operations",
      },
      {
          "key": "llm.fallback_chain",
          "value": json.dumps(["minimax", "openai", "claude"]),
          "category": "llm",
          "description": "LLM provider fallback order",
      },
      # Pricing configuration
      {
          "key": "pricing.MiniMax-M2.5",
          "value": json.dumps({"input": 0.30, "output": 1.10}),
          "category": "pricing",
          "description": "MiniMax M2.5 pricing (USD per 1M tokens)",
      },
      {
          "key": "pricing.gpt-4o-mini",
          "value": json.dumps({"input": 0.15, "output": 0.60}),
          "category": "pricing",
          "description": "GPT-4o-mini pricing (USD per 1M tokens)",
      },
      {
          "key": "pricing.claude-opus-4.6",
          "value": json.dumps({"input": 5.00, "output": 25.00}),
          "category": "pricing",
          "description": "Claude Opus 4.6 pricing (USD per 1M tokens)",
      },
      # API Keys (placeholder)
      {
          "key": "api_keys.minimax",
          "value": json.dumps(""),
          "category": "api_keys",
          "description": "MiniMax API key",
      },
      {
          "key": "api_keys.openai",
          "value": json.dumps(""),
          "category": "api_keys",
          "description": "OpenAI API key",
      },
      {
          "key": "api_keys.anthropic",
          "value": json.dumps(""),
          "category": "api_keys",
          "description": "Anthropic API key",
      },
  ]


  def seed_default_settings(db: Session) -> int:
      """Insert default settings if they don't exist.

      Returns the number of settings inserted.
      """
      inserted = 0
      for item in DEFAULT_SETTINGS:
          existing = db.get(Setting, item["key"])
          if existing is None:
              db.add(Setting(**item))
              inserted += 1
      db.commit()
      return inserted
  ```

4.2. 创建 Alembic 数据迁移文件 `src/db/migrations/versions/202603120002_seed_default_settings.py`：
  - revision ID: `"202603120002"`
  - down_revision: `"202603120001"`
  - 在 upgrade 中调用 `op.bulk_insert()` 插入默认配置数据
  - 在 downgrade 中用 `op.execute()` 删除这些 key 的记录
  - 注意：使用 `sa.table()` + `op.bulk_insert()` 模式，不 import ORM model（Alembic 迁移不应依赖 ORM model）

  ```python
  """Seed default settings data.

  Revision ID: 202603120002
  Revises: 202603120001
  """

  import json

  import sqlalchemy as sa
  from alembic import op

  revision = "202603120002"
  down_revision = "202603120001"
  branch_labels = None
  depends_on = None

  settings_table = sa.table(
      "settings",
      sa.column("key", sa.String),
      sa.column("value", sa.Text),
      sa.column("category", sa.String),
      sa.column("description", sa.String),
  )

  DEFAULT_KEYS = [
      "llm.default_model",
      "llm.fallback_chain",
      "pricing.MiniMax-M2.5",
      "pricing.gpt-4o-mini",
      "pricing.claude-opus-4.6",
      "api_keys.minimax",
      "api_keys.openai",
      "api_keys.anthropic",
  ]

  DEFAULT_ROWS = [
      {"key": "llm.default_model", "value": json.dumps("MiniMax-M2.5"), "category": "llm", "description": "Default LLM model for all operations"},
      {"key": "llm.fallback_chain", "value": json.dumps(["minimax", "openai", "claude"]), "category": "llm", "description": "LLM provider fallback order"},
      {"key": "pricing.MiniMax-M2.5", "value": json.dumps({"input": 0.30, "output": 1.10}), "category": "pricing", "description": "MiniMax M2.5 pricing (USD per 1M tokens)"},
      {"key": "pricing.gpt-4o-mini", "value": json.dumps({"input": 0.15, "output": 0.60}), "category": "pricing", "description": "GPT-4o-mini pricing (USD per 1M tokens)"},
      {"key": "pricing.claude-opus-4.6", "value": json.dumps({"input": 5.00, "output": 25.00}), "category": "pricing", "description": "Claude Opus 4.6 pricing (USD per 1M tokens)"},
      {"key": "api_keys.minimax", "value": json.dumps(""), "category": "api_keys", "description": "MiniMax API key"},
      {"key": "api_keys.openai", "value": json.dumps(""), "category": "api_keys", "description": "OpenAI API key"},
      {"key": "api_keys.anthropic", "value": json.dumps(""), "category": "api_keys", "description": "Anthropic API key"},
  ]


  def upgrade() -> None:
      op.bulk_insert(settings_table, DEFAULT_ROWS)


  def downgrade() -> None:
      op.execute(
          settings_table.delete().where(settings_table.c.key.in_(DEFAULT_KEYS))
      )
  ```

**测试：**
- 运行 `uv run alembic upgrade head` 成功
- 运行 `uv run alembic downgrade -1` 再 `upgrade head` 成功（迁移可逆）
- 运行 `tests/test_seed_settings.py` 验证 seed 函数幂等性（多次调用不重复插入）

### Task 5: Router 注册与集成测试 [AC-5]

5.1. 修改 `src/api/main.py`，添加 settings router 导入和注册

5.2. 集成验证：
- 启动 `make dev-api`
- 访问 `GET /api/v1/settings` 返回所有默认配置
- 访问 `GET /api/v1/settings?category=llm` 返回 llm 类别
- 访问 `GET /api/v1/settings?category=api_keys` 返回脱敏值
- 发送 `PUT /api/v1/settings` 更新配置，验证成功

**测试：** 运行全量 `make test` 通过，`make lint` 通过

## Dev Notes

### 架构约束（必须遵循）

1. **Router 不含业务逻辑：** `src/api/routers/settings.py` 只做 HTTP 参数解析和调用 service
2. **Service 函数不返回 SQLAlchemy model：** 转为 Pydantic schema（SettingsResponse）
3. **全链路 snake_case：** API JSON 字段用 snake_case
4. **依赖注入模式：** Router 通过 `DbSession`（`Annotated[Session, Depends(get_db_session)]`）获取 session，传给 service

### 现有代码模式分析

**Setting Model（已存在 `src/db/models/setting.py`）：**
- key: VARCHAR(255) PK
- value: TEXT (JSON encoded)
- category: VARCHAR(50), indexed
- updated_at: DateTime(timezone=True), server_default + onupdate
- description: VARCHAR(500), nullable

**Setting Schema（已存在 `src/schemas/setting.py`）：**
- `SettingItem`: key, value, category, updated_at, description
- `SettingUpdate`: key, value

**Router 模式参照（`src/api/routers/sources.py`）：**
- `APIRouter(prefix="/api/v1/settings", tags=["settings"])`
- 使用 `DbSession` 类型别名注入 session
- 直接调用 service 函数并返回

**Service 模式参照（`src/services/source_service.py`）：**
- 接收 `db: Session` 参数
- 使用 `select()` 查询（SQLAlchemy 2.0 风格）
- 内部 `_xxx_to_item()` 函数将 ORM 对象转为 Pydantic schema
- 返回 Response schema（包含 data 字段）

**配置层关系（`src/config/settings.py`）：**
- 现有 `Settings(BaseSettings)` 从 `.env` 加载启动配置
- DB settings 表存储运行时可修改配置
- 两者互补：.env 负责启动必需项（DATABASE_URL、API Key），DB 负责运行时调整项（默认模型、价格参数）
- 本 Story 的默认数据与 `src/config/settings.py` 中的默认值对齐（llm_fallback_chain、llm_pricing）

### 脱敏规则详细说明

API Key 脱敏逻辑：
- 有前缀（如 `sk-`、`sk-proj-`）：保留前缀 + `****` + 末 4 位，如 `sk-proj-****abcd`
- 无前缀：首 4 位 + `****` + 末 4 位，如 `mini****xyz9`
- 短 key（<=8 位）：`****` + 末 4 位
- value 为 JSON 字符串时先解析再脱敏再重新 JSON 编码
- 空字符串不脱敏，直接返回

### Seed 数据与 .env 的关系

- DB settings 表的默认数据来自 Alembic 数据迁移（`202603120002`），确保部署即可用
- `src/db/seed_settings.py` 提供编程接口，用于测试或手动重置
- seed 函数是幂等的：已存在的 key 不覆盖
- 默认值与 `src/config/settings.py` 中的 `llm_pricing`、`llm_fallback_chain` 对齐

### 技术栈版本要求

- Python >=3.12, <3.13
- FastAPI >=0.115.0
- SQLAlchemy 2.0 风格（select() 查询）
- Alembic（render_as_batch=True）
- pytest 测试框架

### 测试标准

- 测试框架：pytest
- 测试数据库：SQLite 内存模式（`sqlite:///:memory:`）
- 测试文件命名：`test_*.py`，函数命名：`test_动词_场景`
- 本 Story 新增测试文件：
  - `tests/test_settings_service.py` — service 层测试（脱敏、更新、空值跳过）
  - `tests/test_api_settings.py` — router 集成测试（FastAPI TestClient）
  - `tests/test_seed_settings.py` — seed 幂等性测试
- 所有测试通过 `make test` 运行
- 所有代码通过 `make lint` 检查

### Project Structure Notes

本 Story 创建的文件对齐架构文档中的项目结构：

```
src/
├── api/
│   ├── main.py                # 修改：注册 settings router
│   └── routers/
│       └── settings.py        # 新增：GET/PUT /api/v1/settings
├── services/
│   └── settings_service.py    # 新增：get_settings(), update_settings()
├── schemas/
│   └── setting.py             # 修改：新增 SettingsResponse
├── db/
│   ├── seed_settings.py       # 新增：默认配置 seed 函数
│   └── migrations/
│       └── versions/
│           └── 202603120002_seed_default_settings.py  # 新增：数据迁移
```

### References

- Epic 定义：`_bmad-output/planning-artifacts/epics-web.md` — Epic 7 > Story 7.1
- 架构文档：`_bmad-output/planning-artifacts/architecture-web.md` — Decision 4（运行时配置管理）、Decision 5（项目结构）
- Story 1-1 参考：`_bmad-output/implementation-artifacts/1-1-fastapi-app-entry-and-infrastructure.md` — Setting model + schema 已创建
- 项目上下文：`_bmad-output/project-context.md` — Python Rules、Framework-Specific Rules、Testing Rules
- 现有代码参考：
  - `src/db/models/setting.py` — Setting ORM model（已存在）
  - `src/schemas/setting.py` — SettingItem, SettingUpdate（已存在）
  - `src/api/routers/sources.py` — router 模式参照
  - `src/services/source_service.py` — service 模式参照
  - `src/config/settings.py` — .env 配置模式，默认值参照
  - `src/db/migrations/versions/202603120001_add_settings_table.py` — settings 表迁移
