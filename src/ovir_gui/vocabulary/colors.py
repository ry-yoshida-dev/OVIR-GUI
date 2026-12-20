from typing import ClassVar


class ClassColors:
    """
    Distinct, stable colors of class ids, shared by every view and by the images saved with boxes drawn.

    The first colors stay apart also for red-green color blindness, so that the first classes differ for everyone.
    """

    HEX_COLORS: ClassVar[tuple[str, ...]] = (
        "#0072b2",
        "#3cb44b",
        "#42d4f4",
        "#800000",
        "#9a6324",
        "#469990",
        "#f032e6",
        "#e6194b",
        "#f58231",
        "#911eb4",
        "#bfef45",
        "#4363d8",
        "#fabed4",
        "#dcbeff",
        "#808000",
        "#fffac8",
        "#aaffc3",
        "#ffd8b1",
        "#000075",
    )

    @classmethod
    def hex_of(cls, class_id: int) -> str:
        """
        Color of a class.

        Parameters
        ----------
        class_id : int
            Class id, cycling through the colors.

        Returns
        -------
        str
            ``#rrggbb`` color.

        Raises
        ------
        ValueError
            If ``class_id`` is negative.
        """
        if class_id < 0:
            raise ValueError(f"class_id must not be negative. got {class_id}")
        return cls.HEX_COLORS[class_id % len(cls.HEX_COLORS)]
