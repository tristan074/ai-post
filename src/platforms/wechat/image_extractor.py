"""微信公众号原文配图抓取：从原始 URL 提取、下载、关联图片到 Material。"""

from __future__ import annotations

import argparse
import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup
from loguru import logger
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db.models.content_event import ContentEvent
from src.db.models.material import Material
from src.db.models.raw_content import RawContent
from src.db.models.topic import topic_raw_content

MAX_IMAGES = 5
MAX_IMAGE_SIZE = 5 * 1024 * 1024  # 5MB
DOWNLOAD_TIMEOUT = 30
PAGE_TIMEOUT = 15
DEFAULT_OUTPUT_DIR = Path("output/images")

AD_TRACKING_DOMAINS = {
    "pixel.",
    "track.",
    "analytics.",
    "ad.",
    "doubleclick.net",
    "googlesyndication.com",
}

MAGIC_BYTES = {
    b"\xff\xd8\xff": "jpg",
    b"\x89PNG\r\n\x1a\n": "png",
    b"GIF87a": "gif",
    b"GIF89a": "gif",
}

USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"


@dataclass
class ImageInfo:
    """图片元信息。"""

    original_url: str
    local_path: str | None = None
    filename: str | None = None


@dataclass
class ImageExtractResult:
    """图片抓取结果。"""

    image_count: int = 0
    skipped_count: int = 0
    error_count: int = 0
    images: list[ImageInfo] = field(default_factory=list)


def _get_http_client(timeout: int = PAGE_TIMEOUT) -> httpx.Client:
    return httpx.Client(timeout=timeout, headers={"User-Agent": USER_AGENT}, follow_redirects=True)


def validate_image_bytes(data: bytes) -> str | None:
    """验证文件头 magic bytes，返回扩展名或 None。"""
    if not data:
        return None
    # Check WebP separately (RIFF...WEBP)
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    for magic, ext in MAGIC_BYTES.items():
        if data[: len(magic)] == magic:
            return ext
    return None


def _is_ad_tracking_domain(url: str) -> bool:
    hostname = urlparse(url).hostname or ""
    parts = hostname.split(".")
    for domain in AD_TRACKING_DOMAINS:
        if "." in domain:
            # Full domain match (e.g., "doubleclick.net")
            if hostname == domain or hostname.endswith("." + domain):
                return True
        else:
            # Subdomain prefix match (e.g., "pixel." → check if any part starts with it)
            prefix = domain.rstrip(".")
            if parts[0] == prefix:
                return True
    return False


def _is_small_icon(
    url: str, width: int | None, height: int | None, min_width: int = 200, min_height: int = 150
) -> bool:
    path_lower = urlparse(url).path.lower()
    icon_keywords = ("favicon", "icon", "logo")
    has_icon_keyword = any(kw in path_lower for kw in icon_keywords)
    is_small = (width is not None and width < min_width) or (height is not None and height < min_height)
    if has_icon_keyword and is_small:
        return True
    if width is not None and height is not None and width < min_width and height < min_height:
        return True
    return False


def _parse_dimension(value: str | None) -> int | None:
    if not value:
        return None
    try:
        return int(value.strip().rstrip("px"))
    except ValueError:
        return None


