import pytest

from ovir_gui.vocabulary import ClassDefinition, ClassVocabulary


def vocabulary_of(*texts: str) -> ClassVocabulary:
    vocabulary: ClassVocabulary = ClassVocabulary()
    vocabulary.replace(ClassDefinition.parse(text) for text in texts)
    return vocabulary


def phrases_of(vocabulary: ClassVocabulary) -> list[tuple[str, ...]]:
    return [definition.text_queries for definition in vocabulary.classes]


class TestClassVocabulary:
    """
    Class names are unique regardless of case, phrases are unique across classes, and edits breaking either rule
    change nothing while ``replace`` drops what breaks them.
    """

    def test_replace_drops_repeated_names_and_used_phrases(self) -> None:
        vocabulary: ClassVocabulary = vocabulary_of("car: car, suv", "Car: van", "truck: SUV, lorry", "bus: CAR")
        assert vocabulary.class_names == ("car", "truck", "bus")
        assert phrases_of(vocabulary) == [("car", "suv"), ("lorry",), ()]

    def test_replace_keeps_phrases_of_dropped_classes_free(self) -> None:
        vocabulary: ClassVocabulary = vocabulary_of("car: car", "CAR: van", "bus: van")
        assert phrases_of(vocabulary) == [("car",), ("van",)]

    def test_replace_matches_the_one_by_one_result_on_many_classes(self) -> None:
        definitions: list[ClassDefinition] = [
            ClassDefinition(name=f"class {index % 700}", text_queries=(f"phrase {index % 900}", f"word {index}"))
            for index in range(2000)
        ]
        vocabulary: ClassVocabulary = ClassVocabulary()
        vocabulary.replace(definitions)
        expected: ClassVocabulary = ClassVocabulary()
        for definition in definitions:
            if expected.index_of(definition.name) is None:
                used_phrases: set[str] = {
                    phrase.casefold() for known in expected.classes for phrase in known.text_queries
                }
                expected.insert(
                    len(expected),
                    definition.with_text_queries(
                        tuple(phrase for phrase in definition.text_queries if phrase.casefold() not in used_phrases)
                    ),
                )
        assert vocabulary.classes == expected.classes

    def test_index_of_ignores_case_and_whitespace(self) -> None:
        vocabulary: ClassVocabulary = vocabulary_of("traffic light", "car")
        assert vocabulary.index_of("  Traffic   LIGHT ") == 0
        assert vocabulary.index_of("bus") is None

    def test_insert_refuses_a_used_name_or_phrase(self) -> None:
        vocabulary: ClassVocabulary = vocabulary_of("car: car, suv")
        with pytest.raises(ValueError, match="already exists"):
            vocabulary.insert(1, ClassDefinition.named("CAR"))
        with pytest.raises(ValueError, match="already a prompt of the class 'car'"):
            vocabulary.insert(1, ClassDefinition(name="jeep", text_queries=("Suv",)))
        assert vocabulary.class_names == ("car",)

    def test_insert_clamps_the_position(self) -> None:
        vocabulary: ClassVocabulary = vocabulary_of("car", "bus")
        vocabulary.insert(-3, ClassDefinition.named("dog"))
        vocabulary.insert(99, ClassDefinition.named("cat"))
        assert vocabulary.class_names == ("dog", "car", "bus", "cat")

    def test_insert_phrases_skips_own_and_refuses_others(self) -> None:
        vocabulary: ClassVocabulary = vocabulary_of("car: car, suv", "bus")
        vocabulary.insert_phrases(0, -1, ["SUV", "van", " van "])
        assert phrases_of(vocabulary)[0] == ("van", "car", "suv")
        with pytest.raises(ValueError, match="already a prompt of the class 'bus'"):
            vocabulary.insert_phrases(0, 0, ["taxi", "Bus"])
        assert phrases_of(vocabulary)[0] == ("van", "car", "suv")

    def test_move_phrase_within_a_class_counts_the_position_before_taking_it_out(self) -> None:
        vocabulary: ClassVocabulary = vocabulary_of("car: a, b, c, d")
        vocabulary.move_phrase(0, 0, 0, 3)
        assert phrases_of(vocabulary)[0] == ("b", "c", "a", "d")
        vocabulary.move_phrase(0, 3, 0, 0)
        assert phrases_of(vocabulary)[0] == ("d", "b", "c", "a")
        vocabulary.move_phrase(0, 1, 0, 1)
        assert phrases_of(vocabulary)[0] == ("d", "b", "c", "a")

    def test_move_phrase_to_another_class(self) -> None:
        vocabulary: ClassVocabulary = vocabulary_of("car: car, suv", "truck: truck")
        vocabulary.move_phrase(0, 1, 1, 0)
        assert phrases_of(vocabulary) == [("car",), ("suv", "truck")]

    def test_move_phrase_to_a_missing_class_changes_nothing(self) -> None:
        vocabulary: ClassVocabulary = vocabulary_of("car: car, suv")
        with pytest.raises(IndexError):
            vocabulary.move_phrase(0, 1, 5, 0)
        assert phrases_of(vocabulary) == [("car", "suv")]

    def test_promote_phrase_clamps_the_position(self) -> None:
        vocabulary: ClassVocabulary = vocabulary_of("car: car, suv, van", "bus")
        assert vocabulary.promote_phrase(0, 1, -2) == 0
        assert list(vocabulary.class_names) == ["suv", "car", "bus"]
        assert vocabulary.promote_phrase(1, 1, 99) == 3
        assert list(vocabulary.class_names) == ["suv", "car", "bus", "van"]
        assert phrases_of(vocabulary) == [("suv",), ("car",), ("bus",), ("van",)]

    def test_promote_phrase_refuses_an_existing_name(self) -> None:
        vocabulary: ClassVocabulary = vocabulary_of("car: car, Bus", "bus: coach")
        with pytest.raises(ValueError, match="already exists"):
            vocabulary.promote_phrase(0, 1, 0)
        assert phrases_of(vocabulary) == [("car", "Bus"), ("coach",)]

    def test_rename_class_changes_only_the_case(self) -> None:
        vocabulary: ClassVocabulary = vocabulary_of("car", "bus: coach")
        previous: ClassDefinition = vocabulary.rename_class(0, "Car")
        assert previous == ClassDefinition.named("car")
        assert vocabulary.classes[0] == ClassDefinition.named("Car")
        vocabulary.rename_class(1, "BUS")
        assert vocabulary.classes[1] == ClassDefinition(name="BUS", text_queries=("coach",))

    def test_rename_class_refuses_a_used_name_or_phrase(self) -> None:
        vocabulary: ClassVocabulary = vocabulary_of("car", "bus: coach")
        with pytest.raises(ValueError, match="already exists"):
            vocabulary.rename_class(0, "Bus")
        with pytest.raises(ValueError, match="already a prompt of the class 'bus'"):
            vocabulary.rename_class(0, "coach")
        assert vocabulary.class_names == ("car", "bus")

    def test_rename_phrase(self) -> None:
        vocabulary: ClassVocabulary = vocabulary_of("car: car, suv", "bus")
        vocabulary.rename_phrase(0, 1, "  sport   utility ")
        assert phrases_of(vocabulary)[0] == ("car", "sport utility")
        with pytest.raises(ValueError, match="unique"):
            vocabulary.rename_phrase(0, 1, "CAR")
        with pytest.raises(ValueError, match="already a prompt of the class 'bus'"):
            vocabulary.rename_phrase(0, 1, "bus")
        assert phrases_of(vocabulary)[0] == ("car", "sport utility")

    def test_removing_ignores_unknown_positions(self) -> None:
        vocabulary: ClassVocabulary = vocabulary_of("car: car, suv", "bus", "dog")
        vocabulary.remove_phrases(0, (0, 7))
        vocabulary.remove_classes((1, 9))
        assert vocabulary.class_names == ("car", "dog")
        assert phrases_of(vocabulary) == [("suv",), ("dog",)]
