"""图片抓取模块测试：HTML 解析、过滤、下载、Material 更新、CLI。"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import httpx
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from src.db.models import Base, ContentEvent, Material, MaterialPlatform, MaterialStatus
from src.db.models.raw_content import RawContent, RawContentStatus
from src.db.models.source import Source, SourceType
from src.db.models.topic import Topic, TopicStatus, topic_raw_content
from src.platforms.wechat.image_extractor import (
    ImageInfo,
    download_images,
    extract_images_for_material,
    extract_images_from_url,
    validate_image_bytes,
)

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture()
def db_engine():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    return engine


@pytest.fixture()
def db_session_factory(db_engine):
    return sessionmaker(bind=db_engine, autocommit=False, autoflush=False, class_=Session)


@pytest.fixture()
def db_session(db_session_factory):
    session = db_session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def tmp_output(tmp_path):
    return tmp_path / "images"


def _make_source(session: Session) -> Source:
    src = Source(name="TechCrunch", url="https://techcrunch.com/feed", source_type=SourceType.discovery)
    session.add(src)
    session.flush()
    return src


def _make_material_with_topic(
    session: Session,
    *,
    url: str = "https://example.com/article",
) -> tuple[Material, Topic, RawContent]:
    source = _make_source(session)
    topic = Topic(consensus_score=5.0, source_count=2, heat_signals={"tc": 3}, status=TopicStatus.processing)
    session.add(topic)
    session.flush()

    rc = RawContent(
        source_id=source.id,
        title="AI Breakthrough",
        url=url,
        content_text="Article content",
        author="Alice",
        status=RawContentStatus.clustered,
    )
    session.add(rc)
    session.flush()
    session.execute(topic_raw_content.insert().values(topic_id=topic.id, raw_content_id=rc.id))
    session.flush()

    material = Material(
        topic_id=topic.id,
        platform=MaterialPlatform.wechat,
        content_translated="翻译内容",
        status=MaterialStatus.draft,
        wave_number=1,
    )
    session.add(material)
    session.flush()
    session.refresh(topic)
    return material, topic, rc


# === HTML 解析与过滤测试 ===


class TestExtractImagesFromUrl:
    def test_extracts_og_image_and_article_images(self):
        html = (FIXTURES_DIR / "sample_article.html").read_text()

        def mock_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, text=html)

        transport = httpx.MockTransport(mock_handler)
        client = httpx.Client(transport=transport)

        with patch("src.platforms.wechat.image_extractor._get_http_client", return_value=client):
            images = extract_images_from_url("https://example.com/article")

        urls = [img.original_url for img in images]
        assert "https://example.com/images/og-hero.jpg" in urls
        assert "https://example.com/images/article-main.jpg" in urls
        assert "https://example.com/images/chart.png" in urls

    def test_filters_data_uri(self):
        html = (FIXTURES_DIR / "sample_article.html").read_text()

        def mock_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, text=html)

        transport = httpx.MockTransport(mock_handler)
        client = httpx.Client(transport=transport)

        with patch("src.platforms.wechat.image_extractor._get_http_client", return_value=client):
            images = extract_images_from_url("https://example.com/article")

        urls = [img.original_url for img in images]
        assert not any(u.startswith("data:") for u in urls)

    def test_filters_svg(self):
        html = (FIXTURES_DIR / "sample_article.html").read_text()

        def mock_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, text=html)

        transport = httpx.MockTransport(mock_handler)
        client = httpx.Client(transport=transport)

        with patch("src.platforms.wechat.image_extractor._get_http_client", return_value=client):
            images = extract_images_from_url("https://example.com/article")

        urls = [img.original_url for img in images]
        assert not any(u.endswith(".svg") for u in urls)

    def test_filters_ad_tracking_domains(self):
        html = (FIXTURES_DIR / "sample_article.html").read_text()

        def mock_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, text=html)

        transport = httpx.MockTransport(mock_handler)
        client = httpx.Client(transport=transport)

        with patch("src.platforms.wechat.image_extractor._get_http_client", return_value=client):
            images = extract_images_from_url("https://example.com/article")

        urls = [img.original_url for img in images]
        assert not any("doubleclick" in u for u in urls)
        assert not any("pixel.tracker" in u for u in urls)

    def test_filters_small_images(self):
        html = (FIXTURES_DIR / "sample_article.html").read_text()

        def mock_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, text=html)

        transport = httpx.MockTransport(mock_handler)
        client = httpx.Client(transport=transport)

        with patch("src.platforms.wechat.image_extractor._get_http_client", return_value=client):
            images = extract_images_from_url("https://example.com/article")

        urls = [img.original_url for img in images]
        assert "https://example.com/images/sidebar-small.jpg" not in urls

    def test_resolves_relative_urls(self):
        html = (FIXTURES_DIR / "sample_article.html").read_text()

        def mock_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, text=html)

        transport = httpx.MockTransport(mock_handler)
        client = httpx.Client(transport=transport)

        with patch("src.platforms.wechat.image_extractor._get_http_client", return_value=client):
            images = extract_images_from_url("https://example.com/article")

        urls = [img.original_url for img in images]
        assert "https://example.com/images/relative-image.jpg" in urls

    def test_og_image_prioritized_first(self):
        html = (FIXTURES_DIR / "sample_article.html").read_text()

        def mock_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, text=html)

        transport = httpx.MockTransport(mock_handler)
        client = httpx.Client(transport=transport)

        with patch("src.platforms.wechat.image_extractor._get_http_client", return_value=client):
            images = extract_images_from_url("https://example.com/article")

        assert images[0].original_url == "https://example.com/images/og-hero.jpg"

    def test_max_5_images(self):
        img_tags = "\n".join(
            f'<img src="https://example.com/img{i}.jpg" width="800" height="600" />' for i in range(10)
        )
        html = f"<html><body>{img_tags}</body></html>"

        def mock_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, text=html)

        transport = httpx.MockTransport(mock_handler)
        client = httpx.Client(transport=transport)

        with patch("src.platforms.wechat.image_extractor._get_http_client", return_value=client):
            images = extract_images_from_url("https://example.com/article")

        assert len(images) <= 5

    def test_url_unreachable_returns_empty(self):
        def mock_handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("connection refused")

        transport = httpx.MockTransport(mock_handler)
        client = httpx.Client(transport=transport)

        with patch("src.platforms.wechat.image_extractor._get_http_client", return_value=client):
            images = extract_images_from_url("https://unreachable.example.com/article")

        assert images == []

    def test_no_images_page_returns_empty(self):
        html = "<html><body><p>No images here</p></body></html>"

        def mock_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, text=html)

        transport = httpx.MockTransport(mock_handler)
        client = httpx.Client(transport=transport)

        with patch("src.platforms.wechat.image_extractor._get_http_client", return_value=client):
            images = extract_images_from_url("https://example.com/text-only")

        assert images == []

    def test_filters_small_favicon_logo(self):
        html = '<html><body><img src="https://example.com/favicon-32x32.png" width="32" height="32" /></body></html>'

        def mock_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, text=html)

        transport = httpx.MockTransport(mock_handler)
        client = httpx.Client(transport=transport)

        with patch("src.platforms.wechat.image_extractor._get_http_client", return_value=client):
            images = extract_images_from_url("https://example.com/article")

        assert images == []


# === 图片下载测试 ===


JPEG_HEADER = b"\xff\xd8\xff\xe0" + b"\x00" * 100
PNG_HEADER = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100


class TestDownloadImages:
    def test_downloads_valid_jpeg(self, tmp_output):
        images = [ImageInfo(original_url="https://example.com/photo.jpg")]

        def mock_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, content=JPEG_HEADER)

        transport = httpx.MockTransport(mock_handler)
        client = httpx.Client(transport=transport)

        with patch("src.platforms.wechat.image_extractor._get_http_client", return_value=client):
            result = download_images(images, output_dir=tmp_output, material_id=42)

        assert len(result) == 1
        assert result[0].local_path is not None
        assert Path(result[0].local_path).exists()
        assert result[0].filename.endswith(".jpg")

    def test_downloads_valid_png(self, tmp_output):
        images = [ImageInfo(original_url="https://example.com/chart.png")]

        def mock_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, content=PNG_HEADER)

        transport = httpx.MockTransport(mock_handler)
        client = httpx.Client(transport=transport)

        with patch("src.platforms.wechat.image_extractor._get_http_client", return_value=client):
            result = download_images(images, output_dir=tmp_output, material_id=42)

        assert len(result) == 1
        assert result[0].filename.endswith(".png")

    def test_skips_invalid_image(self, tmp_output):
        images = [ImageInfo(original_url="https://example.com/notimage.bin")]

        def mock_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, content=b"this is not an image file at all")

        transport = httpx.MockTransport(mock_handler)
        client = httpx.Client(transport=transport)

        with patch("src.platforms.wechat.image_extractor._get_http_client", return_value=client):
            result = download_images(images, output_dir=tmp_output, material_id=42)

        assert len(result) == 0

    def test_skips_oversized_image(self, tmp_output):
        images = [ImageInfo(original_url="https://example.com/huge.jpg")]
        huge_content = JPEG_HEADER + b"\x00" * (6 * 1024 * 1024)

        def mock_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, content=huge_content)

        transport = httpx.MockTransport(mock_handler)
        client = httpx.Client(transport=transport)

        with patch("src.platforms.wechat.image_extractor._get_http_client", return_value=client):
            result = download_images(images, output_dir=tmp_output, material_id=42)

        assert len(result) == 0

    def test_download_failure_skips_gracefully(self, tmp_output):
        images = [
            ImageInfo(original_url="https://example.com/fail.jpg"),
            ImageInfo(original_url="https://example.com/ok.jpg"),
        ]

        call_count = {"n": 0}

        def mock_handler(request: httpx.Request) -> httpx.Response:
            call_count["n"] += 1
            if call_count["n"] == 1:
                raise httpx.ConnectError("connection refused")
            return httpx.Response(200, content=JPEG_HEADER)

        transport = httpx.MockTransport(mock_handler)
        client = httpx.Client(transport=transport)

        with patch("src.platforms.wechat.image_extractor._get_http_client", return_value=client):
            result = download_images(images, output_dir=tmp_output, material_id=42)

        assert len(result) == 1

    def test_file_stored_in_material_subdir(self, tmp_output):
        images = [ImageInfo(original_url="https://example.com/photo.jpg")]

        def mock_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, content=JPEG_HEADER)

        transport = httpx.MockTransport(mock_handler)
        client = httpx.Client(transport=transport)

        with patch("src.platforms.wechat.image_extractor._get_http_client", return_value=client):
            result = download_images(images, output_dir=tmp_output, material_id=42)

        assert "/42/" in result[0].local_path


# === 图片格式验证测试 ===


class TestValidateImageBytes:
    def test_valid_jpeg(self):
        assert validate_image_bytes(b"\xff\xd8\xff\xe0data") == "jpg"

    def test_valid_png(self):
        assert validate_image_bytes(b"\x89PNG\r\n\x1a\ndata") == "png"

    def test_valid_gif(self):
        assert validate_image_bytes(b"GIF89adata") == "gif"

    def test_valid_webp(self):
        assert validate_image_bytes(b"RIFF\x00\x00\x00\x00WEBPdata") == "webp"

    def test_invalid_data(self):
        assert validate_image_bytes(b"not an image") is None

    def test_empty_data(self):
        assert validate_image_bytes(b"") is None


# === Material.images 更新与 ContentEvent 测试 ===


class TestExtractImagesForMaterial:
    def test_updates_material_images_field(self, db_session, tmp_output):
        material, topic, rc = _make_material_with_topic(db_session)

        html = (
            '<html><head><meta property="og:image" content="https://example.com/hero.jpg" /></head><body></body></html>'
        )

        def html_handler(request: httpx.Request) -> httpx.Response:
            if "example.com/article" in str(request.url):
                return httpx.Response(200, text=html)
            return httpx.Response(200, content=JPEG_HEADER)

        transport = httpx.MockTransport(html_handler)
        client = httpx.Client(transport=transport)

        with patch("src.platforms.wechat.image_extractor._get_http_client", return_value=client):
            result = extract_images_for_material(session=db_session, material_id=material.id, output_dir=tmp_output)

        assert result.image_count >= 1
        db_session.refresh(material)
        assert material.images is not None
        assert len(material.images) >= 1
        assert material.images[0]["original_url"] == "https://example.com/hero.jpg"

    def test_creates_content_event(self, db_session, tmp_output):
        material, topic, rc = _make_material_with_topic(db_session)
        html = (
            '<html><head><meta property="og:image" content="https://example.com/hero.jpg" /></head><body></body></html>'
        )

        def html_handler(request: httpx.Request) -> httpx.Response:
            if "example.com/article" in str(request.url):
                return httpx.Response(200, text=html)
            return httpx.Response(200, content=JPEG_HEADER)

        transport = httpx.MockTransport(html_handler)
        client = httpx.Client(transport=transport)

        with patch("src.platforms.wechat.image_extractor._get_http_client", return_value=client):
            extract_images_for_material(session=db_session, material_id=material.id, output_dir=tmp_output)

        events = (
            db_session.execute(
                select(ContentEvent).where(
                    ContentEvent.entity_type == "material",
                    ContentEvent.entity_id == material.id,
                )
            )
            .scalars()
            .all()
        )
        assert len(events) == 1
        assert events[0].event_metadata["image_count"] >= 1
        assert "skipped_count" in events[0].event_metadata

    def test_no_images_still_updates_material(self, db_session, tmp_output):
        material, topic, rc = _make_material_with_topic(db_session)
        html = "<html><body><p>No images</p></body></html>"

        def html_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, text=html)

        transport = httpx.MockTransport(html_handler)
        client = httpx.Client(transport=transport)

        with patch("src.platforms.wechat.image_extractor._get_http_client", return_value=client):
            result = extract_images_for_material(session=db_session, material_id=material.id, output_dir=tmp_output)

        assert result.image_count == 0
        db_session.refresh(material)
        assert material.images == []

    def test_extract_by_topic_id(self, db_session, tmp_output):
        material, topic, rc = _make_material_with_topic(db_session)
        html = (
            '<html><head><meta property="og:image" content="https://example.com/hero.jpg" /></head><body></body></html>'
        )

        def html_handler(request: httpx.Request) -> httpx.Response:
            if "example.com/article" in str(request.url):
                return httpx.Response(200, text=html)
            return httpx.Response(200, content=JPEG_HEADER)

        transport = httpx.MockTransport(html_handler)
        client = httpx.Client(transport=transport)

        with patch("src.platforms.wechat.image_extractor._get_http_client", return_value=client):
            result = extract_images_for_material(session=db_session, topic_id=topic.id, output_dir=tmp_output)

        assert result.image_count >= 1

    def test_failure_does_not_raise(self, db_session, tmp_output):
        material, topic, rc = _make_material_with_topic(db_session)

        def html_handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("connection refused")

        transport = httpx.MockTransport(html_handler)
        client = httpx.Client(transport=transport)

        with patch("src.platforms.wechat.image_extractor._get_http_client", return_value=client):
            result = extract_images_for_material(session=db_session, material_id=material.id, output_dir=tmp_output)

        assert result.image_count == 0
        assert result.error_count >= 0


# === CLI 测试 ===


class TestCLI:
    def test_parse_material_id(self):
        from src.platforms.wechat.image_extractor import _build_parser

        parser = _build_parser()
        args = parser.parse_args(["--material-id", "42"])
        assert args.material_id == 42

    def test_parse_topic_id(self):
        from src.platforms.wechat.image_extractor import _build_parser

        parser = _build_parser()
        args = parser.parse_args(["--topic-id", "7"])
        assert args.topic_id == 7

    def test_parse_url(self):
        from src.platforms.wechat.image_extractor import _build_parser

        parser = _build_parser()
        args = parser.parse_args(["--url", "https://example.com/test"])
        assert args.url == "https://example.com/test"
