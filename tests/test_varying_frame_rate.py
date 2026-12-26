import shutil
import struct
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image

from ovir_gui.data_types import JsonObject, UInt8Array
from ovir_gui.export import ExportFormat, ExportItem, ExportOptions, ResultExporter
from ovir_gui.export.writers.annotated_video import AnnotatedVideoWriter
from ovir_gui.inference import DeviceAvailability, ModelSelector, PresetCatalog
from ovir_gui.media import FrameKey, MediaItem, VideoInfo
from ovir_gui.media.video.frame_reader import VideoFrameReader
from ovir_gui.media.video.mp4_frame_times import Mp4FrameTimes
from ovir_gui.results import FrameResult, RecognitionTask
from ovir_gui.web import EmbeddingPolicy, WebApplication
from ovir_gui.workspace import WorkspaceStores

ACCESS_TOKEN = "test-token"
# 40 frames at 60 per second, then 20 at 15 per second; six vertical bands show the bits of the frame index.
VIDEO = Path(__file__).parent / "saved_data" / "varying_frame_rate.mp4"
FRAME_COUNT = 60
FAST_FRAME_COUNT = 40
BAND_WIDTH = 16
# The times of the file are rounded to ticks of 1/90,000 second.
TIME_TOLERANCE_SECONDS = 2 / 90_000


class TestVaryingFrameRate:
    """
    Frames of a video whose frame rate varies are read and timed as they are shown, wherever reading starts.
    """

    @staticmethod
    def _index_shown_in(picture: Image.Image) -> int:
        pixels: UInt8Array = np.asarray(picture.convert("L"))
        return sum(1 << bit for bit in range(6) if pixels[16, bit * BAND_WIDTH + BAND_WIDTH // 2] > 127)

    @staticmethod
    def _expected_seconds() -> list[float]:
        return [
            index / 60 if index < FAST_FRAME_COUNT else FAST_FRAME_COUNT / 60 + (index - FAST_FRAME_COUNT) / 15
            for index in range(FRAME_COUNT)
        ]

    def test_frames_are_timed_as_shown(self) -> None:
        video: VideoInfo = VideoInfo.probe(VIDEO)
        assert video.frame_count == FRAME_COUNT
        assert [video.seconds_of(index) for index in range(FRAME_COUNT)] == pytest.approx(
            self._expected_seconds(), abs=TIME_TOLERANCE_SECONDS
        )
        assert video.timestamp_of(55) == "0:01.667"

    def test_single_frames_are_the_ones_asked_for(self) -> None:
        reader: VideoFrameReader = VideoFrameReader(VIDEO, VideoInfo.probe(VIDEO))
        assert [self._index_shown_in(reader.read_one(index)) for index in range(FRAME_COUNT)] == list(
            range(FRAME_COUNT)
        )

    @pytest.mark.parametrize("step", [1, 3, 7])
    @pytest.mark.parametrize("start", [0, 25, 45])
    def test_reading_from_the_middle_arrives_at_the_same_frames(self, start: int, step: int) -> None:
        reader: VideoFrameReader = VideoFrameReader(VIDEO, VideoInfo.probe(VIDEO))
        wanted: range = range(start, FRAME_COUNT, step)
        read: list[tuple[int, int]] = [(index, self._index_shown_in(picture)) for index, picture in reader.read(wanted)]
        assert read == [(index, index) for index in wanted]

    def test_constant_frame_rate_needs_no_times(self, tmp_path: Path) -> None:
        path: Path = tmp_path / "constant.mp4"
        writer: cv2.VideoWriter = cv2.VideoWriter(str(path), cv2.VideoWriter.fourcc(*"mp4v"), 10.0, (64, 48))
        for _ in range(12):
            writer.write(np.zeros((48, 64, 3), dtype=np.uint8))
        writer.release()
        video: VideoInfo = VideoInfo.probe(path)
        assert (video.frame_count, video.fps, video.frame_seconds) == (12, 10.0, None)

    def test_file_without_a_sample_table_counts_as_constant(self, tmp_path: Path) -> None:
        path: Path = tmp_path / "other.avi"
        _ = shutil.copyfile(VIDEO, path)
        assert VideoInfo.probe(path).frame_seconds is None

    def test_browser_is_told_the_times(self, tmp_path: Path) -> None:
        application: FastAPI = WebApplication(
            ModelSelector(PresetCatalog.from_packages(), DeviceAvailability.detect()),
            WorkspaceStores.in_directory(tmp_path / "data"),
            [VIDEO],
            tmp_path,
            ACCESS_TOKEN,
            "ovir_gui_test",
            EmbeddingPolicy(),
        ).build()
        with TestClient(application) as client:
            _ = client.get(f"/?token={ACCESS_TOKEN}")
            state: JsonObject = client.get("/api/state").json()
            assert state["media"][0]["is_frame_rate_constant"] is False
            times: JsonObject = client.get("/api/media/frame-times", params={"path": str(VIDEO)}).json()
        assert times["seconds"] == pytest.approx(self._expected_seconds(), abs=TIME_TOLERANCE_SECONDS)

    def test_damaged_sample_table_is_not_expanded(self) -> None:
        run_lengths: bytes = struct.pack(">IIii", 0, 1, 2_000_000_000, 1)
        with pytest.raises(ValueError, match="a video has at most"):
            _ = Mp4FrameTimes._expanded(memoryview(run_lengths))

    def test_long_still_part_lowers_the_frame_rate_of_the_annotated_video(self) -> None:
        moving: tuple[float, ...] = tuple(index / 30 for index in range(100))
        still: tuple[float, ...] = tuple(7200 + index / 30 for index in range(100))
        video: VideoInfo = replace(VideoInfo.probe(VIDEO), frame_count=200, frame_seconds=(*moving, *still))
        limit: int = AnnotatedVideoWriter.UNLIMITED_FRAME_COUNT
        assert AnnotatedVideoWriter._written_fps(video) * video.seconds_of(199) <= limit + 1
        usual: VideoInfo = replace(video, frame_seconds=tuple(index / 30 for index in range(200)))
        assert AnnotatedVideoWriter._written_fps(usual) >= 29.9

    def test_annotated_video_shows_frames_at_their_times(self, tmp_path: Path) -> None:
        item: ExportItem = ExportItem(
            frame_key=FrameKey(VIDEO, 0),
            result=FrameResult(task=RecognitionTask.DETECTION, image_size=VideoInfo.probe(VIDEO).size),
            labels=(),
            seconds=None,
        )
        options: ExportOptions = ExportOptions(ExportFormat.CSV, tmp_path, is_annotated_video_saved=True)
        _ = ResultExporter({VIDEO: MediaItem.open(VIDEO)}, {}, True).write(
            [item], RecognitionTask.DETECTION, options, ()
        )
        path: Path = tmp_path / "annotated" / "varying_frame_rate_annotated.mp4"
        written: VideoInfo = VideoInfo.probe(path)
        assert written.fps == pytest.approx(60.0)
        reader: VideoFrameReader = VideoFrameReader(path, written)
        shown: list[int] = [self._index_shown_in(picture) for _, picture in reader.read(range(written.frame_count))]
        expected: list[float] = self._expected_seconds()
        assert [shown.index(index) / 60 for index in range(FRAME_COUNT)] == pytest.approx(expected, abs=0.5 / 60)
