import pytest
from PIL import Image

from ovir_gui.prompting import PromptClass, QueryKind, ReferenceBoard, ReferenceBox, ReferenceImage
from ovir_gui.vocabulary import ClassDefinition

TEXT_ONLY: frozenset[QueryKind] = frozenset({QueryKind.TEXT})
WITH_VISUAL: frozenset[QueryKind] = frozenset({QueryKind.TEXT, QueryKind.VISUAL})
WITH_EXEMPLAR: frozenset[QueryKind] = frozenset({QueryKind.TEXT, QueryKind.EXEMPLAR})
NO_EXEMPLARS: frozenset[str] = frozenset()


def board_with_boxes_of(*class_names: str) -> tuple[ReferenceBoard, ReferenceImage]:
    image: Image.Image = Image.new("RGB", (64, 48), (10, 20, 30))
    reference_image: ReferenceImage = ReferenceImage.from_image("street.png", image)
    board: ReferenceBoard = ReferenceBoard()
    for class_name in class_names:
        board.add(ReferenceBox(reference_image, class_name, 2.0, 2.0, 20.0, 20.0), image)
    return board, reference_image


class TestReferenceBoard:
    """
    A run needs a query the model takes for every class: a phrase, reference images when the model takes them, or
    exemplar boxes when it reads those.
    """

    def test_no_class_is_an_issue(self) -> None:
        assert ReferenceBoard().prompt_issue((), TEXT_ONLY, NO_EXEMPLARS) == (
            "Add at least one class before running inference."
        )

    def test_classes_with_phrases_have_no_issue(self) -> None:
        definitions: tuple[ClassDefinition, ...] = (ClassDefinition.named("car"),)
        assert ReferenceBoard().prompt_issue(definitions, TEXT_ONLY, NO_EXEMPLARS) is None

    def test_reference_only_class_needs_a_visual_model(self) -> None:
        board, _ = board_with_boxes_of("van")
        definitions: tuple[ClassDefinition, ...] = (
            ClassDefinition.named("car"),
            ClassDefinition(name="van", text_queries=()),
        )
        issue: str | None = board.prompt_issue(definitions, TEXT_ONLY, NO_EXEMPLARS)
        assert issue is not None
        assert issue.startswith("'van' is queried only by reference images")
        assert board.reference_only_classes(definitions, TEXT_ONLY, NO_EXEMPLARS) == ("van",)
        assert board.prompt_issue(definitions, WITH_VISUAL, NO_EXEMPLARS) is None
        assert board.reference_only_classes(definitions, WITH_VISUAL, NO_EXEMPLARS) == ()

    def test_exemplar_boxes_query_a_class_without_phrases(self) -> None:
        board, _ = board_with_boxes_of("van")
        definitions: tuple[ClassDefinition, ...] = (ClassDefinition(name="van", text_queries=()),)
        assert board.prompt_issue(definitions, WITH_EXEMPLAR, frozenset({"van"})) is None
        assert board.reference_only_classes(definitions, WITH_EXEMPLAR, frozenset({"van"})) == ()
        assert board.reference_only_classes(definitions, WITH_EXEMPLAR, NO_EXEMPLARS) == ("van",)

    def test_unqueried_class_is_told_what_it_lacks(self) -> None:
        definitions: tuple[ClassDefinition, ...] = (ClassDefinition(name="van", text_queries=()),)
        board: ReferenceBoard = ReferenceBoard()
        assert board.prompt_issue(definitions, TEXT_ONLY, NO_EXEMPLARS) == (
            "'van' has no text prompt and no reference image. Add a text prompt to the class."
        )
        exemplar_issue: str | None = board.prompt_issue(definitions, WITH_EXEMPLAR, NO_EXEMPLARS)
        assert exemplar_issue is not None
        assert exemplar_issue.startswith("'van' has no text prompt and no exemplar box.")
        assert board.reference_only_classes(definitions, TEXT_ONLY, NO_EXEMPLARS) == ()

    def test_the_first_unqueried_class_is_reported(self) -> None:
        definitions: tuple[ClassDefinition, ...] = (
            ClassDefinition.named("car"),
            ClassDefinition(name="van", text_queries=()),
            ClassDefinition(name="bus", text_queries=()),
        )
        issue: str | None = ReferenceBoard().prompt_issue(definitions, TEXT_ONLY, NO_EXEMPLARS)
        assert issue is not None
        assert issue.startswith("'van'")

    def test_build_classes_refuses_what_prompt_issue_reports(self) -> None:
        board, _ = board_with_boxes_of("van")
        definitions: tuple[ClassDefinition, ...] = (ClassDefinition(name="van", text_queries=()),)
        with pytest.raises(ValueError, match="queried only by reference images"):
            board.build_classes(definitions, TEXT_ONLY, NO_EXEMPLARS)

    def test_build_classes_takes_reference_images_only_from_visual_models(self) -> None:
        board, reference_image = board_with_boxes_of("car", "car")
        definitions: tuple[ClassDefinition, ...] = (ClassDefinition.named("car"), ClassDefinition.named("bus"))
        text_classes: tuple[PromptClass, ...] = board.build_classes(definitions, TEXT_ONLY, NO_EXEMPLARS)
        assert [prompt_class.visual_examples for prompt_class in text_classes] == [(), ()]
        visual_classes: tuple[PromptClass, ...] = board.build_classes(definitions, WITH_VISUAL, NO_EXEMPLARS)
        car, bus = visual_classes
        assert car.phrases == ("car",)
        assert [example.reference_image for example in car.visual_examples] == [reference_image]
        assert car.visual_examples[0].boxes == ((2.0, 2.0, 20.0, 20.0), (2.0, 2.0, 20.0, 20.0))
        assert bus.visual_examples == ()

    def test_build_classes_marks_exemplar_queried_classes(self) -> None:
        definitions: tuple[ClassDefinition, ...] = (
            ClassDefinition(name="van", text_queries=()),
            ClassDefinition.named("car"),
        )
        van, car = ReferenceBoard().build_classes(definitions, WITH_EXEMPLAR, frozenset({"van"}))
        assert van.is_exemplar_queried
        assert not car.is_exemplar_queried
        with pytest.raises(ValueError, match="no exemplar box"):
            ReferenceBoard().build_classes(definitions, WITH_EXEMPLAR, NO_EXEMPLARS)
