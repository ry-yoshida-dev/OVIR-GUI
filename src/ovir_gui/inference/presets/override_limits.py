class OverrideLimits:
    """Values a preset override may take, checked the same way in the flat ``ModelSelection`` and typed overrides."""

    @staticmethod
    def check_threshold(name: str, value: float | None) -> None:
        """
        Refuse a threshold outside ``[0, 1]``.

        Parameters
        ----------
        name : str
            Name of the threshold in the message.
        value : float | None
            Threshold, or ``None`` when not set.

        Raises
        ------
        ValueError
            If the threshold is outside ``[0, 1]``.
        """
        if value is not None and not 0.0 <= value <= 1.0:
            raise ValueError(f"{name} must be in [0, 1]. got {value}")

    @staticmethod
    def check_batch_size(batch_size: int | None) -> None:
        """
        Refuse a batch size that is not a positive power of two.

        Parameters
        ----------
        batch_size : int | None
            Batch size, or ``None`` when not set.

        Raises
        ------
        ValueError
            If the batch size is not a positive power of two.
        """
        if batch_size is not None and (batch_size < 1 or batch_size & (batch_size - 1)):
            raise ValueError(f"batch_size must be a positive power of two. got {batch_size}")

    @staticmethod
    def check_tiling_grid_sizes(sizes: tuple[int, ...]) -> None:
        """
        Refuse tiling grids smaller than 2 or not in increasing order.

        Parameters
        ----------
        sizes : tuple[int, ...]
            Tiles along a side of every grid.

        Raises
        ------
        ValueError
            If a grid is smaller than 2 or the grids are not increasing.
        """
        if any(size < 2 for size in sizes):
            raise ValueError(f"tiling_grid_sizes must be at least 2. got {sizes}")
        if list(sizes) != sorted(set(sizes)):
            raise ValueError(f"tiling_grid_sizes must be increasing. got {sizes}")

    @staticmethod
    def check_text_templates(templates: tuple[str, ...] | None) -> None:
        """
        Refuse an empty set of text templates.

        Parameters
        ----------
        templates : tuple[str, ...] | None
            Text templates, or ``None`` when the preset's are kept.

        Raises
        ------
        ValueError
            If templates are given but none is.
        """
        if templates is not None and not templates:
            raise ValueError("text_templates must hold at least one template; use ('{}',) for the phrase as it is.")
