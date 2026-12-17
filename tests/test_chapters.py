from fractions import Fraction

import pytest

from auto_qpf import (
    Chapter,
    ChapterType,
    ImproperChapterError,
    classify,
    clean_name,
    evenly_spaced_chapters,
    format_timestamp,
    frame_numbers,
    parse_ogm,
    parse_timestamp,
    parse_xml,
    qpf_text,
    resolve_chapters,
    to_ogm,
)


@pytest.mark.parametrize(
    ("text", "ms"),
    [
        ("00:00:00.000", 0),
        ("01:02:03.456", 3_723_456),
        ("00:01:15.042000000", 75_042),
        ("00:00:01.9996", 2000),
        ("0:5:7", 307_000),
        ("00:00:01,5", 1500),
    ],
)
def test_parse_timestamp(text: str, ms: int) -> None:
    assert parse_timestamp(text) == ms


def test_parse_timestamp_rejects_garbage() -> None:
    with pytest.raises(ValueError):
        parse_timestamp("Chapter 1")


def test_format_timestamp_round_trips() -> None:
    assert format_timestamp(3_723_456) == "01:02:03.456"
    assert parse_timestamp(format_timestamp(5_999_999)) == 5_999_999


@pytest.mark.parametrize(
    ("raw", "name"),
    [
        ("en:Opening", "Opening"),
        ("en:The Heist: Part 2", "The Heist: Part 2"),
        ("en:Credits - de:Abspann", "Credits"),
        ("en-US:Opening", "Opening"),
        (":en:en:Opening", "Opening"),
        ("Act: One", "Act: One"),
        ("Rock - Paper", "Rock - Paper"),
        ("en:Rock - Paper", "Rock - Paper"),
        ("- Intro", "Intro"),
        ("en:", ""),
    ],
)
def test_clean_name(raw: str, name: str) -> None:
    assert clean_name(raw) == name


def test_evenly_spaced_chapters_start_at_zero_and_stop_before_the_end() -> None:
    chapters = evenly_spaced_chapters(6_000_000, 5.0)  # 100 minutes
    assert len(chapters) == 20
    assert [c.start_ms for c in chapters[:3]] == [0, 300_000, 600_000]
    assert chapters[-1].start_ms == 5_700_000
    assert chapters[0].name == "Chapter 01" and chapters[-1].name == "Chapter 20"


def test_evenly_spaced_chapters_uneven_percentage() -> None:
    chapters = evenly_spaced_chapters(100_000, 30.0)
    assert [c.start_ms for c in chapters] == [0, 30_000, 60_000]


@pytest.mark.parametrize("bad", [0, -5, 101])
def test_evenly_spaced_chapters_rejects_bad_percent(bad: float) -> None:
    with pytest.raises(ValueError):
        evenly_spaced_chapters(1000, bad)


def test_classify() -> None:
    assert classify([]) is None
    assert classify([Chapter(0, "00:00:00.000"), Chapter(1, "00:00:00.001")]) is ChapterType.TAGGED
    assert classify([Chapter(0, "Chapter 1"), Chapter(1, "chapter02"), Chapter(2, "")]) is ChapterType.NUMBERED
    assert classify([Chapter(0, "Chapter 1 - The Beginning"), Chapter(1, "Chapter 2")]) is ChapterType.NAMED


def test_resolve_chapters() -> None:
    numbered = [Chapter(0, "Chapter 3"), Chapter(1000, "Chapter 4")]
    assert [c.name for c in resolve_chapters(numbered, 2000)] == ["Chapter 01", "Chapter 02"]
    tagged = [Chapter(0, "00:00:00.000"), Chapter(1000, "00:00:01.000")]
    generated = resolve_chapters(tagged, 10_000, 50.0, keep=[ChapterType.NAMED])
    assert [c.start_ms for c in generated] == [0, 5000]
    with pytest.raises(ValueError):
        resolve_chapters([], None)


def test_parse_ogm_is_tolerant() -> None:
    text = (
        "\ufeffCHAPTER02=00:01:00.000\r\n\r\nCHAPTER01=00:00:00.000\r\n"
        "CHAPTER01NAME=Start\r\n; a comment\r\nCHAPTER02NAME=Middle\r\nCHAPTER03=bogus\r\n"
    )
    assert parse_ogm(text) == [Chapter(0, "Start"), Chapter(60_000, "Middle")]


def test_parse_xml_skips_hidden_and_disabled() -> None:
    xml = """<Chapters><EditionEntry>
      <ChapterAtom><ChapterTimeStart>00:00:10.000000000</ChapterTimeStart>
        <ChapterDisplay><ChapterString>B</ChapterString></ChapterDisplay></ChapterAtom>
      <ChapterAtom><ChapterTimeStart>00:00:00.000000000</ChapterTimeStart>
        <ChapterDisplay><ChapterString>A</ChapterString></ChapterDisplay></ChapterAtom>
      <ChapterAtom><ChapterFlagHidden>1</ChapterFlagHidden><ChapterTimeStart>00:00:05</ChapterTimeStart></ChapterAtom>
      <ChapterAtom><ChapterFlagEnabled>0</ChapterFlagEnabled><ChapterTimeStart>00:00:06</ChapterTimeStart></ChapterAtom>
    </EditionEntry></Chapters>"""
    assert parse_xml(xml) == [Chapter(0, "A"), Chapter(10_000, "B")]


def test_parse_xml_malformed() -> None:
    with pytest.raises(ImproperChapterError):
        parse_xml("<Chapters><EditionEntry>")


def test_to_ogm_names_unnamed_chapters() -> None:
    assert to_ogm([Chapter(0), Chapter(1500, "Two")]) == (
        "CHAPTER01=00:00:00.000\nCHAPTER01NAME=Chapter 01\nCHAPTER02=00:00:01.500\nCHAPTER02NAME=Two\n"
    )
    assert parse_ogm(to_ogm([Chapter(0, "A"), Chapter(1500, "B")])) == [Chapter(0, "A"), Chapter(1500, "B")]


def test_frame_numbers_exact_ntsc() -> None:
    ntsc = Fraction(24000, 1001)
    assert frame_numbers([Chapter(10_800_000)], ntsc) == [258_941]  # 259200000 / 1001 = 258941.06
    assert frame_numbers([Chapter(0), Chapter(1000), Chapter(1001)], ntsc) == [0, 24]


def test_qpf_text() -> None:
    assert qpf_text([0, 24, 1000]) == "0 K\n24 K\n1000 K\n"
