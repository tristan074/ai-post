# Story 3.5: AI 成本查询与汇总

Status: done

<!-- Note: Validation is optional. Run validate-create-story for quality check before dev-story. -->

## Story

As a Tristan，
I want 查询任意时间段的 AI 调用成本汇总，
So that 我能追踪 AI 加工的真实成本并在超出预算时及时感知。

## Acceptance Criteria

1. **Given** llm_usages 表中有 LLM 调用记录
   **When** 执行成本查询命令（指定时间段）
   **Then** 返回该时间段内的总 token 数（prompt + completion）、总成本、平均单次耗时
   **And** 按 call_type 分类显示各环节的成本占比
   **And** 按 provider 分类显示各 provider 的调用次数和成本
   **And** 月度成本超过 200 元预警阈值时输出警告日志

## Tasks / Subtasks

- [x] Task 1: 成本查询核心模块 (AC: #1)
  - [x] 1.1 创建 `src/llm/cost_reporter.py`
  - [x] 1.2 实现 `query_cost_summary(start_date, end_date, session)` 主函数
  - [x] 1.3 查询指定时间段的 LLMUsage 记录，聚合：总 prompt_tokens、总 completion_tokens、总 cost、平均 duration_ms、调用总次数
  - [x] 1.4 实现 `query_cost_by_call_type(start_date, end_date, session)` — 按 call_type 分组聚合（调用次数、总 token、总成本、成本占比百分比）
  - [x] 1.5 实现 `query_cost_by_provider(start_date, end_date, session)` — 按 provider 分组聚合（调用次数、总 token、总成本）
- [x] Task 2: 月度预警逻辑 (AC: #1)
  - [x] 2.1 实现 `check_monthly_cost_alert(session)` — 查询当月总成本
  - [x] 2.2 从 `settings.monthly_cost_alert_threshold`（默认 200.0 元）读取阈值
  - [x] 2.3 超过阈值时通过 loguru 输出 WARNING 级别日志
  - [x] 2.4 返回 CostAlertResult（current_cost, threshold, is_exceeded）
- [x] Task 3: 格式化输出 (AC: #1)
  - [x] 3.1 实现 `format_cost_report(summary, by_call_type, by_provider)` — 格式化为可读的表格/文本输出
  - [x] 3.2 总览：时间段、总调用次数、总 token（prompt + completion）、总成本、平均耗时
  - [x] 3.3 call_type 明细表：call_type | 调用次数 | 总 token | 总成本 | 占比%
  - [x] 3.4 provider 明细表：provider | 调用次数 | 总 token | 总成本
  - [x] 3.5 月度预警信息（如超阈值则显示警告）
- [x] Task 4: CLI 入口 (AC: #1)
  - [x] 4.1 实现 argparse CLI（--start-date, --end-date, --days, --month）
  - [x] 4.2 `--days N` 便捷参数：查询最近 N 天（默认 30）
  - [x] 4.3 `--month YYYY-MM` 便捷参数：查询指定月份
  - [x] 4.4 `--start-date` + `--end-date` 精确时间段（ISO 格式 YYYY-MM-DD）
  - [x] 4.5 无参数时默认查询当月
  - [x] 4.6 在 Makefile 添加 `cost-report` 命令并声明 .PHONY
- [x] Task 5: 测试 (AC: #1)
  - [x] 5.1 创建 `tests/test_cost_reporter.py`
  - [x] 5.2 总览聚合测试（总 token、总成本、平均耗时）
  - [x] 5.3 按 call_type 分组测试（多种 call_type 正确分组、占比计算）
  - [x] 5.4 按 provider 分组测试（多个 provider 正确分组）
  - [x] 5.5 时间段过滤测试（只返回指定时间段内的记录）
  - [x] 5.6 空数据测试（无 LLMUsage 记录时返回零值而非异常）
  - [x] 5.7 月度预警测试（未超阈值 → 无警告、超阈值 → WARNING 日志）
  - [x] 5.8 格式化输出测试（输出包含关键字段）
  - [x] 5.9 CLI 参数解析测试（--days、--month、--start-date + --end-date、默认当月）
  - [x] 5.10 边界测试（start_date > end_date 报错、无效日期格式）

## Dev Notes

### 架构模式与约束

- **模块位置：** `src/llm/cost_reporter.py`（属于 LLM 抽象层范畴，成本查询是 LLM 子系统的报告功能）
- **无需 Alembic 迁移** — 纯查询现有 `llm_usages` 表，无新表、无新字段
- **FR 覆盖：** FR11（AI 调用 token/成本/耗时追踪）、NFR17（单篇 AI 加工成本可追踪）、NFR19（月度 200 元预警）
- **数据来源：** `llm_usages` 表（id, call_type, provider, model, prompt_tokens, completion_tokens, cost, duration_ms, content_ref, created_at）
- **预警阈值来源：** `settings.monthly_cost_alert_threshold`（已定义，默认 200.0 元）
- **成本已预计算：** `LLMService._calculate_cost()` 在每次调用时将成本写入 `llm_usages.cost`，查询只需 SUM

### 关键实现模式（从前序故事和代码库提取）

#### LLMUsage 模型（已存在，无需修改）
```python
# src/db/models/llm_usage.py
class LLMUsage(Base):
    __tablename__ = "llm_usages"
    id = Column(Integer, primary_key=True, autoincrement=True)
    call_type = Column(String(64))        # "summarize", "cluster", "translate", "seo_title", "density_check"
    provider = Column(String(64))         # "minimax", "openai", "claude"
    model = Column(String(128))           # "MiniMax-M2.5", "gpt-4o-mini", "claude-haiku-4.5-20250514"
    prompt_tokens = Column(Integer)
    completion_tokens = Column(Integer)
    cost = Column(Float)                  # 已预计算的 USD 成本
    duration_ms = Column(Integer)
    content_ref = Column(String(512), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
```

#### 聚合查询模式（SQLAlchemy 2.0）
```python
from sqlalchemy import select, func
from src.db.models.llm_usage import LLMUsage

# ✅ 总览聚合
stmt = select(
    func.count(LLMUsage.id).label("total_calls"),
    func.coalesce(func.sum(LLMUsage.prompt_tokens), 0).label("total_prompt_tokens"),
    func.coalesce(func.sum(LLMUsage.completion_tokens), 0).label("total_completion_tokens"),
    func.coalesce(func.sum(LLMUsage.cost), 0.0).label("total_cost"),
    func.coalesce(func.avg(LLMUsage.duration_ms), 0.0).label("avg_duration_ms"),
).where(
    LLMUsage.created_at >= start_date,
    LLMUsage.created_at < end_date,
)
result = session.execute(stmt).one()

# ✅ 按 call_type 分组
stmt = select(
    LLMUsage.call_type,
    func.count(LLMUsage.id).label("calls"),
    func.sum(LLMUsage.prompt_tokens + LLMUsage.completion_tokens).label("total_tokens"),
    func.sum(LLMUsage.cost).label("total_cost"),
).where(
    LLMUsage.created_at >= start_date,
    LLMUsage.created_at < end_date,
).group_by(LLMUsage.call_type)
rows = session.execute(stmt).all()

# ❌ 禁止使用旧式 query()
```

#### Session 管理模式
```python
def query_cost_summary(
    start_date: datetime,
    end_date: datetime,
    session: Session | None = None,
) -> CostSummary:
    own_session = session is None
    if own_session:
        from src.db.session import get_db_session
        gen = get_db_session()
        session = next(gen)
    try:
        # ... 查询逻辑
        return result
    finally:
        if own_session:
            session.close()
```

#### CLI 入口模式（参考 density_checker.py）
```python
def main() -> None:
    parser = argparse.ArgumentParser(description="AI 成本查询与汇总")
    parser.add_argument("--start-date", type=str, help="开始日期 (YYYY-MM-DD)")
    parser.add_argument("--end-date", type=str, help="结束日期 (YYYY-MM-DD)")
    parser.add_argument("--days", type=int, default=None, help="查询最近 N 天")
    parser.add_argument("--month", type=str, default=None, help="查询指定月份 (YYYY-MM)")
    args = parser.parse_args()

    # 参数优先级：--start-date/--end-date > --month > --days > 默认当月
    start_date, end_date = _resolve_date_range(args)
    # ... 执行查询并输出

if __name__ == "__main__":
    main()
```

#### Makefile 命令模式
```makefile
# 在现有 .PHONY 列表中追加 cost-report
cost-report:
	uv run python -m src.llm.cost_reporter
```

#### 数据结果类（返回结构化数据）
```python
@dataclass
class CostSummary:
    start_date: datetime
    end_date: datetime
    total_calls: int
    total_prompt_tokens: int
    total_completion_tokens: int
    total_cost: float
    avg_duration_ms: float

@dataclass
class CostByCallType:
    call_type: str
    calls: int
    total_tokens: int
    total_cost: float
    cost_percentage: float  # 占比百分比

@dataclass
class CostByProvider:
    provider: str
    calls: int
    total_tokens: int
    total_cost: float

@dataclass
class CostAlertResult:
    current_cost: float
    threshold: float
    is_exceeded: bool
```

#### 输出格式参考
```
═══════════════════════════════════════════
  AI 成本报告 | 2026-03-01 ~ 2026-03-31
═══════════════════════════════════════════
  总调用次数: 156
  总 Token:   245,800 (prompt: 198,200 / completion: 47,600)
  总成本:     ¥85.32
  平均耗时:   1,230 ms

  ⚠️ 月度成本预警：当月 ¥85.32 / 阈值 ¥200.00

───────────────────────────────────────────
  按环节 (call_type)
───────────────────────────────────────────
  环节           | 调用次数 | 总 Token | 总成本    | 占比
  translate      |      42 | 125,000  | ¥52.10   | 61.1%
  seo_title      |      38 |  35,200  | ¥12.40   | 14.5%
  density_check  |      36 |  28,800  | ¥8.22    |  9.6%
  summarize      |      25 |  42,000  | ¥8.60    | 10.1%
  cluster        |      15 |  14,800  | ¥4.00    |  4.7%

───────────────────────────────────────────
  按提供商 (provider)
───────────────────────────────────────────
  提供商    | 调用次数 | 总 Token  | 总成本
  minimax   |     120 | 185,000  | ¥42.50
  openai    |      30 |  48,000  | ¥28.80
  claude    |       6 |  12,800  | ¥14.02
```

### 前序故事经验

**Story 3.4（AI 浓度检测）经验：**
- **Session 管理：** 必须支持外部传入 session 和内部创建两种模式
- **CLI ID 参数：** 用 `is not None` 而非 truthy 检查
- **Makefile .PHONY：** 新增 target 必须加入 .PHONY
- **ContentEvent from_status：** 使用实际 status 值，不硬编码
- **全局测试变量：** 用 uuid4 生成唯一值，避免跨测试耦合
- **Status 校验：** 检查前置状态合法性

**Story 3.3（SEO 标题生成）经验：**
- **代码审查发现 7 个问题** — 注意逻辑鲁棒性
- **CLI falsy 检查：** ID 参数用 `is not None`

**Story 3.2（原文配图抓取）经验：**
- **httpx 0.28.x：** timeout 参数必须传给 Client 构造函数
- **异常处理：** 必须捕获具体异常类型，禁止 bare except

### 本故事特殊注意事项

1. **纯查询模块** — 不修改任何数据，不需要 session.commit()，不需要 ContentEvent
2. **cost 字段单位为 USD** — 输出时需要标注货币单位（元/USD 取决于 pricing 配置）
3. **coalesce 防空值** — 聚合查询必须用 `func.coalesce` 处理空数据场景
4. **时区处理** — `LLMUsage.created_at` 有 timezone，日期范围过滤需注意时区对齐
5. **预警逻辑独立** — `check_monthly_cost_alert()` 可在每次查询后自动调用，也可被其他模块调用（如未来的定时任务）

### Project Structure Notes

- 与统一项目结构对齐：`src/llm/` 目录下（属于 LLM 子系统的报告功能）
- 遵循独立模块 `__main__` 执行模式（`python -m src.llm.cost_reporter`）
- Makefile 添加 `cost-report` 命令并声明 .PHONY
- 测试文件：`tests/test_cost_reporter.py`
- **无需 Alembic 迁移** — 纯查询现有 llm_usages 表
- 无检测到的结构冲突

### References

- [Source: _bmad-output/planning-artifacts/epics.md#Epic3-Story3.5] — 用户故事和验收标准
- [Source: _bmad-output/planning-artifacts/architecture.md#成本控制] — NFR17/NFR19 月度 200 元预警
- [Source: _bmad-output/planning-artifacts/architecture.md#LLM抽象层] — LLM 调用自动计费
- [Source: src/db/models/llm_usage.py] — LLMUsage 模型定义（所有字段）
- [Source: src/llm/provider.py#97-104] — _calculate_cost() 成本计算逻辑（USD per 1M tokens）
- [Source: src/llm/provider.py#106-127] — _record_usage() 用量记录逻辑
- [Source: src/config/settings.py#24-31] — llm_pricing 定价配置
- [Source: src/config/settings.py#38] — monthly_cost_alert_threshold = 200.0（已定义未实现）
- [Source: src/platforms/wechat/density_checker.py] — Session 管理和 CLI 模式参考
- [Source: src/pipeline/summarizer.py] — LLM 调用模式参考（call_type="summarize"）
- [Source: _bmad-output/implementation-artifacts/3-4-ai-density-detection.md] — 前序故事经验
- [Source: _bmad-output/project-context.md] — 项目规则和编码约定

### Git 智能分析

**最近提交模式：**
- 每个故事 = 一次 feat 提交，包含：模块代码 + 测试 + Makefile + 故事文档 + sprint-status 更新
- 测试覆盖：每个模块 19-42 个测试方法
- 代码量：每个故事约 900-1200 行新增代码
- Story 3.4 建立了浓度检测模块（parse + threshold + batch + CLI），39+3=42 测试
- Story 3.3 建立了 SEO 标题生成模块（生成 + 验证 + CLI），代码审查修复 7 个问题
- 当前全量回归测试：409 通过

### 库/框架要求

| 库 | 版本 | 用途 |
|---|---|---|
| Python | >=3.12, <3.13 | 运行环境 |
| SQLAlchemy | 2.0.x | ORM 聚合查询（select + func.sum/avg/count + group_by） |
| loguru | 最新 | 日志（月度预警 WARNING） |
| pydantic-settings | 最新 | 读取 monthly_cost_alert_threshold |
| pytest | 最新 | 测试框架 |
| ruff | 最新 | 代码格式化和检查 |

### 测试要求

- **框架：** pytest + SQLite in-memory
- **无需 Mock LLM** — 本故事不调用 LLM，直接向 llm_usages 表插入测试数据进行查询验证
- **预期测试数量：** 25+ 测试方法
- **覆盖范围：**
  - 总览聚合（prompt_tokens、completion_tokens、cost、avg duration_ms、调用次数）
  - call_type 分组（多种 call_type 正确分组、占比计算、占比总和 = 100%）
  - provider 分组（多个 provider 正确分组）
  - 时间段过滤（只返回指定范围内记录、跨天/跨月边界）
  - 空数据（无记录返回零值、不抛异常）
  - 月度预警（未超阈值 → is_exceeded=False、超阈值 → is_exceeded=True + WARNING 日志）
  - 格式化输出（包含关键字段、表格对齐、预警信息）
  - CLI 参数解析（--days、--month、--start-date + --end-date、无参数默认当月）
  - 边界测试（start_date > end_date 报错、无效日期格式、单条记录聚合正确）

## Dev Agent Record

### Agent Model Used

Claude Opus 4.6

### Debug Log References

无异常。

### Completion Notes List

- Task 1: 实现 `query_cost_summary`、`query_cost_by_call_type`、`query_cost_by_provider` 三个核心查询函数，使用 SQLAlchemy 2.0 select + func 聚合，coalesce 防空值，session 支持外部传入和自动创建两种模式
- Task 2: 实现 `check_monthly_cost_alert`，从 settings 读取阈值（默认 200.0），超阈值时 loguru WARNING 日志，返回 CostAlertResult dataclass
- Task 3: 实现 `format_cost_report`，输出总览 + call_type 明细表 + provider 明细表 + 月度预警信息
- Task 4: 实现 argparse CLI，支持 --start-date/--end-date、--month、--days 参数，无参数默认当月；Makefile 添加 cost-report 命令
- Task 5: 23 个测试全部通过，覆盖聚合、分组、时间过滤、空数据、月度预警、格式化输出、CLI 参数解析、边界条件
- 全量回归测试 432 passed（含新增 23 个），零回归
- ✅ Code Review 修复 3 个 HIGH + 1 个 MED 问题（共 3 个新测试）：
  - [HIGH] --start-date/--end-date 必须同时提供，单独传入抛 ValueError
  - [HIGH] cost_percentage 补差法确保总和 = 100%
  - [HIGH] main() 中 check_monthly_cost_alert 使用查询月份而非当前月份
  - [MED] src/llm/__init__.py 导出 cost_reporter 公共 API
- 全量回归测试 435 passed，零回归

### Change Log

- 2026-03-11: Story 3.5 实现完成 — AI 成本查询与汇总模块，23 测试通过
- 2026-03-11: Code Review 修复 — 3 HIGH + 1 MED 问题，新增 3 测试（共 26 测试）

### File List

- src/llm/cost_reporter.py (新增)
- src/llm/__init__.py (修改 — 导出 cost_reporter 公共 API)
- tests/test_cost_reporter.py (新增)
- Makefile (修改 — 添加 cost-report 命令)
- _bmad-output/implementation-artifacts/sprint-status.yaml (修改 — 状态更新)
- _bmad-output/implementation-artifacts/3-5-ai-cost-query-summary.md (修改 — 任务完成标记)
