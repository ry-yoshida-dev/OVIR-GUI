from typing import Final

from ffmpeg_installer import FFmpegInstallation, StartupMessages

FFMPEG_STARTUP_MESSAGES: Final[StartupMessages] = StartupMessages(
    application_name="OVIR GUI",
    download_request='Start OVIR GUI with "ovir-gui --download-ffmpeg"',
    missing_consequence=(
        "videos the browser cannot play, such as ProRes, are shown as still frames; "
        + "detection and other inference work either way"
    ),
)
"""Wording of the FFmpeg check at start and of the errors when FFmpeg is missing."""

FFMPEG_INSTALLATION: Final[FFmpegInstallation] = FFmpegInstallation.of_user("ovir-gui")
"""Folder of the FFmpeg downloaded by OVIR GUI, ``%LOCALAPPDATA%\\ovir-gui\\ffmpeg`` on Windows."""
