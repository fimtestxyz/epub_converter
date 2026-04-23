"""
Unit tests for EpubConverter.

Tests run against the sample EPUBs in the project's input/ directory.
"""

from __future__ import annotations

import sys
import textwrap
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# Make sure the backend package is importable when running from project root
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from backend.converter.epub_converter import (
    BookMetadata,
    Chapter,
    EpubConverter,
)

# ---------------------------------------------------------------------------
# Helpers / fixtures
# ---------------------------------------------------------------------------

INPUT_DIR = Path(__file__).parent.parent.parent / "input"
SAMPLE_EPUBS = list(INPUT_DIR.glob("*.epub"))


def _make_converter(filename: str | None = None) -> EpubConverter:
    if filename:
        return EpubConverter(INPUT_DIR / filename)
    if SAMPLE_EPUBS:
        return EpubConverter(SAMPLE_EPUBS[0])
    pytest.skip("No sample EPUBs found in input/")


# ---------------------------------------------------------------------------
# FileNotFoundError / ValueError guards
# ---------------------------------------------------------------------------


class TestConverterGuards:
    def test_missing_file_raises(self, tmp_path):
        conv = EpubConverter(tmp_path / "nonexistent.epub")
        with pytest.raises(FileNotFoundError):
            conv.convert()

    def test_wrong_extension_raises(self, tmp_path):
        bad = tmp_path / "book.pdf"
        bad.write_bytes(b"fake")
        conv = EpubConverter(bad)
        with pytest.raises(ValueError, match="not an EPUB"):
            conv.convert()


# ---------------------------------------------------------------------------
# HTML Sanitizer
# ---------------------------------------------------------------------------


class TestHtmlSanitizer:
    def setup_method(self):
        self.conv = EpubConverter.__new__(EpubConverter)
        self.conv.base_image_dir = "images"

    def test_removes_style_tags(self):
        html = "<html><body><style>.foo{color:red}</style><p>Hello</p></body></html>"
        result = self.conv._sanitize_html(html)
        assert "<style>" not in result
        assert "Hello" in result

    def test_removes_script_tags(self):
        html = "<html><body><script>alert(1)</script><p>Safe</p></body></html>"
        result = self.conv._sanitize_html(html)
        assert "<script>" not in result
        assert "Safe" in result

    def test_strips_inline_style_attributes(self):
        html = '<p style="color:red;font-size:12px">Text</p>'
        result = self.conv._sanitize_html(html)
        assert 'style=' not in result
        assert "Text" in result

    def test_strips_class_attributes(self):
        html = '<p class="chapter-title">Title</p>'
        result = self.conv._sanitize_html(html)
        assert 'class=' not in result

    def test_preserves_href(self):
        html = '<a href="https://example.com">link</a>'
        result = self.conv._sanitize_html(html)
        assert 'href="https://example.com"' in result

    def test_preserves_alt(self):
        html = '<img src="fig1.png" alt="Figure 1">'
        result = self.conv._sanitize_html(html)
        assert 'alt="Figure 1"' in result

    def test_rewrites_relative_image_src(self):
        html = '<img src="../images/cover.jpg" alt="cover">'
        result = self.conv._sanitize_html(html)
        assert 'src="images/cover.jpg"' in result

    def test_preserves_absolute_image_src(self):
        html = '<img src="https://cdn.example.com/img.png" alt="x">'
        result = self.conv._sanitize_html(html)
        assert 'src="https://cdn.example.com/img.png"' in result


# ---------------------------------------------------------------------------
# Markdown clean-up
# ---------------------------------------------------------------------------


class TestMarkdownClean:
    def setup_method(self):
        self.conv = EpubConverter.__new__(EpubConverter)
        self.conv.base_image_dir = "images"

    def test_collapses_excess_blank_lines(self):
        text = "Line 1\n\n\n\n\nLine 2"
        result = self.conv._clean_markdown(text)
        assert "\n\n\n" not in result

    def test_strips_trailing_whitespace(self):
        text = "Line 1   \nLine 2  "
        result = self.conv._clean_markdown(text)
        for line in result.splitlines():
            assert line == line.rstrip()

    def test_removes_control_characters(self):
        text = "Hello\x00World\x1fFoo"
        result = self.conv._clean_markdown(text)
        assert "\x00" not in result
        assert "\x1f" not in result
        assert "Hello" in result

    def test_strips_edges(self):
        result = self.conv._clean_markdown("\n\n  \n\ncontent\n\n")
        assert result == "content"


# ---------------------------------------------------------------------------
# YAML Frontmatter
# ---------------------------------------------------------------------------


