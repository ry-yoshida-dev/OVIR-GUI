import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from PIL import Image

from ...data_types import BoolArray, ImageSize
from ...media import KeyedPicture
from ...prompting import ExemplarBox, LabeledPrompt, ObjectMark, PicturePrompts
from ...results import FrameResult, InstanceMask, PixelBox, RecognizedInstance


@dataclass(frozen=True)
class PictureShrinking:
    """
    Shrinks pictures whose long side exceeds a limit before recognition and maps the results back to their full size.

    Segmenters such as SAM 3 enlarge the mask of every candidate to the size of the picture, so a picture of tens of
    megapixels can take more memory than the computer has. Shrinking it first keeps that memory bounded; the drawings on
    the pictures are shrunk with them, and the boxes and masks found are enlarged back, so the results read as if the
    full picture had been recognized. Every frame of a video has the same size, so the scale is kept per media file.

    Attributes
    ----------
    long_side_limit : int
        Pixels the long side of a recognized picture may have at most.

    Raises
    ------
    ValueError
        If the limit is not positive.
    """

    long_side_limit: int

    def __post_init__(self) -> None:
        if self.long_side_limit < 1:
            raise ValueError(f"long_side_limit must be positive. got {self.long_side_limit}")

    def shrunk_size(self, size: ImageSize) -> ImageSize:
        """
        Size a picture is recognized at.

        Parameters
        ----------
        size : ImageSize
            Size of the picture.

        Returns
        -------
        ImageSize
            ``size`` scaled so that its long side is the limit, or ``size`` itself when it fits already.
        """
        long_side: int = max(size.width, size.height)
        if long_side <= self.long_side_limit:
            return size
        scale: float = self.long_side_limit / long_side
        return ImageSize(width=max(1, round(size.width * scale)), height=max(1, round(size.height * scale)))

    def shrunk_pictures(self, pictures: Sequence[KeyedPicture]) -> list[KeyedPicture]:
        """
        Shrink the pictures too large.

        Parameters
        ----------
        pictures : Sequence[KeyedPicture]
            RGB pictures with their keys.

        Returns
        -------
        list[KeyedPicture]
            The pictures in the same order, the large ones resized with area averaging.
        """
        shrunk: list[KeyedPicture] = []
        for picture in pictures:
            size: ImageSize = ImageSize(width=picture.image.width, height=picture.image.height)
            target: ImageSize = self.shrunk_size(size)
            if target == size:
                shrunk.append(picture)
                continue
            image: Image.Image = picture.image.resize((target.width, target.height), Image.Resampling.BOX)
            shrunk.append(KeyedPicture(frame_key=picture.frame_key, image=image))
        return shrunk

    def shrunk_prompt(self, prompt: LabeledPrompt, pictures: Sequence[KeyedPicture]) -> LabeledPrompt:
        """
        Shrink the drawings on the pictures with them.

        Parameters
        ----------
        prompt : LabeledPrompt
            Classes with their queries and the drawings of the pictures.
        pictures : Sequence[KeyedPicture]
            Pictures at their full size; drawings on media files none of them belongs to are kept as they are.

        Returns
        -------
        LabeledPrompt
            ``prompt`` whose exemplar boxes and object marks are in the coordinates of the shrunk pictures.
        """
        scales: dict[Path, tuple[float, float]] = self._scales_of(pictures)
        if not scales:
            return prompt
        drawings: PicturePrompts = prompt.picture_prompts
        exemplars: tuple[ExemplarBox, ...] = tuple(
            self._scaled_exemplar(exemplar, scales.get(exemplar.frame_key.path)) for exemplar in drawings.exemplars
        )
        marks: tuple[ObjectMark, ...] = tuple(
            self._scaled_mark(mark, scales.get(mark.frame_key.path)) for mark in drawings.marks
        )
        return replace(prompt, picture_prompts=PicturePrompts(exemplars=exemplars, marks=marks))

    def enlarged_results(
        self, results: Sequence[FrameResult], pictures: Sequence[KeyedPicture]
    ) -> tuple[FrameResult, ...]:
        """
        Map the results of the shrunk pictures back to the full pictures.

        Parameters
        ----------
        results : Sequence[FrameResult]
            One result per picture, in the order of ``pictures``.
        pictures : Sequence[KeyedPicture]
            Pictures at their full size.

        Returns
        -------
        tuple[FrameResult, ...]
            Results whose size, boxes and masks are those of the full pictures.
        """
        return tuple(
            self._enlarged_result(result, ImageSize(width=picture.image.width, height=picture.image.height))
            for result, picture in zip(results, pictures, strict=True)
        )

    def _scales_of(self, pictures: Sequence[KeyedPicture]) -> dict[Path, tuple[float, float]]:
        scales: dict[Path, tuple[float, float]] = {}
        for picture in pictures:
            size: ImageSize = ImageSize(width=picture.image.width, height=picture.image.height)
            target: ImageSize = self.shrunk_size(size)
            if target != size:
                scales[picture.frame_key.path] = (target.width / size.width, target.height / size.height)
        return scales

    @staticmethod
    def _scaled_exemplar(exemplar: ExemplarBox, scale: tuple[float, float] | None) -> ExemplarBox:
        if scale is None:
            return exemplar
        horizontal, vertical = scale
        return replace(
            exemplar,
            left=exemplar.left * horizontal,
            top=exemplar.top * vertical,
            right=exemplar.right * horizontal,
            bottom=exemplar.bottom * vertical,
        )

    @staticmethod
    def _scaled_mark(mark: ObjectMark, scale: tuple[float, float] | None) -> ObjectMark:
        if scale is None:
            return mark
        horizontal, vertical = scale
        box: tuple[float, float, float, float] | None = mark.box
        return replace(
            mark,
            positive_points=tuple((x * horizontal, y * vertical) for x, y in mark.positive_points),
            negative_points=tuple((x * horizontal, y * vertical) for x, y in mark.negative_points),
            box=None
            if box is None
            else (box[0] * horizontal, box[1] * vertical, box[2] * horizontal, box[3] * vertical),
        )

    @classmethod
    def _enlarged_result(cls, result: FrameResult, full_size: ImageSize) -> FrameResult:
        if result.image_size == full_size:
            return result
        horizontal: float = full_size.width / result.image_size.width
        vertical: float = full_size.height / result.image_size.height
        instances: tuple[RecognizedInstance, ...] = tuple(
            replace(
                instance,
                box=PixelBox(
                    left=instance.box.left * horizontal,
                    top=instance.box.top * vertical,
                    right=instance.box.right * horizontal,
                    bottom=instance.box.bottom * vertical,
                ),
                mask=None
                if instance.mask is None
                else cls._enlarged_mask(instance.mask, horizontal, vertical, full_size),
            )
            for instance in result.instances
        )
        return replace(result, image_size=full_size, instances=instances)

    @staticmethod
    def _enlarged_mask(mask: InstanceMask, horizontal: float, vertical: float, full_size: ImageSize) -> InstanceMask:
        # Only the crop is enlarged, so the memory stays that of the instance and not of the whole picture.
        left: int = min(full_size.width - 1, math.floor(mask.left * horizontal))
        top: int = min(full_size.height - 1, math.floor(mask.top * vertical))
        right: int = max(left + 1, min(full_size.width, math.ceil((mask.left + mask.width) * horizontal)))
        bottom: int = max(top + 1, min(full_size.height, math.ceil((mask.top + mask.height) * vertical)))
        crop: Image.Image = Image.fromarray(mask.crop)
        enlarged: BoolArray = np.asarray(
            crop.resize((right - left, bottom - top), Image.Resampling.NEAREST), dtype=bool
        )
        return InstanceMask(
            left=left,
            top=top,
            width=right - left,
            height=bottom - top,
            packed_bits=np.packbits(enlarged.reshape(-1)),
            area=int(enlarged.sum()),
        )
