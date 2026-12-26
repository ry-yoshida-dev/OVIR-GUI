from collections.abc import Iterator
from pathlib import Path
from threading import Event

import numpy as np
import pytest
import torchcodec
from PIL import Image

from ovir_gui.data_types import ImageSize
from ovir_gui.media import MediaItem, MediaKind, PlaybackProxyWriter, VideoFrameReader, VideoInfo

FRAME_COUNT = 5


class TestPlaybackProxyWriter:
    """
    Videos of any size get a copy the browser plays.
    """

    @pytest.mark.skipif(vars(torchcodec).get("ffmpeg_major_version") is None, reason="FFmpeg is not installed")
    def test_odd_sized_video_gets_an_even_sized_copy(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        frame: Image.Image = Image.fromarray(np.full((49, 65, 3), 120, dtype=np.uint8))
        monkeypatch.setattr(VideoFrameReader, "read", lambda _, indices: ((index, frame) for index in indices))
        item: MediaItem = MediaItem(
            tmp_path / "odd.mov", MediaKind.VIDEO, VideoInfo(FRAME_COUNT, 10.0, ImageSize(65, 49))
        )
        copy: VideoInfo = VideoInfo.probe(PlaybackProxyWriter().write(item, tmp_path / "odd.mp4"))
        assert copy.size == ImageSize(66, 50)
        assert copy.frame_count == FRAME_COUNT

    @pytest.mark.skipif(vars(torchcodec).get("ffmpeg_major_version") is None, reason="FFmpeg is not installed")
    def test_cancelled_encoding_leaves_nothing_and_the_next_one_goes_on(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        frame: Image.Image = Image.fromarray(np.full((48, 64, 3), 120, dtype=np.uint8))
        cancelled: Event = Event()

        def frames(_: VideoFrameReader, indices: range) -> Iterator[tuple[int, Image.Image]]:
            for index in indices:
                if index == 2:
                    cancelled.set()
                yield index, frame

        monkeypatch.setattr(VideoFrameReader, "read", frames)
        item: MediaItem = MediaItem(
            tmp_path / "clip.mov", MediaKind.VIDEO, VideoInfo(FRAME_COUNT, 10.0, ImageSize(64, 48))
        )
        writer: PlaybackProxyWriter = PlaybackProxyWriter()
        with pytest.raises(InterruptedError):
            _ = writer.write(item, tmp_path / "copy.mp4", cancelled)
        assert list(tmp_path.iterdir()) == []
        assert writer.write(item, tmp_path / "copy.mp4").is_file()
