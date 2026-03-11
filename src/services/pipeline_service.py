import time

from loguru import logger
from sqlalchemy.orm import Session

from src.schemas.pipeline import PipelineStatus, StepResult, StepStatus

# Step name to handler function mapping
PIPELINE_STEPS = [
    "fetch_rss",
    "fetch_hn",
    "dedup",
    "cluster",
    "score",
    "summarize",
    "classify",
]


def run_step(step_name: str, db_session: Session) -> StepResult:
    """Execute a single pipeline step and return unified result.

    Args:
        step_name: One of PIPELINE_STEPS.
        db_session: SQLAlchemy session (caller manages lifecycle).
    """
    if step_name not in PIPELINE_STEPS:
        raise ValueError(f"Unknown step: {step_name}. Must be one of {PIPELINE_STEPS}")

    start = time.monotonic()
    try:
        result = _dispatch_step(step_name, db_session)
        db_session.commit()
        duration = time.monotonic() - start
        step_result = _convert_result(step_name, result, duration)
        logger.info("Step completed: step={}, duration={:.1f}s", step_name, duration)
        return step_result
    except Exception as exc:
        db_session.rollback()
        duration = time.monotonic() - start
        logger.error("Step failed: step={}, error={}", step_name, exc)
        return StepResult(
            step_name=step_name,
            status="failed",
            error_message=str(exc),
            duration_seconds=round(duration, 2),
        )


def _dispatch_step(step_name: str, db_session: Session):
    """Dispatch to the appropriate pipeline/source function."""
    if step_name == "fetch_rss":
        from src.sources.rss_fetcher import fetch_rss_sources

        return fetch_rss_sources(session=db_session)
    elif step_name == "fetch_hn":
        from src.sources.hn_fetcher import fetch_hn_sources

        return fetch_hn_sources(session=db_session)
    elif step_name == "dedup":
        from src.pipeline.dedup import deduplicate_raw_contents

        return deduplicate_raw_contents(session=db_session)
    elif step_name == "cluster":
        from src.pipeline.clustering import cluster_raw_contents

        return cluster_raw_contents(session=db_session)
    elif step_name == "score":
        from src.pipeline.scoring import score_topics

        return score_topics(session=db_session)
    elif step_name == "summarize":
        from src.pipeline.summarizer import summarize_topics

        return summarize_topics(session=db_session)
    elif step_name == "classify":
        from src.pipeline.classifier import classify_topics

        return classify_topics(session=db_session)
    else:
        raise ValueError(f"Unknown step: {step_name}")


def _convert_result(step_name: str, raw_result, duration: float) -> StepResult:
    """Convert step-specific Result dataclass to unified StepResult."""
    if step_name in ("fetch_rss", "fetch_hn"):
        return StepResult(
            step_name=step_name,
            status="completed",
            processed=raw_result.total_sources,
            skipped=raw_result.skipped_items,
            failed=raw_result.failed_sources,
            created=raw_result.new_items,
            error_message="; ".join(raw_result.errors) if raw_result.errors else None,
            duration_seconds=round(duration, 2),
            details={
                "success_sources": raw_result.success_sources,
                "total_sources": raw_result.total_sources,
            },
        )
    elif step_name == "dedup":
        return StepResult(
            step_name=step_name,
            status="completed",
            processed=raw_result.total_candidates,
            skipped=raw_result.deduplicated_count,
            failed=0,
            created=raw_result.kept_count,
            error_message="; ".join(raw_result.errors) if raw_result.errors else None,
            duration_seconds=round(duration, 2),
            details={
                "url_duplicates": raw_result.url_duplicates,
                "title_duplicates": raw_result.title_duplicates,
            },
        )
    elif step_name == "cluster":
        return StepResult(
            step_name=step_name,
            status="completed",
            processed=raw_result.candidate_count,
            skipped=raw_result.candidate_count - raw_result.updated_count,
            failed=raw_result.error_count,
            created=raw_result.topic_count,
            error_message="; ".join(raw_result.errors) if raw_result.errors else None,
            duration_seconds=round(duration, 2),
            details={
                "updated_count": raw_result.updated_count,
                "event_count": raw_result.event_count,
            },
        )
    elif step_name == "score":
        return StepResult(
            step_name=step_name,
            status="completed",
            processed=raw_result.scored_count + raw_result.skipped_count,
            skipped=raw_result.skipped_count,
            failed=raw_result.error_count,
            created=raw_result.scored_count,
            error_message="; ".join(raw_result.errors) if raw_result.errors else None,
            duration_seconds=round(duration, 2),
            details={"top5": raw_result.top5},
        )
    elif step_name == "summarize":
        return StepResult(
            step_name=step_name,
            status="completed",
            processed=raw_result.summarized_count + raw_result.skipped_count,
            skipped=raw_result.skipped_count,
            failed=raw_result.error_count,
            created=raw_result.summarized_count,
            error_message="; ".join(raw_result.errors) if raw_result.errors else None,
            duration_seconds=round(duration, 2),
        )
    elif step_name == "classify":
        return StepResult(
            step_name=step_name,
            status="completed",
            processed=raw_result.classified_count + raw_result.skipped_count,
            skipped=raw_result.skipped_count,
            failed=raw_result.error_count,
            created=raw_result.classified_count,
            error_message="; ".join(raw_result.errors) if raw_result.errors else None,
            duration_seconds=round(duration, 2),
            details={
                "hot_count": raw_result.hot_count,
                "warm_count": raw_result.warm_count,
            },
        )
    else:
        raise ValueError(f"Unknown step: {step_name}")


def get_pipeline_status() -> PipelineStatus:
    """Get current status of all pipeline steps from in-memory task store."""
    from src.api.tasks import get_all_step_statuses

    step_statuses = get_all_step_statuses()
    steps = []
    for step_name in PIPELINE_STEPS:
        if step_name in step_statuses:
            info = step_statuses[step_name]
            # Reconstruct StepResult from stored dict if available
            result = None
            if info.get("result"):
                try:
                    result = StepResult(**info["result"])
                except Exception:
                    pass
            steps.append(
                StepStatus(
                    step_name=step_name,
                    status=info["status"],
                    task_id=info.get("task_id"),
                    started_at=info.get("started_at"),
                    finished_at=info.get("finished_at"),
                    result=result,
                    error=info.get("error"),
                )
            )
        else:
            steps.append(StepStatus(step_name=step_name, status="idle"))
    return PipelineStatus(steps=steps)


def get_step_logs(step_name: str) -> StepStatus:
    """Get detailed logs/result for a specific step's latest execution."""
    if step_name not in PIPELINE_STEPS:
        raise ValueError(f"Unknown step: {step_name}. Must be one of {PIPELINE_STEPS}")

    from src.api.tasks import get_all_step_statuses

    step_statuses = get_all_step_statuses()
    if step_name in step_statuses:
        info = step_statuses[step_name]
        result = None
        if info.get("result"):
            try:
                result = StepResult(**info["result"])
            except Exception:
                pass
        return StepStatus(
            step_name=step_name,
            status=info["status"],
            task_id=info.get("task_id"),
            started_at=info.get("started_at"),
            finished_at=info.get("finished_at"),
            result=result,
            error=info.get("error"),
        )
    return StepStatus(step_name=step_name, status="idle")