def _extract_image_candidates(html: str, base_url: str, min_width: int = 200, min_height: int = 150) -> list[ImageInfo]:
    """从 HTML 中提取图片候选列表（OG > 正文大图 > 其他）。"""
    soup = BeautifulSoup(html, "html.parser")
    og_images: list[ImageInfo] = []
    body_images: list[ImageInfo] = []
    seen_urls: set[str] = set()

    # OG image
    for meta in soup.find_all("meta", attrs={"property": "og:image"}):
        content = meta.get("content", "")
        if content:
            abs_url = urljoin(base_url, content)
            if abs_url not in seen_urls:
                seen_urls.add(abs_url)
                og_images.append(ImageInfo(original_url=abs_url))

    # <img> tags
    for img in soup.find_all("img"):
        src = img.get("src", "")
        if not src:
            continue

        # Filter data URIs
        if src.startswith("data:"):
            continue

        abs_url = urljoin(base_url, src)

        # Filter SVG
        if urlparse(abs_url).path.lower().endswith(".svg"):
            continue

        # Filter ad/tracking domains
        if _is_ad_tracking_domain(abs_url):
            continue

        width = _parse_dimension(img.get("width"))
        height = _parse_dimension(img.get("height"))

        # Filter small icons/favicons/logos
        if _is_small_icon(abs_url, width, height, min_width, min_height):
            continue

        if abs_url not in seen_urls:
            seen_urls.add(abs_url)
            body_images.append(ImageInfo(original_url=abs_url))

    # Priority: OG images first, then body images
    all_images = og_images + body_images
    return all_images[:MAX_IMAGES]


def extract_images_from_url(
    url: str,
    min_width: int = 200,
    min_height: int = 150,
) -> list[ImageInfo]:
    """从 URL 页面提取图片候选列表。

    Args:
        url: 原始文章 URL。
        min_width: 最小宽度阈值。
        min_height: 最小高度阈值。

    Returns:
        过滤后的图片信息列表（最多 5 张）。
    """
    client = _get_http_client()
    try:
        response = client.get(url)
        response.raise_for_status()
    except (httpx.HTTPError, httpx.ConnectError) as exc:
        logger.warning("页面抓取失败 url={}: {}", url, exc)
        return []

    return _extract_image_candidates(response.text, url, min_width, min_height)


def download_images(
    images: list[ImageInfo],
    *,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    material_id: int = 0,
) -> list[ImageInfo]:
    """下载图片到本地目录。

    Args:
        images: 图片信息列表。
        output_dir: 输出根目录。
        material_id: Material ID，用于子目录。

    Returns:
        下载成功的图片信息列表（含 local_path 和 filename）。
    """
    dest_dir = output_dir / str(material_id)
    dest_dir.mkdir(parents=True, exist_ok=True)

    downloaded: list[ImageInfo] = []
    client = _get_http_client(timeout=DOWNLOAD_TIMEOUT)

    for img in images:
        try:
            resp = client.get(img.original_url)
            resp.raise_for_status()
            content = resp.content

            if len(content) > MAX_IMAGE_SIZE:
                logger.warning("图片过大跳过 url={} size={}", img.original_url, len(content))
                continue

            ext = validate_image_bytes(content)
            if ext is None:
                logger.warning("非有效图片格式 url={}", img.original_url)
                continue

            url_hash = hashlib.sha256(img.original_url.encode()).hexdigest()[:12]
            filename = f"{url_hash}.{ext}"
            filepath = dest_dir / filename

            filepath.write_bytes(content)
            img.local_path = str(filepath)
            img.filename = filename
            downloaded.append(img)

        except (httpx.HTTPError, httpx.ConnectError) as exc:
            logger.warning("图片下载失败 url={}: {}", img.original_url, exc)
            continue

    return downloaded


def _find_raw_content_url(session: Session, *, topic_id: int) -> str | None:
    """从 Topic 关联的 RawContent 获取原始 URL。"""
    stmt = (
        select(RawContent.url)
        .join(topic_raw_content, topic_raw_content.c.raw_content_id == RawContent.id)
        .where(topic_raw_content.c.topic_id == topic_id)
        .order_by(RawContent.id)
        .limit(1)
    )
    result = session.execute(stmt).scalar_one_or_none()
    return result


