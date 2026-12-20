import sys

from .cli import CommandLine, LaunchOptions
from .external_programs import FFmpegStartupCheck


def main() -> None:
    """
    Start the web interface; media given as arguments are opened at start, otherwise those of the last session.

    FFmpeg is made available before the web server, and with it torchcodec, is imported.
    """
    options: LaunchOptions = CommandLine().parse(sys.argv[1:])
    FFmpegStartupCheck.of_current_process().run(options.is_ffmpeg_download_requested)
    from .web import LaunchError, WebLauncher

    try:
        WebLauncher(
            options.host,
            options.port,
            options.is_browser_opened,
            options.data_directory,
            options.embed_origins,
            options.access_token,
            options.root_directories,
        ).run(options.paths)
    except LaunchError as error:
        sys.exit(f"ovir-gui: error: {error}")


if __name__ == "__main__":
    main()
