"""Real media built once per session with ffmpeg and mkvmerge; tests that need it skip when either is missing."""

import shutil
import subprocess
from pathlib import Path

import pytest

NAMED_XML = """<?xml version="1.0"?>
<Chapters><EditionEntry>
<ChapterAtom><ChapterTimeStart>00:00:00.000000000</ChapterTimeStart>
  <ChapterDisplay><ChapterString>Opening</ChapterString><ChapterLanguage>eng</ChapterLanguage></ChapterDisplay>
</ChapterAtom>
<ChapterAtom><ChapterTimeStart>00:00:30.500000000</ChapterTimeStart>
  <ChapterDisplay><ChapterString>The Heist: Part 2</ChapterString>
    <ChapterLanguage>eng</ChapterLanguage></ChapterDisplay>
</ChapterAtom>
<ChapterAtom><ChapterTimeStart>00:01:15.042000000</ChapterTimeStart>
  <ChapterDisplay><ChapterString>Credits</ChapterString><ChapterLanguage>eng</ChapterLanguage></ChapterDisplay>
  <ChapterDisplay><ChapterString>Abspann</ChapterString><ChapterLanguage>ger</ChapterLanguage></ChapterDisplay>
</ChapterAtom>
</EditionEntry></Chapters>
"""

NUMBERED_OGM = (
    "CHAPTER01=00:00:00.000\nCHAPTER01NAME=Chapter 1\n"
    "CHAPTER02=00:00:40.000\nCHAPTER02NAME=Chapter 2\n"
    "CHAPTER03=00:01:20.000\nCHAPTER03NAME=Chapter 3\n"
)

TAGGED_OGM = "CHAPTER01=00:00:00.000\nCHAPTER01NAME=00:00:00.000\nCHAPTER02=00:00:50.000\nCHAPTER02NAME=00:00:50.000\n"


def _run(*args: str | Path) -> None:
    subprocess.run([str(a) for a in args], check=True, capture_output=True)


@pytest.fixture(scope="session")
def media_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    if not (shutil.which("ffmpeg") and shutil.which("mkvmerge")):
        pytest.skip("ffmpeg and mkvmerge are needed to build test media")
    d = tmp_path_factory.mktemp("media")
    base = d / "base.mkv"
    _run(
        "ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=160x90:rate=24000/1001",
        "-t", "120", "-c:v", "libx264", "-preset", "ultrafast", base,
    )  # fmt: skip
    (d / "named.xml").write_text(NAMED_XML, encoding="utf-8")
    (d / "numbered.txt").write_text(NUMBERED_OGM, encoding="utf-8")
    (d / "tagged.txt").write_text(TAGGED_OGM, encoding="utf-8")
    for name, chapters in (("named", "named.xml"), ("numbered", "numbered.txt"), ("tagged", "tagged.txt")):
        _run("mkvmerge", "-q", "-o", d / f"{name}.mkv", "--chapters", d / chapters, base)
    _run("ffmpeg", "-v", "error", "-y", "-i", d / "named.mkv", "-c", "copy", d / "named.mp4")
    _run("ffmpeg", "-v", "error", "-y", "-i", base, "-c", "copy", d / "plain.ts")
    return d
