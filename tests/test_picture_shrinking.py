from pathlib import Path

import numpy as np
from PIL import Image

from ovir_gui.data_types import ImageSize
from ovir_gui.inference.execution.picture_shrinking import PictureShrinking
from ovir_gui.media import FrameKey, KeyedPicture
from ovir_gui.prompting import ExemplarBox, LabeledPrompt, ObjectMark, PicturePrompts, PromptSignature
from ovir_gui.results import FrameResult, InstanceMask, PixelBox, RecognitionTask, RecognizedInstance

LARGE: FrameKey = FrameKey(Path("/pictures/large.png"))
SMALL: FrameKey = FrameKey(Path("/pictures/small.png"))


class TestPictureShrinking:
    """
    Pictures larger than the limit are recognized shrunk with their drawings, and their results mapped back to the
    full picture; pictures within the limit are left alone.
    """

    SHRINKING: PictureShrinking = PictureShrinking(long_side_limit=100)

    @staticmethod
    def pictures() -> list[KeyedPicture]:
        return [KeyedPicture(LARGE, Image.new("RGB", (400, 200))), KeyedPicture(SMALL, Image.new("RGB", (80, 60)))]

    def test_only_pictures_over_the_limit_are_shrunk(self) -> None:
        shrunk: list[KeyedPicture] = self.SHRINKING.shrunk_pictures(self.pictures())
        assert [picture.image.size for picture in shrunk] == [(100, 50), (80, 60)]
        assert self.SHRINKING.shrunk_size(ImageSize(width=100, height=30)) == ImageSize(width=100, height=30)

    def test_drawings_are_shrunk_with_their_picture(self) -> None:
        prompt: LabeledPrompt = LabeledPrompt(
            classes=(),
            class_signature=PromptSignature(()),
            query_kinds=frozenset(),
            picture_prompts=PicturePrompts(
                exemplars=(ExemplarBox(LARGE, "car", 40.0, 20.0, 80.0, 60.0), ExemplarBox(SMALL, "car", 4, 4, 8, 8)),
                marks=(ObjectMark(LARGE, 1, "car", positive_points=((200.0, 100.0),), box=(0, 0, 40, 40)),),
            ),
        )
        shrunk: PicturePrompts = self.SHRINKING.shrunk_prompt(prompt, self.pictures()).picture_prompts
        assert [exemplar.xyxy for exemplar in shrunk.exemplars] == [(10.0, 5.0, 20.0, 15.0), (4, 4, 8, 8)]
        assert shrunk.marks[0].positive_points == ((50.0, 25.0),)
        assert shrunk.marks[0].box == (0.0, 0.0, 10.0, 10.0)

    def test_boxes_and_masks_are_mapped_back_to_the_full_picture(self) -> None:
        dense: np.ndarray = np.zeros((50, 100), dtype=bool)
        dense[10:20, 30:40] = True
        mask: InstanceMask | None = InstanceMask.from_dense(dense)
        assert mask is not None
        result: FrameResult = FrameResult(
            task=RecognitionTask.SEGMENTATION,
            image_size=ImageSize(width=100, height=50),
            instances=(RecognizedInstance("car", "car", 0.9, PixelBox(30.0, 10.0, 40.0, 20.0), mask),),
        )
        small: FrameResult = FrameResult(task=RecognitionTask.DETECTION, image_size=ImageSize(width=80, height=60))

        enlarged: tuple[FrameResult, ...] = self.SHRINKING.enlarged_results([result, small], self.pictures())

        instance: RecognizedInstance = enlarged[0].instances[0]
        assert enlarged[0].image_size == ImageSize(width=400, height=200)
        assert instance.box.xyxy == (120.0, 40.0, 160.0, 80.0)
        assert instance.mask is not None
        assert (instance.mask.left, instance.mask.top, instance.mask.width, instance.mask.height) == (120, 40, 40, 40)
        assert instance.mask.area == 1600
        assert enlarged[1] is small
