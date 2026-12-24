from ovir_gui.export import ExportProgress


class CountedCancelProgress(ExportProgress):
    """Progress of an export cancelled once a stage has checked for it a number of times."""

    def __init__(self, title: str, allowed_count: int) -> None:
        """
        Cancel within a stage.

        Parameters
        ----------
        title : str
            Stage whose checks are counted, together with those of the stages after it.
        allowed_count : int
            Checks passing before the export is cancelled.
        """
        super().__init__()
        self._counted_title: str = title
        self._remaining_count: int = allowed_count
        self._is_counting: bool = False

    def begin(self, title: str, total_count: int | None) -> None:
        """
        Start a stage, counting from the one asked for.

        Parameters
        ----------
        title : str
            Stage.
        total_count : int | None
            Pictures or frames of the stage.
        """
        super().begin(title, total_count)
        self._is_counting = self._is_counting or title == self._counted_title

    def check(self) -> None:
        """Stop the export if it was cancelled, cancelling it first when the allowed checks are used up."""
        if self._is_counting:
            if self._remaining_count == 0:
                self.cancel()
            self._remaining_count -= 1
        super().check()
