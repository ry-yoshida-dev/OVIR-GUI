import pytest
from open_vocabulary_detector import TextQuery
from PIL import Image

from ovir_gui.inference.models.classification.prompt_builder import ClassifierPromptBuilder
from ovir_gui.inference.recognition_parts.detector_prompt_builder import DetectorPromptBuilder
from ovir_gui.prompting import LabeledPrompt, PromptClass, PromptSignature, QueryKind
from ovir_gui.prompting.reference.image import ReferenceImage
from ovir_gui.prompting.reference.visual_example import VisualExample


def prompt_of(*classes: PromptClass) -> LabeledPrompt:
    return LabeledPrompt(
        classes=classes,
        class_signature=PromptSignature(()),
        query_kinds=frozenset({QueryKind.TEXT, QueryKind.VISUAL, QueryKind.EXEMPLAR}),
    )


def example_of(image: Image.Image) -> VisualExample:
    return VisualExample(
        reference_image=ReferenceImage.from_image("mugs.png", image), boxes=((0.0, 0.0, 20.0, 10.0),), pixels=image
    )


class TestPromptBuilders:
    """
    A prompt is built again for every mini-batch, and what the classes of the application may share is told apart
    where the libraries refuse it.
    """

    @pytest.mark.parametrize("builder_type", [DetectorPromptBuilder, ClassifierPromptBuilder])
    def test_one_box_of_two_classes_is_built_for_every_batch(
        self, builder_type: type[DetectorPromptBuilder | ClassifierPromptBuilder]
    ) -> None:
        image: Image.Image = Image.new("RGB", (40, 30))
        prompt: LabeledPrompt = prompt_of(
            PromptClass("mug", ("mug",), (example_of(image),)),
            PromptClass("red mug", ("red mug",), (example_of(image),)),
        )
        builder: DetectorPromptBuilder | ClassifierPromptBuilder = builder_type()
        first = builder.build(prompt)
        second = builder.build(prompt)
        assert first == second

    @pytest.mark.parametrize("phrases", [("dog", "cat"), ("Dog", "dog 2")])
    def test_a_class_of_exemplar_boxes_may_be_named_like_a_prompt_of_another(self, phrases: tuple[str, ...]) -> None:
        prompt: LabeledPrompt = prompt_of(
            PromptClass("animal", phrases, ()), PromptClass("dog", (), (), is_exemplar_queried=True)
        )
        queries = DetectorPromptBuilder().build(prompt).queries
        texts: list[str] = [query.text for query in queries if isinstance(query, TextQuery)]
        assert texts[:2] == list(phrases)
        assert texts[2].startswith("dog ")

    def test_a_class_of_exemplar_boxes_is_asked_by_its_name_where_that_is_free(self) -> None:
        prompt: LabeledPrompt = prompt_of(
            PromptClass("animal", ("cat",), ()), PromptClass("dog", (), (), is_exemplar_queried=True)
        )
        assert [
            str(query.text) for query in DetectorPromptBuilder().build(prompt).queries if isinstance(query, TextQuery)
        ] == [
            "cat",
            "dog",
        ]
