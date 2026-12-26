import struct
from collections.abc import Iterator
from pathlib import Path
from typing import BinaryIO, ClassVar

import numpy as np

from ...data_types import Float64Array, Int64Array


class Mp4FrameTimes:
    """
    Presentation times of the frames of an MP4 or QuickTime file, read from its sample table without decoding.

    Only the movie header is read, so this takes as long for an hour of video as for a second. Files that keep their
    times elsewhere, such as fragmented ones and other containers, have none to read.
    """

    SUFFIXES: ClassVar[frozenset[str]] = frozenset({".mp4", ".m4v", ".mov"})
    MAXIMUM_HEADER_BYTES: ClassVar[int] = 512 * 1024 * 1024
    # A day and a half at 240 frames per second; a damaged table may claim billions, taking gigabytes to expand.
    MAXIMUM_FRAME_COUNT: ClassVar[int] = 32_000_000
    EMPTY_EDIT: ClassVar[int] = -1

    @classmethod
    def read(cls, path: Path) -> Float64Array | None:
        """
        Read the times of the frames a player shows.

        Parameters
        ----------
        path : Path
            Video file.

        Returns
        -------
        Float64Array | None
            Seconds from the first frame shown, ascending; ``None`` if the file does not say them in a sample table.

        Raises
        ------
        OSError
            If the file cannot be read.
        """
        if path.suffix.lower() not in cls.SUFFIXES:
            return None
        with path.open("rb") as file:
            movie: bytes | None = cls._movie_header(file)
        if movie is None:
            return None
        try:
            return cls._times_of(memoryview(movie))
        except (struct.error, ValueError, LookupError):
            return None

    @classmethod
    def _movie_header(cls, file: BinaryIO) -> bytes | None:
        file_size: int = file.seek(0, 2)
        position: int = 0
        while position + 8 <= file_size:
            _ = file.seek(position)
            header: bytes = file.read(16)
            size, kind = struct.unpack_from(">I4s", header)
            header_size: int = 8
            if size == 1 and len(header) == 16:
                size = struct.unpack_from(">Q", header, 8)[0]
                header_size = 16
            elif size == 0:
                size = file_size - position
            if size < header_size:
                return None
            if kind == b"moov":
                if size > cls.MAXIMUM_HEADER_BYTES:
                    return None
                _ = file.seek(position + header_size)
                return file.read(size - header_size)
            position += size
        return None

    @classmethod
    def _times_of(cls, movie: memoryview) -> Float64Array | None:
        boxes: dict[bytes, memoryview] = dict(cls._boxes(movie))
        if b"mvex" in boxes or b"mvhd" not in boxes:
            return None
        movie_scale: int = cls._time_scale(boxes[b"mvhd"])
        for kind, track in cls._boxes(movie):
            if kind != b"trak":
                continue
            parts: dict[bytes, memoryview] = dict(cls._boxes(track))
            media: dict[bytes, memoryview] = dict(cls._boxes(parts.get(b"mdia", memoryview(b""))))
            if bytes(media.get(b"hdlr", memoryview(b""))[8:12]) != b"vide" or b"minf" not in media:
                continue
            information: dict[bytes, memoryview] = dict(cls._boxes(media[b"minf"]))
            table: dict[bytes, memoryview] = dict(cls._boxes(information.get(b"stbl", memoryview(b""))))
            if b"stts" not in table:
                return None
            shown: Int64Array = np.sort(cls._presentation_times(table))
            scale: int = cls._time_scale(media[b"mdhd"])
            edits: dict[bytes, memoryview] = dict(cls._boxes(parts.get(b"edts", memoryview(b""))))
            if b"elst" in edits:
                edit: tuple[int, int] | None = cls._shown_range(edits[b"elst"], scale, movie_scale)
                if edit is None:
                    return None
                shown = shown[(shown >= edit[0]) & (shown < edit[1])]
            return None if shown.size == 0 else (shown - shown[0]).astype(np.float64) / scale
        return None

    @staticmethod
    def _boxes(content: memoryview) -> Iterator[tuple[bytes, memoryview]]:
        position: int = 0
        while position + 8 <= len(content):
            size, kind = struct.unpack_from(">I4s", content, position)
            header_size: int = 8
            if size == 1:
                size = struct.unpack_from(">Q", content, position + 8)[0]
                header_size = 16
            elif size == 0:
                size = len(content) - position
            if size < header_size:
                return
            yield kind, content[position + header_size : position + size]
            position += size

    @staticmethod
    def _time_scale(header: memoryview) -> int:
        scale: int = struct.unpack_from(">I", header, 20 if header[0] == 1 else 12)[0]
        if scale == 0:
            raise ValueError("a time scale must be positive.")
        return scale

    @classmethod
    def _presentation_times(cls, table: dict[bytes, memoryview]) -> Int64Array:
        durations: Int64Array = cls._expanded(table[b"stts"])
        decoded: Int64Array = np.cumsum(durations) - durations
        if b"ctts" not in table:
            return decoded
        offsets: Int64Array = cls._expanded(table[b"ctts"])
        if offsets.size != decoded.size:
            raise ValueError("every sample needs a composition offset.")
        return decoded + offsets

    @classmethod
    def _expanded(cls, run_lengths: memoryview) -> Int64Array:
        entry_count: int = struct.unpack_from(">I", run_lengths, 4)[0]
        entries: np.ndarray = np.frombuffer(run_lengths, dtype=">i4", count=2 * entry_count, offset=8).reshape(-1, 2)
        frame_count: int = int(entries[:, 0].sum(dtype=np.int64))
        if frame_count > cls.MAXIMUM_FRAME_COUNT:
            raise ValueError(f"a video has at most {cls.MAXIMUM_FRAME_COUNT} frames. got {frame_count}")
        return np.repeat(entries[:, 1].astype(np.int64), entries[:, 0])

    @classmethod
    def _shown_range(cls, edits: memoryview, scale: int, movie_scale: int) -> tuple[int, int] | None:
        """First and past-the-last media time an edit list shows; ``None`` if it shows several parts."""
        is_long: bool = edits[0] == 1
        layout: struct.Struct = struct.Struct(">QqI" if is_long else ">IiI")
        entry_count: int = struct.unpack_from(">I", edits, 4)[0]
        shown: list[tuple[int, int]] = [
            (start, duration)
            for duration, start, _ in (
                layout.unpack_from(edits, 8 + index * layout.size) for index in range(entry_count)
            )
            if start != cls.EMPTY_EDIT
        ]
        if len(shown) != 1:
            return None
        [(start, duration)] = shown
        end: int = start + round(duration * scale / movie_scale) if duration else np.iinfo(np.int64).max
        return start, end
