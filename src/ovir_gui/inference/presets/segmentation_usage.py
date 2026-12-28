from dataclasses import dataclass
from typing import ClassVar

from .segmentation_mode import SegmentationMode
from .segmentation_target import SegmentationTarget


@dataclass(frozen=True)
class SegmentationUsage:
    """
    How a segmentation model is used: what it segments, and whether it follows the objects through a video.

    The model library ships one preset per interface, so the same weights appear under several backends, e.g.
    ``"sam3"``, ``"mask_generation/sam3"`` and ``"concept_tracker/sam3"``. A usage of a model family names the backends
    running it, so the family is offered as one model with settings.

    Attributes
    ----------
    target : SegmentationTarget
        What is segmented.
    is_tracking : bool
        Whether objects are followed from frame to frame.
    """

    SINGLE_MATCH_SUFFIX: ClassVar[str] = "_referring"

    target: SegmentationTarget
    is_tracking: bool

    @classmethod
    def of_backend(cls, backend: str) -> "SegmentationUsage":
        """
        Usage a backend runs.

        Parameters
        ----------
        backend : str
            Backend of a segmentation preset.

        Returns
        -------
        SegmentationUsage
            Usage of the backend.

        Raises
        ------
        ValueError
            If the prefix of the backend names no segmentation mode.
        """
        match SegmentationMode.of_backend(backend):
            case SegmentationMode.MASK_GENERATION:
                return cls(SegmentationTarget.EVERYTHING, is_tracking=False)
            case SegmentationMode.OBJECT_TRACKING | SegmentationMode.CONCEPT_TRACKING:
                return cls(SegmentationTarget.ALL_MATCHES, is_tracking=True)
            case SegmentationMode.CONCEPT | SegmentationMode.PROMPTABLE:
                is_single: bool = backend.endswith(cls.SINGLE_MATCH_SUFFIX)
                return cls(
                    SegmentationTarget.SINGLE_MATCH if is_single else SegmentationTarget.ALL_MATCHES, is_tracking=False
                )

    @classmethod
    def family_of(cls, backend: str) -> str:
        """
        Model family of a backend, shared by every backend running the same weights.

        Parameters
        ----------
        backend : str
            Backend of a segmentation preset.

        Returns
        -------
        str
            E.g. ``"sam3"`` for ``"mask_generation/sam3"`` and ``"florence2"`` for ``"florence2_referring"``.

        Raises
        ------
        ValueError
            If the prefix of the backend names no segmentation mode.
        """
        return backend.removeprefix(SegmentationMode.of_backend(backend).backend_prefix).removesuffix(
            cls.SINGLE_MATCH_SUFFIX
        )

    def backends_of(self, family: str) -> tuple[str, ...]:
        """
        Backends that can run the usage with a family, whether or not the library ships them.

        Parameters
        ----------
        family : str
            Model family.

        Returns
        -------
        tuple[str, ...]
            Backends reading the class queries first, then the backend reading object marks only.
        """
        match self.target:
            case SegmentationTarget.EVERYTHING:
                return () if self.is_tracking else (f"{SegmentationMode.MASK_GENERATION.backend_prefix}{family}",)
            case SegmentationTarget.SINGLE_MATCH:
                return () if self.is_tracking else (f"{family}{self.SINGLE_MATCH_SUFFIX}",)
            case SegmentationTarget.ALL_MATCHES:
                if self.is_tracking:
                    return (
                        f"{SegmentationMode.CONCEPT_TRACKING.backend_prefix}{family}",
                        self.mark_backend_of(family),
                    )
                return (family, self.mark_backend_of(family))

    def mark_backend_of(self, family: str) -> str:
        """
        Backend segmenting the objects marked on the pictures in this usage.

        Parameters
        ----------
        family : str
            Model family.

        Returns
        -------
        str
            Object tracker of the family when tracking, its promptable segmenter otherwise.
        """
        mode: SegmentationMode = SegmentationMode.OBJECT_TRACKING if self.is_tracking else SegmentationMode.PROMPTABLE
        return f"{mode.backend_prefix}{family}"
