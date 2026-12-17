# Changelog

## [0.3.0] - 12-17-26

### Fixed

- Generated chapters were misplaced: the chapter at the first interval was skipped and a chapter was added at the very
  end of the file (5%: 0, 10, 15 ... 100% instead of 0, 5, 10 ... 95%).
- A transport stream's program (a MediaInfo menu with no chapters) raised a bare `ValueError`; chapters are now
  generated for it.
- Chapter names in several languages (`en:Credits - de:Abspann`) kept the second language; only the first is kept.
- A name that merely contains "Chapter N" (`Chapter 1 - The Beginning`) was treated as numbered and renamed. Chapters
  are numbered only when every name is `Chapter N`, and tagged only when every name is a timestamp.
- OGM chapter files with blank lines, a BOM, CRLF line ends or lines out of order failed to read.
- NTSC frame rates that MediaInfo gives rounded (`23.976`) are used exactly (24000/1001).

### Added

- `build_qpf()`: the chapters, frames and frame rate for a media or chapter file, without writing anything.
- Plain-data helpers: `Chapter`, `parse_ogm`, `parse_xml`, `read_chapter_file`, `to_ogm`, `classify`, `clean_name`,
  `evenly_spaced_chapters`, `resolve_chapters`, `frame_numbers`, `qpf_text`.
- Matroska XML chapter files (`.xml`) as input.
- Type hints throughout (`py.typed`), tests, and CI that publishes to PyPI on a version tag (`0.3.0`).

### Changed

- Python 3.11 or newer.
- qpfile frames are sorted and without duplicates.
- The Windows long-path warning printed to stdout is gone (`auto_qpf.long_path` removed).
- `ChapterIndexError` is no longer raised; it is still importable.
- `QpfGenerator` and `ChapterGenerator` keep their 0.2 signatures and are built on the new functions.
