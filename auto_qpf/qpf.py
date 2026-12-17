"""The qpfile: one "<frame> K" line per chapter start, so the encoder puts a keyframe on each chapter.

build_qpf is the main entry point. QpfGenerator is the 0.2 API, kept working on top of the same functions.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from pymediainfo import MediaInfo

from auto_qpf import media
from auto_qpf.chapters import Chapter, read_chapter_file, resolve_chapters, to_ogm
from auto_qpf.enums import ChapterType
from auto_qpf.generate_chapters import ChapterGenerator
from auto_qpf.qpf_exceptions import (
    ChapterIndexError,
    ImproperChapterError,
    NoChapterDataError,
)

__all__ = [
    "CHAPTER_FILE_SUFFIXES",
    "ChapterGenerator",
    "ChapterIndexError",
    "FrameRate",
    "ImproperChapterError",
    "NoChapterDataError",
    "Qpf",
    "QpfGenerator",
    "build_qpf",
    "frame_numbers",
    "qpf_text",
]

FrameRate = int | float | Fraction

CHAPTER_FILE_SUFFIXES = frozenset({".txt", ".xml", ".ogm"})

ALL_TYPES = frozenset(ChapterType)


def frame_numbers(chapters: Iterable[Chapter], fps: FrameRate) -> list[int]:
    """Each chapter start's frame (start in seconds x fps, rounded as MeGUI does), sorted, without duplicates."""
    rate = Fraction(fps)
    return sorted({round(Fraction(c.start_ms, 1000) * rate) for c in chapters})


def qpf_text(frames: Iterable[int]) -> str:
    return "".join(f"{frame} K\n" for frame in frames)


@dataclass(frozen=True, slots=True)
class Qpf:
    chapters: tuple[Chapter, ...]
    frames: tuple[int, ...]
    fps: Fraction

    def qpf_text(self) -> str:
        return qpf_text(self.frames)

    def ogm_text(self) -> str:
        return to_ogm(self.chapters)


def _is_chapter_file(path: Path) -> bool:
    return path.suffix.lower() in CHAPTER_FILE_SUFFIXES


def _chapter_file_chapters(path: Path) -> list[Chapter]:
    chapters = read_chapter_file(path)
    if not chapters:
        raise NoChapterDataError(f"No chapters could be read from {path.name}")
    return chapters


def _media_chapters(info: MediaInfo, name: str, chunk_percent: float, keep: Iterable[ChapterType]) -> list[Chapter]:
    found = media.chapters_from_media_info(info)
    duration = media.duration_ms(info)
    if not found and duration is None:
        raise NoChapterDataError(f"{name} has no chapters and no runtime to generate them from")
    return resolve_chapters(found, duration, chunk_percent, keep)


def build_qpf(
    file_input: Path | str,
    fps: FrameRate | None = None,
    *,
    chunk_percent: float = 5.0,
    keep: Iterable[ChapterType] = ALL_TYPES,
    parse_speed: float = 0.1,
) -> Qpf:
    """The chapters and qpfile frames for a media file or a chapter file (.txt / .ogm OGM text, .xml Matroska).

    A media file's own chapters are used when their type is in keep (numbered ones renamed Chapter 01, ...);
    otherwise, or when it has none, chapters are generated every chunk_percent of its runtime. fps defaults to the
    media file's frame rate; a chapter file needs it given. Nothing is written: use Qpf.qpf_text / Qpf.ogm_text.

    Raises NoChapterDataError when a chapter file has no chapters or a media file has neither chapters nor a
    runtime, and ValueError when no frame rate is given or found.
    """
    path = Path(file_input)
    if _is_chapter_file(path):
        if fps is None:
            raise ValueError("fps is required for a chapter file")
        chapters, rate = _chapter_file_chapters(path), Fraction(fps)
    else:
        info = media.parse(path, parse_speed)
        chapters = _media_chapters(info, path.name, chunk_percent, keep)
        rate = Fraction(fps) if fps is not None else media.frame_rate(info)
        if rate is None:
            raise ValueError(f"No frame rate given and none found in {path.name}")
    return Qpf(tuple(chapters), tuple(frame_numbers(chapters, rate)), rate)


class QpfGenerator:
    """The 0.2 API: writes the qpfile (and, for a media file, an OGM chapter file beside it).

    New code should use build_qpf, which returns the chapters and frames and writes nothing.
    """

    __slots__ = ()

    def generate_qpf(
        self,
        file_input: Path | str,
        file_output: Path | str | None = None,
        write_to_disk: bool = True,
        fps: FrameRate = 23.976,
        auto_detect_fps: bool = True,
        generate_chapters: bool = True,
        generated_chapter_chunks: float = 5.0,
    ) -> Path | list[int]:
        """Make the qpfile for a media file or an OGM / Matroska XML chapter file.

        Args:
            file_input: Media file or chapter file.
            file_output: The qpfile. Defaults to the input's path with a .qpf suffix.
            write_to_disk: Write the qpfile and return its path; otherwise return the frame numbers.
            fps: Frame rate, used for chapter files, and for media files when auto_detect_fps is off or finds none.
            auto_detect_fps: Use a media file's own frame rate.
            generate_chapters: For a media file, write "<qpf stem>_chapters.txt" next to the qpfile with the
                chapters used: its named or numbered chapters (numbered ones renamed Chapter 01, ...), or ones
                generated every generated_chapter_chunks percent of the runtime when it has none or only tagged
                ones. Off: the media file's chapter starts as they are, NoChapterDataError when it has none.
            generated_chapter_chunks: Percentage of the runtime between generated chapters.
        """
        file_input = Path(file_input)
        file_output = Path(file_output) if file_output else file_input.with_suffix(".qpf")

        if _is_chapter_file(file_input):
            chapters, rate = _chapter_file_chapters(file_input), Fraction(fps)
        else:
            info = media.parse(file_input)
            rate = (media.frame_rate(info) if auto_detect_fps else None) or Fraction(fps)
            if generate_chapters:
                keep = (ChapterType.NAMED, ChapterType.NUMBERED)
                chapters = _media_chapters(info, file_input.name, generated_chapter_chunks, keep)
                chapters_out = file_output.with_name(file_output.stem + "_chapters.txt")
                chapters_out.write_text(to_ogm(chapters), encoding="utf-8")
            else:
                chapters = media.chapters_from_media_info(info)
                if not chapters:
                    raise NoChapterDataError("Input file has no chapter data")

        frames = frame_numbers(chapters, rate)
        if not write_to_disk:
            return frames
        file_output.write_text(qpf_text(frames), encoding="utf-8")
        return file_output
