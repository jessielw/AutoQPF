"""Against real files built by conftest (MediaInfo's own output, not a mock)."""

from fractions import Fraction
from pathlib import Path

import pytest
from pymediainfo import MediaInfo

from auto_qpf import Chapter, ChapterGenerator, NoChapterDataError, QpfGenerator, build_qpf, media

NTSC = Fraction(24000, 1001)


def test_named_mkv(media_dir: Path) -> None:
    info = media.parse(media_dir / "named.mkv")
    assert media.chapters_from_media_info(info) == [
        Chapter(0, "Opening"),
        Chapter(30_500, "The Heist: Part 2"),
        Chapter(75_042, "Credits"),
    ]
    assert media.frame_rate(info) == NTSC
    assert media.duration_ms(info) == pytest.approx(120_000, abs=50)


def test_mp4_chapters(media_dir: Path) -> None:
    chapters = media.chapters_from_media_info(media.parse(media_dir / "named.mp4"))
    assert [c.start_ms for c in chapters] == [0, 30_500, 75_042]


def test_ts_menu_without_chapters(media_dir: Path) -> None:
    info = media.parse(media_dir / "plain.ts")
    assert info.menu_tracks  # the program shows as a menu ...
    assert media.chapters_from_media_info(info) == []  # ... with no chapters in it
    result = build_qpf(media_dir / "plain.ts", NTSC)
    assert len(result.chapters) == 20 and result.chapters[1].start_ms == pytest.approx(6000, abs=5)


def test_build_qpf_named(media_dir: Path) -> None:
    result = build_qpf(media_dir / "named.mkv")
    assert result.fps == NTSC
    assert result.frames == (0, 731, 1799)
    assert result.qpf_text() == "0 K\n731 K\n1799 K\n"
    assert "CHAPTER03NAME=Credits" in result.ogm_text()


def test_build_qpf_numbered_renames(media_dir: Path) -> None:
    result = build_qpf(media_dir / "numbered.mkv")
    assert [c.name for c in result.chapters] == ["Chapter 01", "Chapter 02", "Chapter 03"]


def test_build_qpf_no_chapters_generates(media_dir: Path) -> None:
    result = build_qpf(media_dir / "base.mkv", chunk_percent=25)
    assert [c.start_ms for c in result.chapters] == pytest.approx([0, 30_000, 60_000, 90_000], abs=5)


def test_build_qpf_chapter_files(media_dir: Path) -> None:
    assert build_qpf(media_dir / "named.xml", NTSC).frames == (0, 731, 1799)
    assert build_qpf(media_dir / "numbered.txt", 24).frames == (0, 960, 1920)
    with pytest.raises(ValueError):
        build_qpf(media_dir / "numbered.txt")


def test_build_qpf_empty_chapter_file(tmp_path: Path) -> None:
    empty = tmp_path / "empty.txt"
    empty.write_text("\n", encoding="utf-8")
    with pytest.raises(NoChapterDataError):
        build_qpf(empty, 24)


# --- the 0.2 API ---------------------------------------------------------------------------------------------------


def test_qpf_generator_writes_qpf_and_chapters(media_dir: Path, tmp_path: Path) -> None:
    out = tmp_path / "chapters.qpf"
    assert QpfGenerator().generate_qpf(media_dir / "named.mkv", out) == out
    assert out.read_text(encoding="utf-8") == "0 K\n731 K\n1799 K\n"
    assert "CHAPTER02NAME=The Heist: Part 2" in (tmp_path / "chapters_chapters.txt").read_text(encoding="utf-8")


def test_qpf_generator_replaces_tagged(media_dir: Path, tmp_path: Path) -> None:
    out = tmp_path / "t.qpf"
    frames = QpfGenerator().generate_qpf(media_dir / "tagged.mkv", out, write_to_disk=False)
    assert isinstance(frames, list) and len(frames) == 20
    assert not out.exists() and (tmp_path / "t_chapters.txt").is_file()


def test_qpf_generator_raw_chapters(media_dir: Path, tmp_path: Path) -> None:
    gen = QpfGenerator()
    assert gen.generate_qpf(media_dir / "tagged.mkv", write_to_disk=False, generate_chapters=False) == [0, 1199]
    with pytest.raises(NoChapterDataError):
        gen.generate_qpf(media_dir / "base.mkv", tmp_path / "x.qpf", generate_chapters=False)


def test_qpf_generator_chapter_file_uses_given_fps(media_dir: Path) -> None:
    assert QpfGenerator().generate_qpf(media_dir / "numbered.txt", write_to_disk=False, fps=25) == [0, 1000, 2000]


def test_chapter_generator(media_dir: Path, tmp_path: Path) -> None:
    info = MediaInfo.parse(str(media_dir / "named.mkv"))
    gen = ChapterGenerator()
    text = gen.generate_ogm_chapters(info, "", write_to_file=False)
    assert isinstance(text, str) and text.startswith("CHAPTER01=00:00:00.000\nCHAPTER01NAME=Opening\n")
    generated = gen.generate_ogm_chapters(info, "", extract_named=False, write_to_file=False)
    assert isinstance(generated, str) and generated.count("NAME=Chapter") == 20
    out = gen.generate_ogm_chapters(info, tmp_path / "c.txt")
    assert out == tmp_path / "c.txt" and out.read_text(encoding="utf-8") == text
