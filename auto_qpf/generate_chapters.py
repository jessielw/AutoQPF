"""The 0.2 chapter API, kept working on top of auto_qpf.chapters and auto_qpf.media."""

from pathlib import Path

from pymediainfo import MediaInfo

from auto_qpf import media
from auto_qpf.chapters import resolve_chapters, to_ogm
from auto_qpf.enums import ChapterType
from auto_qpf.qpf_exceptions import NoChapterDataError

__all__ = ["ChapterGenerator"]


class ChapterGenerator:
    __slots__ = ()

    def generate_ogm_chapters(
        self,
        media_info_obj: MediaInfo,
        output_path: Path | str,
        chapter_chunks: float = 5.0,
        extract_tagged: bool = True,
        extract_named: bool = True,
        extract_numbered: bool = True,
        write_to_file: bool = True,
    ) -> Path | str:
        """OGM chapters for a media file: its own chapters, or numbered ones every chapter_chunks percent of the
        runtime when it has none or their type is not wanted.

        Args:
            media_info_obj: MediaInfo.parse() of the media file.
            output_path: The OGM .txt file (unused when write_to_file is False).
            chapter_chunks: Percentage of the runtime between generated chapters.
            extract_tagged: Keep chapters whose names are timestamps.
            extract_named: Keep named chapters.
            extract_numbered: Keep "Chapter N" chapters (renamed Chapter 01, Chapter 02, ...).
            write_to_file: Write the file and return its path; otherwise return the text.
        """
        keep = [
            kind
            for kind, wanted in (
                (ChapterType.TAGGED, extract_tagged),
                (ChapterType.NAMED, extract_named),
                (ChapterType.NUMBERED, extract_numbered),
            )
            if wanted
        ]
        found = media.chapters_from_media_info(media_info_obj)
        duration = media.duration_ms(media_info_obj)
        if not found and duration is None:
            raise NoChapterDataError("Input has no chapters and no runtime to generate them from")
        content = to_ogm(resolve_chapters(found, duration, chapter_chunks, keep))
        if not write_to_file:
            return content
        output_path = Path(output_path)
        output_path.write_text(content, encoding="utf-8")
        return output_path
