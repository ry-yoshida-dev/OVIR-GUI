from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import ClassVar


@dataclass(frozen=True)
class DuplicateSuppression:
    """
    Class-wise non-maximum suppression applied to stored findings while they are reviewed.

    Detectors often find an object twice with slightly different boxes, also for two phrases of one class; keeping
    only the highest-scored box of each overlapping group gives one box per object. The suppression runs on stored
    results, so its overlap can be tuned per class without recognizing again.

    Attributes
    ----------
    is_enabled : bool
        Whether duplicates are removed.
    overlap_threshold : float
        Intersection over union in ``[0, 1]`` above which the lower-scored box of a class is removed, for every class
        without its own.
    class_overlap_thresholds : Mapping[str, float]
        Own overlap of some classes, in ``[0, 1]``; kept as a read-only copy.

    Raises
    ------
    ValueError
        If an overlap is outside ``[0, 1]`` or a class name is blank.
    """

    DEFAULT_OVERLAP_THRESHOLD: ClassVar[float] = 0.5

    is_enabled: bool = False
    overlap_threshold: float = DEFAULT_OVERLAP_THRESHOLD
    # A read-only mapping is not hashable, so the hash is taken from the other fields.
    class_overlap_thresholds: Mapping[str, float] = field(default_factory=lambda: MappingProxyType({}), hash=False)

    def __post_init__(self) -> None:
        overlaps: dict[str, float] = dict(self.class_overlap_thresholds)
        for name, overlap in (("default", self.overlap_threshold), *overlaps.items()):
            if not 0.0 <= overlap <= 1.0:
                raise ValueError(f"overlap threshold of {name} must be in [0, 1]. got {overlap}")
        if any(not class_name.strip() for class_name in overlaps):
            raise ValueError(f"class names must not be blank. got {list(overlaps)}")
        object.__setattr__(self, "class_overlap_thresholds", MappingProxyType(overlaps))

    def overlap_threshold_of(self, class_name: str) -> float:
        """
        Overlap above which the lower-scored of two boxes of a class is removed.

        Parameters
        ----------
        class_name : str
            Class to look up.

        Returns
        -------
        float
            Its own overlap, or the default one.
        """
        return self.class_overlap_thresholds.get(class_name, self.overlap_threshold)

    def with_class_renamed(self, old_name: str, new_name: str) -> "DuplicateSuppression":
        """
        Suppression with one class name replaced, so a renamed class keeps its own overlap.

        Parameters
        ----------
        old_name : str
            Previous class name.
        new_name : str
            Current class name; an overlap left over from an earlier class of this name is replaced.

        Returns
        -------
        DuplicateSuppression
            Copy whose overlap of ``old_name`` belongs to ``new_name``.
        """
        overlaps: dict[str, float] = dict(self.class_overlap_thresholds)
        if old_name != new_name:
            _ = overlaps.pop(new_name, None)
        if old_name in overlaps:
            overlaps[new_name] = overlaps.pop(old_name)
        return DuplicateSuppression(self.is_enabled, self.overlap_threshold, overlaps)
