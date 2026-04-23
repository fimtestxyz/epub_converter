"""
EpubConverter: Converts EPUB files to structured Markdown with YAML frontmatter.

Handles:
- Metadata extraction (title, creator, language) from OPF
- Spine-ordered chapter processing
- HTML sanitization (strips style/script/inline CSS)
- ATX-style headers
- YAML frontmatter for PageIndex compatibility
- Relative image path handling
- Nested chapter structure
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import ebooklib
from bs4 import BeautifulSoup, Tag
from ebooklib import epub
from markdownify import markdownify as md

logger = logging.getLogger(__name__)

# Tags to fully remove (along with their content)
STRIP_TAGS = {"style", "script", "head"}

# Tags to unwrap (keep content, remove the tag wrapper)
UNWRAP_TAGS = {"span", "div", "section", "article", "figure"}

# Semantic tags to preserve
PRESERVE_TAGS = {"b", "strong", "i", "em", "a", "code", "pre", "blockquote", "sup", "sub"}


@dataclass
class BookMetadata:
    title: str = "Untitled"
    creator: str = "Unknown"
    language: str = "en"
    identifier: str = ""
    publisher: str = ""
    description: str = ""
    subjects: list[str] = field(default_factory=list)


@dataclass
class Chapter:
    title: str
    content_html: str
    spine_order: int
    item_id: str


@dataclass
class ConversionResult:
    metadata: BookMetadata
    markdown: str
    chapters: list[str]
    image_count: int
    chapter_count: int


class EpubConverter:
    """
    Converts an EPUB file to Markdown with YAML frontmatter.

    Usage:
        converter = EpubConverter("/path/to/book.epub")
        result = converter.convert()
        print(result.markdown)
    """

    def __init__(self, epub_path: str | Path, base_image_dir: str = "images") -> None:
        self.epub_path = Path(epub_path)
        self.base_image_dir = base_image_dir
        self._book: Optional[epub.EpubBook] = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def convert(self) -> ConversionResult:
        """
        Main entry point. Returns a ConversionResult containing the full
        YAML-frontmatter + Markdown string plus metadata.
        """
        if not self.epub_path.exists():
            raise FileNotFoundError(f"EPUB not found: {self.epub_path}")
        if self.epub_path.suffix.lower() != ".epub":
            raise ValueError(f"File is not an EPUB: {self.epub_path}")

        logger.info("Loading EPUB: %s", self.epub_path)
        self._book = epub.read_epub(str(self.epub_path))

        metadata = self._extract_metadata()
        chapters = self._extract_chapters()

        md_chapters: list[str] = []
        image_count = 0
        for chapter in chapters:
            converted, imgs = self._chapter_to_markdown(chapter)
            if converted.strip():
                md_chapters.append(converted)
                image_count += imgs

        frontmatter = self._build_frontmatter(metadata)
        toc = self._build_toc(chapters)
        body = "\n\n---\n\n".join(md_chapters)
        full_markdown = f"{frontmatter}\n\n{toc}\n\n{body}\n"

        return ConversionResult(
            metadata=metadata,
            markdown=full_markdown,
            chapters=md_chapters,
            image_count=image_count,
            chapter_count=len(md_chapters),
        )

    # ------------------------------------------------------------------
    # Metadata
    # ------------------------------------------------------------------

    def _extract_metadata(self) -> BookMetadata:
        book = self._book
        meta = BookMetadata()

        def _get(namespace: str, name: str) -> str:
            values = book.get_metadata(namespace, name)
            if values:
                raw = values[0]
                # ebooklib returns either a string or a (value, attrs) tuple
                return raw[0] if isinstance(raw, tuple) else str(raw)
            return ""

        meta.title = _get("DC", "title") or "Untitled"
        meta.creator = _get("DC", "creator") or "Unknown"
        meta.language = _get("DC", "language") or "en"
        meta.identifier = _get("DC", "identifier")
        meta.publisher = _get("DC", "publisher")
        meta.description = _get("DC", "description")

        subjects_raw = book.get_metadata("DC", "subject")
        meta.subjects = [
            (s[0] if isinstance(s, tuple) else str(s)) for s in subjects_raw
        ]

        logger.debug("Metadata: %s", meta)
        return meta

    # ------------------------------------------------------------------
    # Spine / Chapter extraction
    # ------------------------------------------------------------------

    def _extract_chapters(self) -> list[Chapter]:
        """
        Extracts chapters in the linear spine order defined by the EPUB.
        Skips non-document items (images, CSS, fonts, etc.).
        """
        book = self._book
        chapters: list[Chapter] = []
        spine_order = 0

        for item_id, _linear in book.spine:
            item = book.get_item_with_id(item_id)
            if item is None or item.get_type() != ebooklib.ITEM_DOCUMENT:
                continue

            try:
                raw_html = item.get_content().decode("utf-8", errors="replace")
            except Exception as exc:
                logger.warning("Could not decode item %s: %s", item_id, exc)
                continue

            title = self._detect_chapter_title(raw_html) or f"Chapter {spine_order + 1}"
            chapters.append(
                Chapter(
                    title=title,
                    content_html=raw_html,
                    spine_order=spine_order,
                    item_id=item_id,
                )
            )
            spine_order += 1

        logger.info("Extracted %d chapters from spine", len(chapters))
        return chapters

    def _detect_chapter_title(self, html: str) -> str:
        """
        Attempts to extract a title from the first heading tag.
        Falls back to the <title> tag.
        """
        soup = BeautifulSoup(html, "html.parser")
        for tag_name in ("h1", "h2", "h3", "title"):
            tag = soup.find(tag_name)
            if tag and tag.get_text(strip=True):
                return tag.get_text(strip=True)
        return ""

    # ------------------------------------------------------------------
    # HTML Sanitization
    # ------------------------------------------------------------------

    def _sanitize_html(self, html: str) -> str:
        """
        Strips unwanted tags/attributes and normalises the HTML for
        clean Markdown conversion.
        """
        soup = BeautifulSoup(html, "html.parser")

        # 1. Remove entire tag blocks (style, script, head)
        for tag_name in STRIP_TAGS:
            for tag in soup.find_all(tag_name):
                tag.decompose()

        # 2. Strip all inline style/class attributes
        for tag in soup.find_all(True):
            tag.attrs = {
                k: v
                for k, v in tag.attrs.items()
                if k in {"href", "src", "alt", "id", "name", "type"}
            }

        # 3. Fix relative image src paths
        for img in soup.find_all("img"):
            src: str = img.get("src", "")
            if src and not src.startswith(("http://", "https://", "data:")):
                # Normalise to bare filename under base_image_dir
                img_name = Path(src).name
                img["src"] = f"{self.base_image_dir}/{img_name}"

        return str(soup)

    # ------------------------------------------------------------------
    # Markdown Conversion
    # ------------------------------------------------------------------

    def _chapter_to_markdown(self, chapter: Chapter) -> tuple[str, int]:
        """
        Converts a single chapter's HTML to Markdown.
        Returns (markdown_string, image_count).
        """
        clean_html = self._sanitize_html(chapter.content_html)

        # Count images before conversion
        soup = BeautifulSoup(clean_html, "html.parser")
        image_count = len(soup.find_all("img"))

        # Use markdownify for conversion
        markdown = md(
            clean_html,
            heading_style="ATX",       # Use # ## ### style headers
            bullets="-",               # Use - for unordered lists
            strip=["style", "script"], # Extra safety strip
            newline_style="backslash", # Handle line breaks
        )

        # Post-processing cleanup
        markdown = self._clean_markdown(markdown)

        return markdown, image_count

    def _clean_markdown(self, text: str) -> str:
        """
        Post-processes converted Markdown to remove artefacts.
        """
        # Collapse 3+ consecutive blank lines into 2
        text = re.sub(r"\n{3,}", "\n\n", text)

        # Remove trailing whitespace on each line
        text = "\n".join(line.rstrip() for line in text.splitlines())

        # Remove non-printable control characters (except \n \t)
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)

        return text.strip()

    # ------------------------------------------------------------------
    # YAML Frontmatter
    # ------------------------------------------------------------------

    def _build_frontmatter(self, meta: BookMetadata) -> str:
        """
        Generates a YAML frontmatter block compatible with PageIndex.
        """
        def _escape(value: str) -> str:
            return value.replace('"', '\\"')

        lines = [
            "---",
            f'title: "{_escape(meta.title)}"',
            f'author: "{_escape(meta.creator)}"',
            f'language: "{meta.language}"',
        ]
        if meta.publisher:
            lines.append(f'publisher: "{_escape(meta.publisher)}"')
        if meta.identifier:
            lines.append(f'identifier: "{_escape(meta.identifier)}"')
        if meta.subjects:
            lines.append("tags:")
            for subject in meta.subjects:
                lines.append(f'  - "{_escape(subject)}"')
        if meta.description:
            # Truncate long descriptions
            desc = meta.description[:500].replace('"', '\\"').replace("\n", " ")
            lines.append(f'description: "{desc}"')
        lines.append("---")
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Table of Contents
    # ------------------------------------------------------------------

    def _build_toc(self, chapters: list[Chapter]) -> str:
        """
        Generates a Markdown table of contents from chapter titles.
        """
        if not chapters:
            return ""

        lines = ["## Table of Contents\n"]
        for i, chapter in enumerate(chapters, 1):
            anchor = re.sub(r"[^a-z0-9-]", "", chapter.title.lower().replace(" ", "-"))
            lines.append(f"{i}. [{chapter.title}](#{anchor})")
        return "\n".join(lines)
