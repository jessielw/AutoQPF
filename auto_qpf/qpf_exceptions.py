class ImproperChapterError(Exception):
    """A chapter file that cannot be read (malformed Matroska XML)."""


class NoChapterDataError(Exception):
    """No chapters to make a qpfile from."""


class ChapterIndexError(Exception):
    """No longer raised (since 0.3.0); kept so existing except clauses still import."""
