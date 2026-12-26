class ExportFailed(Exception):
    """
    Raised when an export could not be finished, after it removed the files it had created.

    Its text is the text of the error that stopped the export, which is its ``__cause__``.

    Attributes
    ----------
    replaced_count : int
        Files that existed before the export and that it had already replaced; their earlier contents are gone.
    """

    def __init__(self, reason: str, replaced_count: int = 0) -> None:
        """
        Report a failed export.

        Parameters
        ----------
        reason : str
            What went wrong.
        replaced_count : int
            Files that existed before and that the export had already replaced.
        """
        super().__init__(reason)
        self.replaced_count: int = replaced_count
