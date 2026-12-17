"""Chapters as plain data: read them from chapter files, classify and clean them, generate evenly spaced ones, and
write them as OGM text.

Nothing here touches MediaInfo: reading a media file's own chapters lives in auto_qpf.media.
"""

import math
import re
import xml.etree.ElementTree as ET
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

from auto_qpf.enums import ChapterType
from auto_qpf.qpf_exceptions import ImproperChapterError

__all__ = [
    "Chapter",
    "classify",
    "clean_name",
    "evenly_spaced_chapters",
    "format_timestamp",
    "numbered",
    "parse_ogm",
    "parse_timestamp",
    "parse_xml",
    "read_chapter_file",
    "resolve_chapters",
    "to_ogm",
]


@dataclass(frozen=True, slots=True)
class Chapter:
    start_ms: int
    name: str = ""

    @property
    def timestamp(self) -> str:
        return format_timestamp(self.start_ms)


# --- timestamps ---------------------------------------------------------------------------------------------------

_TIMESTAMP = re.compile(r"(\d+):(\d{1,2}):(\d{1,2})(?:[.,](\d+))?")


def parse_timestamp(text: str) -> int:
    """HH:MM:SS[.fraction] to milliseconds. The fraction may have any number of digits (Matroska XML uses
    nanoseconds); it is rounded to the nearest millisecond."""
    m = _TIMESTAMP.fullmatch(text.strip())
    if m is None:
        raise ValueError(f"Not a timestamp: {text!r}")
    hours, minutes, seconds, fraction = m.groups()
    ms = (int(hours) * 3600 + int(minutes) * 60 + int(seconds)) * 1000
    if fraction:
        ms += round(int(fraction[:9].ljust(9, "0")) / 1_000_000)
    return ms


