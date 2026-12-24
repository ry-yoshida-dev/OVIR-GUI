# video

## Overview

Video files: `VideoInfo` holds the stream properties, `VideoFrameReader` reads frames through `time_series_iterator`, or by their times where the frame rate varies, `VideoSampling` selects which frames are recognized, and `PlaybackProxyWriter` re-encodes videos the browser cannot decode.

## Components

| Component | Description |
| --- | --- |
| [frame_reader.py](./frame_reader.py) | `VideoFrameReader` reads frames of one video file through `time_series_iterator`. |
| [info.py](./info.py) | `VideoInfo` holds the stream properties of a video file. |
| [mp4_frame_times.py](./mp4_frame_times.py) | `Mp4FrameTimes` reads the presentation times of the frames from the sample table of an MP4 or QuickTime file. |
| [playback_proxy_writer.py](./playback_proxy_writer.py) | `PlaybackProxyWriter` re-encodes a video the browser cannot decode into a frame-aligned H.264 copy. |
| [sampling.py](./sampling.py) | `VideoSampling` selects which video frames are recognized: every `frame_step`-th frame from the first. |
| [timed_frame_reader.py](./timed_frame_reader.py) | `TimedFrameReader` reads frames that are not evenly spaced in time, finding each one by its time. |
