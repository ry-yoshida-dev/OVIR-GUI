class ExportCancelled(Exception):
    """
    Raised when an export stops because the user cancelled it.

    Attributes
    ----------
    removed_count : int
        Files the export had created and that were removed again.
    replaced_count : int
        Files that existed before the export and that it had already replaced; their earlier contents are gone.
    """

    def __init__(self, removed_count: int = 0, replaced_count: int = 0) -> None:
        """
        Report a cancelled export.

        Parameters
        ----------
        removed_count : int
            Files the export had created and that were removed again.
        replaced_count : int
            Files that existed before and that the export had already replaced.
        """
        super().__init__("The export was cancelled.")
        self.removed_count: int = removed_count
        self.replaced_count: int = replaced_count