def format_timestamp(ms: int) -> str:
    """Milliseconds to HH:MM:SS.mmm."""
    hours, rest = divmod(ms, 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    seconds, millis = divmod(rest, 1000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}.{millis:03d}"


# --- names --------------------------------------------------------------------------------------------------------

_LANG = r"[a-z]{2,3}(?:-[A-Za-z0-9]{2,8})*"
_JUNK = r"[\s:;?!_-]*"
_PREFIX = re.compile(rf"^{_JUNK}((?:{_LANG}:{_JUNK})*)")
_NEXT_LANG = re.compile(rf"\s+-\s+{_LANG}:")


def clean_name(raw: str) -> str:
    """A chapter name without MediaInfo's language prefixes.

    MediaInfo writes "en:Opening", and for a chapter named in several languages "en:Credits - de:Abspann": the
    prefix goes, and only the first language's name is kept. Stray punctuation before the name goes too. Language
    codes are matched in lower case only, so a name such as "Act: One" is left alone.
    """
    m = _PREFIX.match(raw)
    rest = raw[m.end() :] if m else raw
    if m and m.group(1):
        following = _NEXT_LANG.search(rest)
        if following:
            rest = rest[: following.start()]
    return rest.strip()


_NUMBERED_NAME = re.compile(r"chapter\s*\d+", re.IGNORECASE)


def classify(chapters: Sequence[Chapter]) -> ChapterType | None:
    """TAGGED when every name is a timestamp, NUMBERED when every name is "Chapter N" (or empty), NAMED otherwise.
    None when there are no chapters."""
    if not chapters:
        return None
    names = [c.name.strip() for c in chapters]
    if all(_TIMESTAMP.fullmatch(n) for n in names):
        return ChapterType.TAGGED
    if all(not n or _NUMBERED_NAME.fullmatch(n) for n in names):
        return ChapterType.NUMBERED
    return ChapterType.NAMED


def numbered(chapters: Iterable[Chapter]) -> list[Chapter]:
    """The same starts, named Chapter 01, Chapter 02, ..."""
    return [Chapter(c.start_ms, f"Chapter {n:02d}") for n, c in enumerate(chapters, 1)]


# --- generating ---------------------------------------------------------------------------------------------------


def evenly_spaced_chapters(duration_ms: float, chunk_percent: float = 5.0) -> list[Chapter]:
    """Numbered chapters every chunk_percent of the runtime, the first at 0.

    With 5.0 a 100 minute film gets 20 chapters at 0, 5, 10, ... 95 minutes. When the percentage does not divide
    100 the last chapter runs a little longer instead of a short one being added at the very end.
    """
    if not 0 < chunk_percent <= 100:
        raise ValueError(f"chunk_percent must be in (0, 100], got {chunk_percent}")
    if duration_ms <= 0:
        raise ValueError(f"duration_ms must be positive, got {duration_ms}")
    count = max(1, math.floor(100 / chunk_percent + 1e-9))
    return numbered(Chapter(round(duration_ms * i * chunk_percent / 100)) for i in range(count))


def resolve_chapters(
    chapters: Sequence[Chapter],
    duration_ms: float | None,
    chunk_percent: float = 5.0,
    keep: Iterable[ChapterType] = (ChapterType.NAMED, ChapterType.NUMBERED, ChapterType.TAGGED),
) -> list[Chapter]:
    """The chapters to use: the given ones when their type is in keep (numbered ones renamed Chapter 01, ...),
    otherwise evenly spaced ones over duration_ms."""
    kind = classify(chapters)
    if kind is not None and kind in set(keep):
        return numbered(chapters) if kind is ChapterType.NUMBERED else list(chapters)
    if duration_ms is None:
        raise ValueError("No usable chapters and no duration to generate them from")
    return evenly_spaced_chapters(duration_ms, chunk_percent)


# --- chapter files ------------------------------------------------------------------------------------------------

_OGM_LINE = re.compile(r"CHAPTER(\d+)(NAME)?\s*=(.*)", re.IGNORECASE)


def parse_ogm(text: str) -> list[Chapter]:
    """OGM chapter text (CHAPTER01=00:00:00.000 / CHAPTER01NAME=Name), in start order.

    Blank lines, a BOM, CRLF line ends, lines in any order and lines that are not a chapter's are all fine; a
    chapter whose start cannot be read is skipped.
    """
    starts: dict[int, int] = {}
    names: dict[int, str] = {}
    for line in text.lstrip("\ufeff").splitlines():
        m = _OGM_LINE.fullmatch(line.strip())
        if m is None:
            continue
        number, value = int(m.group(1)), m.group(3).strip()
        if m.group(2):
            names[number] = value
            continue
        try:
            starts[number] = parse_timestamp(value)
        except ValueError:
            continue
    return sorted((Chapter(ms, names.get(n, "")) for n, ms in starts.items()), key=lambda c: c.start_ms)


def parse_xml(text: str) -> list[Chapter]:
    """Matroska chapter XML: the first edition's chapters, hidden and disabled ones skipped, each named by its
    first ChapterDisplay."""
    try:
        root = ET.fromstring(text)  # noqa: S314 (a chapter file the caller chose)
    except ET.ParseError as e:
        raise ImproperChapterError(f"Not a Matroska chapter XML file: {e}") from e
    edition = root.find("EditionEntry")
    out: list[Chapter] = []
    for atom in edition.findall("ChapterAtom") if edition is not None else []:
        if (atom.findtext("ChapterFlagHidden") or "0").strip() == "1":
            continue
        if (atom.findtext("ChapterFlagEnabled") or "1").strip() == "0":
            continue
        start = atom.findtext("ChapterTimeStart")
        if not start:
            continue
        try:
            ms = parse_timestamp(start)
        except ValueError:
            continue
        out.append(Chapter(ms, (atom.findtext("ChapterDisplay/ChapterString") or "").strip()))
    return sorted(out, key=lambda c: c.start_ms)


def read_chapter_file(path: Path | str) -> list[Chapter]:
    """A chapter file's chapters: Matroska XML (.xml) or OGM text (anything else). Empty when none could be read."""
    path = Path(path)
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    return parse_xml(text) if path.suffix.lower() == ".xml" else parse_ogm(text)


def to_ogm(chapters: Iterable[Chapter]) -> str:
    """OGM chapter text; a chapter without a name is called Chapter NN."""
    lines: list[str] = []
    for n, c in enumerate(chapters, 1):
        lines.append(f"CHAPTER{n:02d}={c.timestamp}\n")
        lines.append(f"CHAPTER{n:02d}NAME={c.name or f'Chapter {n:02d}'}\n")
    return "".join(lines)
