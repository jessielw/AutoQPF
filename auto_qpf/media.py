"""A media file's chapters, runtime and frame rate, through pymediainfo. The only module that reads MediaInfo."""

import re
from fractions import Fraction
from pathlib import Path

from pymediainfo import MediaInfo

from auto_qpf.chapters import Chapter, clean_name

__all__ = ["chapters_from_media_info", "duration_ms", "frame_rate", "parse"]

# pymediainfo turns MediaInfo's "00:05:12.345" chapter keys into "00_05_12345"
_MENU_KEY = re.compile(r"_?(\d+)_(\d{2})_(\d{2})_?(\d{3})")

# MediaInfo often gives NTSC rates only rounded ("23.976"); these are snapped to the exact n*1000/1001
_NTSC_BASES = (24, 30, 48, 60, 120, 240)


def parse(path: Path | str, parse_speed: float = 0.1) -> MediaInfo:
    return MediaInfo.parse(str(path), parse_speed=parse_speed)


def chapters_from_media_info(media_info: MediaInfo) -> list[Chapter]:
    """The chapters of the first menu track that has any, names cleaned of language prefixes, in start order.

    Empty when there are none, including a transport stream's program, which MediaInfo lists as a menu without
    chapters.
    """
    for track in media_info.menu_tracks:
        found: list[Chapter] = []
        for key, value in track.to_data().items():
            m = _MENU_KEY.fullmatch(key)
            if m:
                hours, minutes, seconds, millis = map(int, m.groups())
                ms = ((hours * 60 + minutes) * 60 + seconds) * 1000 + millis
                found.append(Chapter(ms, clean_name(str(value))))
        if found:
            return sorted(found, key=lambda c: c.start_ms)
    return []


def duration_ms(media_info: MediaInfo) -> float | None:
    """The runtime in milliseconds: the container's, else the first video track's. None when neither is known."""
    for tracks in (media_info.general_tracks, media_info.video_tracks):
        if tracks and tracks[0].duration:
            try:
                value = float(tracks[0].duration)
            except (TypeError, ValueError):
                continue
            if value > 0:
                return value
    return None


def frame_rate(media_info: MediaInfo) -> Fraction | None:
    """The first video track's frame rate, exact when MediaInfo gives a numerator and denominator, and snapped to
    n*1000/1001 when it gives a rounded NTSC rate. None without a video track or a rate."""
    if not media_info.video_tracks:
        return None
    video = media_info.video_tracks[0]
    num, den = video.frame_rate_num, video.frame_rate_den
    if num and den:
        return Fraction(int(num), int(den))
    if not video.frame_rate:
        return None
    try:
        rate = Fraction(str(video.frame_rate))
    except ValueError:
        return None
    for base in _NTSC_BASES:
        ntsc = Fraction(base * 1000, 1001)
        if abs(rate - ntsc) < Fraction(1, 1000):
            return ntsc
    return rate
