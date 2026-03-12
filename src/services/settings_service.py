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
    if not updated_categories:
        return SettingsResponse(data=[])
    stmt = select(Setting).order_by(Setting.key.asc())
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
    Empty strings are returned as-is.
    Examples:
        "sk-proj-abc123xyz" -> "sk-proj-****xyz"
        '"sk-abc123xyz"'   -> '"sk-****xyz"'
    """
    # Try to parse as JSON string first
    try:
        parsed = json.loads(value)
        if isinstance(parsed, str):
            if not parsed:
                return value
            masked = _mask_plain_key(parsed)
            return json.dumps(masked)
    except (json.JSONDecodeError, TypeError):
        pass
    if not value:
        return value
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