def extract_images_for_material(
    session: Session | None = None,
    material_id: int | None = None,
    topic_id: int | None = None,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
) -> ImageExtractResult:
    """为 Material 抓取原文配图并更新 images 字段。

    Args:
        session: SQLAlchemy session，None 时自动创建。
        material_id: Material ID。
        topic_id: Topic ID（当 material_id 为 None 时使用）。
        output_dir: 图片输出目录。

    Returns:
        ImageExtractResult 抓取结果。
    """
    own_session = session is None
    if own_session:
        from src.db.session import get_db_session

        gen = get_db_session()
        session = next(gen)

    result = ImageExtractResult()

    try:
        # Resolve material
        if material_id is None and topic_id is not None:
            stmt = select(Material).where(Material.topic_id == topic_id).order_by(Material.id.desc()).limit(1)
            material = session.execute(stmt).scalar_one_or_none()
            if material is None:
                logger.warning("Topic {} 无关联 Material", topic_id)
                return result
            material_id = material.id
        elif material_id is not None:
            material = session.get(Material, material_id)
            if material is None:
                logger.warning("Material {} 不存在", material_id)
                return result
        else:
            logger.warning("需要 material_id 或 topic_id")
            return result

        # Find source URL
        source_url = _find_raw_content_url(session, topic_id=material.topic_id)
        if source_url is None:
            logger.warning("Material {} 无关联原始 URL", material_id)
            material.images = []
            session.flush()
            if own_session:
                session.commit()
            return result

        # Extract image candidates
        image_candidates = extract_images_from_url(source_url)
        if not image_candidates:
            material.images = []
            session.flush()
            event = ContentEvent(
                entity_type="material",
                entity_id=material_id,
                from_status=material.status.value if hasattr(material.status, "value") else str(material.status),
                to_status=material.status.value if hasattr(material.status, "value") else str(material.status),
                event_metadata={"action": "image_extraction", "image_count": 0, "skipped_count": 0},
            )
            session.add(event)
            session.flush()
            if own_session:
                session.commit()
            return result

        # Download images
        downloaded = download_images(image_candidates, output_dir=output_dir, material_id=material_id)
        skipped = len(image_candidates) - len(downloaded)

        # Update Material.images
        images_data = [
            {
                "original_url": img.original_url,
                "local_path": img.local_path,
                "filename": img.filename,
            }
            for img in downloaded
        ]
        material.images = images_data
        session.flush()

        # Record ContentEvent
        event = ContentEvent(
            entity_type="material",
            entity_id=material_id,
            from_status=material.status.value if hasattr(material.status, "value") else str(material.status),
            to_status=material.status.value if hasattr(material.status, "value") else str(material.status),
            event_metadata={
                "action": "image_extraction",
                "image_count": len(downloaded),
                "skipped_count": skipped,
            },
        )
        session.add(event)
        session.flush()

        if own_session:
            session.commit()

        result.image_count = len(downloaded)
        result.skipped_count = skipped
        result.images = downloaded
        return result

    except (httpx.HTTPError, httpx.ConnectError, OSError, ValueError) as exc:
        result.error_count += 1
        logger.warning("图片抓取异常 material_id={}: {}", material_id, exc)
        if own_session:
            session.rollback()
        return result
    finally:
        if own_session:
            session.close()


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="微信公众号原文配图抓取")
    parser.add_argument("--material-id", type=int, default=None, help="指定 Material ID")
    parser.add_argument("--topic-id", type=int, default=None, help="指定 Topic ID")
    parser.add_argument("--url", type=str, default=None, help="直接测试单个 URL 的图片提取")
    return parser


def main() -> None:
    """CLI 入口：python -m src.platforms.wechat.image_extractor"""
    parser = _build_parser()
    args = parser.parse_args()

    if args.url:
        images = extract_images_from_url(args.url)
        for img in images:
            logger.info("找到图片: {}", img.original_url)
        logger.info("共找到 {} 张图片", len(images))
    elif args.material_id or args.topic_id:
        result = extract_images_for_material(material_id=args.material_id, topic_id=args.topic_id)
        logger.info(
            "图片抓取完成: 下载={}, 跳过={}, 异常={}",
            result.image_count,
            result.skipped_count,
            result.error_count,
        )
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
