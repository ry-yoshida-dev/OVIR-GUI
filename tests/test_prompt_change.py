from ovir_gui.prompting import PromptChange, PromptSignature, QueriedClass


def signature_of(*classes: tuple[str, tuple[str, ...]]) -> PromptSignature:
    return PromptSignature(
        tuple(
            QueriedClass(name=name, phrases=frozenset(phrases), reference_boxes=frozenset())
            for name, phrases in classes
        )
    )


class TestPromptChange:
    """
    A result's prompt is compared with the current one class by class, regardless of order.
    """

    def test_added_removed_and_edited_classes(self) -> None:
        recorded: PromptSignature = signature_of(("person", ("person",)), ("car", ("car",)), ("dog", ("dog",)))
        current: PromptSignature = signature_of(
            ("bus", ("bus",)), ("car", ("car", "suv")), ("dog", ("dog",)), ("cat", ("cat",))
        )
        change: PromptChange = PromptChange.between(recorded, current)
        assert change.added_class_names == ("bus", "cat")
        assert change.removed_class_names == ("person",)
        assert change.edited_class_names == ("car",)
        assert not change.is_unchanged
        assert change.description == "added bus, cat · removed person · edited car"

    def test_reordered_classes_and_phrases_are_unchanged(self) -> None:
        recorded: PromptSignature = signature_of(("car", ("car", "suv")), ("dog", ("dog",)))
        current: PromptSignature = signature_of(("dog", ("dog",)), ("car", ("suv", "car")))
        change: PromptChange = PromptChange.between(recorded, current)
        assert change.is_unchanged
        assert change.description == ""

    def test_only_removed_classes(self) -> None:
        change: PromptChange = PromptChange.between(signature_of(("car", ("car",))), signature_of())
        assert change == PromptChange(added_class_names=(), removed_class_names=("car",), edited_class_names=())
        assert change.description == "removed car"