class TestFrontmatter:
    def setup_method(self):
        self.conv = EpubConverter.__new__(EpubConverter)
        self.conv.base_image_dir = "images"

    def test_contains_yaml_delimiters(self):
        meta = BookMetadata(title="My Book", creator="Author")
        result = self.conv._build_frontmatter(meta)
        assert result.startswith("---")
        assert result.endswith("---")

    def test_title_in_frontmatter(self):
        meta = BookMetadata(title="Deep Learning", creator="LeCun")
        result = self.conv._build_frontmatter(meta)
        assert 'title: "Deep Learning"' in result

    def test_author_in_frontmatter(self):
        meta = BookMetadata(title="X", creator="Jane Doe")
        result = self.conv._build_frontmatter(meta)
        assert 'author: "Jane Doe"' in result

    def test_language_in_frontmatter(self):
        meta = BookMetadata(title="X", creator="X", language="zh")
        result = self.conv._build_frontmatter(meta)
        assert 'language: "zh"' in result

    def test_subjects_as_tags(self):
        meta = BookMetadata(title="X", creator="X", subjects=["AI", "ML"])
        result = self.conv._build_frontmatter(meta)
        assert "tags:" in result
        assert '  - "AI"' in result
        assert '  - "ML"' in result

    def test_quotes_in_title_escaped(self):
        meta = BookMetadata(title='Book "Edition"', creator="Author")
        result = self.conv._build_frontmatter(meta)
        assert '\\"Edition\\"' in result

    def test_optional_fields_omitted_when_empty(self):
        meta = BookMetadata(title="X", creator="X", publisher="", description="")
        result = self.conv._build_frontmatter(meta)
        assert "publisher:" not in result
        assert "description:" not in result


# ---------------------------------------------------------------------------
# Chapter detection
# ---------------------------------------------------------------------------


class TestChapterTitle:
    def setup_method(self):
        self.conv = EpubConverter.__new__(EpubConverter)

    def test_detects_h1(self):
        html = "<html><body><h1>Introduction</h1></body></html>"
        assert self.conv._detect_chapter_title(html) == "Introduction"

    def test_detects_h2_when_no_h1(self):
        html = "<html><body><h2>Section One</h2></body></html>"
        assert self.conv._detect_chapter_title(html) == "Section One"

    def test_fallback_to_title_tag(self):
        html = "<html><head><title>Appendix</title></head><body></body></html>"
        assert self.conv._detect_chapter_title(html) == "Appendix"

    def test_returns_empty_on_no_heading(self):
        html = "<html><body><p>No heading here</p></body></html>"
        assert self.conv._detect_chapter_title(html) == ""


# ---------------------------------------------------------------------------
# Table of Contents
# ---------------------------------------------------------------------------


class TestTOC:
    def setup_method(self):
        self.conv = EpubConverter.__new__(EpubConverter)

    def _make_chapters(self, titles: list[str]) -> list[Chapter]:
        return [
            Chapter(title=t, content_html="", spine_order=i, item_id=str(i))
            for i, t in enumerate(titles)
        ]

    def test_toc_contains_all_chapters(self):
        chapters = self._make_chapters(["Intro", "Part One", "Conclusion"])
        toc = self.conv._build_toc(chapters)
        assert "Intro" in toc
        assert "Part One" in toc
        assert "Conclusion" in toc

    def test_toc_numbered(self):
        chapters = self._make_chapters(["Ch A", "Ch B"])
        toc = self.conv._build_toc(chapters)
        assert "1." in toc
        assert "2." in toc

    def test_empty_chapters_returns_empty(self):
        assert self.conv._build_toc([]) == ""


# ---------------------------------------------------------------------------
# Integration: real EPUB files
# ---------------------------------------------------------------------------


@pytest.mark.skipif(not SAMPLE_EPUBS, reason="No sample EPUBs in input/")
class TestIntegration:
    def test_convert_returns_result(self):
        conv = EpubConverter(SAMPLE_EPUBS[0])
        result = conv.convert()
        assert result.markdown
        assert result.chapter_count > 0

    def test_frontmatter_in_output(self):
        conv = EpubConverter(SAMPLE_EPUBS[0])
        result = conv.convert()
        assert result.markdown.startswith("---")

    def test_no_style_tags_in_output(self):
        conv = EpubConverter(SAMPLE_EPUBS[0])
        result = conv.convert()
        assert "<style>" not in result.markdown

    def test_no_script_tags_in_output(self):
        conv = EpubConverter(SAMPLE_EPUBS[0])
        result = conv.convert()
        assert "<script>" not in result.markdown

    def test_no_control_characters(self):
        conv = EpubConverter(SAMPLE_EPUBS[0])
        result = conv.convert()
        assert not any(
            c in result.markdown
            for c in ["\x00", "\x01", "\x1f", "\x7f"]
        )

    def test_metadata_title_not_empty(self):
        conv = EpubConverter(SAMPLE_EPUBS[0])
        result = conv.convert()
        assert result.metadata.title and result.metadata.title != ""

    def test_output_is_utf8_compatible(self):
        conv = EpubConverter(SAMPLE_EPUBS[0])
        result = conv.convert()
        # Should not raise
        result.markdown.encode("utf-8")
