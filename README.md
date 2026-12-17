# AutoQPF

Makes qpfiles for x264/x265: one `<frame> K` line per chapter start, so the encoder puts a keyframe on every chapter.
Reads a media file's chapters (through MediaInfo) or a chapter file, and generates evenly spaced chapters when there
are none.

## Installation

```bash
pip install autoqpf
```

Requires Python 3.11+. MediaInfo comes with `pymediainfo` on Windows and macOS; on Linux install `libmediainfo`.

## Quick start

```python
from pathlib import Path

from auto_qpf import build_qpf

result = build_qpf("movie.mkv")  # frame rate from the file
Path("movie.qpf").write_text(result.qpf_text())
Path("movie_chapters.txt").write_text(result.ogm_text())  # the chapters the qpfile was made from

print(result.fps, result.frames, result.chapters)
```

`build_qpf` writes nothing; it returns a `Qpf` with `chapters`, `frames` and `fps`.

### Inputs

| Input                                | Chapters used                                                                               |
| ------------------------------------ | ------------------------------------------------------------------------------------------- |
| Media file with named chapters       | As they are, language prefixes (`en:`) removed                                              |
| Media file with "Chapter N" chapters | Renamed Chapter 01, Chapter 02, ...                                                         |
| Media file with timestamp names      | As they are                                                                                 |
| Media file without chapters (or TS)  | Generated every `chunk_percent` of the runtime: 5% gives 0, 5, 10 ... 95%                   |
| `.txt` / `.ogm` OGM chapter file     | As they are (`fps` required)                                                                |
| `.xml` Matroska chapter file         | First edition, hidden and disabled chapters skipped (`fps` required)                        |

### Options

```python
from fractions import Fraction

from auto_qpf import ChapterType, build_qpf

build_qpf("movie.mkv", Fraction(24000, 1001))  # exact rate instead of MediaInfo's
build_qpf("movie.mkv", chunk_percent=10)  # generated chapters every 10%
build_qpf("movie.mkv", keep=[ChapterType.NAMED])  # replace numbered and tagged chapters with generated ones
build_qpf("chapters.xml", 23.976)  # a chapter file needs the frame rate
```

### Errors

- `NoChapterDataError`: a chapter file with no chapters, or a media file with neither chapters nor a runtime.
- `ImproperChapterError`: a malformed Matroska XML chapter file.
- `ValueError`: no frame rate given and none found.

## Working with chapters directly

```python
from auto_qpf import Chapter, evenly_spaced_chapters, frame_numbers, qpf_text, read_chapter_file, to_ogm

chapters = read_chapter_file("chapters.xml")  # [Chapter(start_ms=0, name='Opening'), ...]
chapters = evenly_spaced_chapters(duration_ms=6_000_000, chunk_percent=5.0)
print(to_ogm(chapters))
print(qpf_text(frame_numbers(chapters, 23.976)))
```

Also: `parse_ogm`, `parse_xml`, `classify`, `clean_name`, `resolve_chapters`, `parse_timestamp`, `format_timestamp`,
and `auto_qpf.media` for MediaInfo (`chapters_from_media_info`, `duration_ms`, `frame_rate`).

## 0.2 API

`QpfGenerator().generate_qpf(...)` and `ChapterGenerator().generate_ogm_chapters(...)` keep their 0.2 signatures
and still write files. See [CHANGELOG.md](CHANGELOG.md) for what changed in 0.3.0.

## Releasing

Bump `__version__` in `auto_qpf/__init__.py`, add a CHANGELOG entry, commit, then push a matching tag:

```bash
git tag 0.3.0 && git push origin main 0.3.0
```

CI runs the tests and publishes to PyPI through trusted publishing.

## License

MIT, see [LICENSE](LICENSE).
