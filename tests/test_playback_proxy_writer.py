from pathlib import Path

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
