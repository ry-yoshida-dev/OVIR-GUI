import subprocess
import sys


class TestStartupImports:
    """
    The command line and the FFmpeg check load without torchcodec, which looks for FFmpeg only when imported.
    """

    def test_torchcodec_is_not_imported_before_the_check(self) -> None:
        script: str = (
            "import sys, ovir_gui.cli, ovir_gui.external_programs, ovir_gui.__main__; "
            + "sys.exit(1 if 'torchcodec' in sys.modules else 0)"
        )
        completed: subprocess.CompletedProcess[bytes] = subprocess.run(
            [sys.executable, "-c", script], capture_output=True, check=False
        )
        assert completed.returncode == 0, completed.stderr.decode()
