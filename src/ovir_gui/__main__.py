import sys

from ffmpeg_installer import FFmpegStartupPreparer

from .cli import CommandLine, LaunchOptions, RunOptions
from .external_programs import FFMPEG_INSTALLATION, FFMPEG_STARTUP_MESSAGES


def main() -> None:
    """
    Start the web interface, or recognize and export without it when the first argument is ``run``.

    The web interface opens the media given as arguments at start, otherwise those of the last session. FFmpeg is made
    available before the web server, and with it torchcodec, is imported; the batch run makes no browser-playable
    copies of videos, so it neither needs FFmpeg nor asks to download it. Both cap the memory of an Apple Silicon GPU
    before any model is loaded, so a batch too large is retried with fewer pictures instead of swapping out the system.
    """
    options: LaunchOptions | RunOptions = CommandLine().parse(sys.argv[1:])
    match options:
        case RunOptions():
            run_batch(options)
        case LaunchOptions():
            launch_web(options)


def launch_web(options: LaunchOptions) -> None:
    """
    Serve the web interface until interrupted.

    Parameters
    ----------
    options : LaunchOptions
        What the command line asks to start.
    """
    FFmpegStartupPreparer.of_current_process(FFMPEG_STARTUP_MESSAGES, installation=FFMPEG_INSTALLATION).run(
        options.is_ffmpeg_download_requested
    )
    from .inference import AppleGpuMemoryLimiter
    from .web import LaunchError, WebLauncher

    AppleGpuMemoryLimiter.apply()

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


def run_batch(options: RunOptions) -> None:
    """
    Recognize and export without the web server, exiting with a non-zero status on failure.

    Parameters
    ----------
    options : RunOptions
        What to recognize and export.
    """
    from .batch import BatchError, BatchRunner
    from .inference import AppleGpuMemoryLimiter

    AppleGpuMemoryLimiter.apply()
    try:
        _ = BatchRunner(options).run()
    except BatchError as error:
        sys.exit(f"ovir-gui run: error: {error}")
    except KeyboardInterrupt:
        sys.exit("ovir-gui run: interrupted")


if __name__ == "__main__":
    main()
