import pytest

from ovir_gui.vocabulary import ClassDefinition, ClassVocabulary


class TestClassPromotion:
    """
    A prompt becomes a class of its own, or stays where it is when it cannot name a class.
    """

    def test_prompt_becomes_a_class(self) -> None:
        vocabulary: ClassVocabulary = self._vocabulary_of(ClassDefinition("car", ("car", "taxi")))
        assert vocabulary.promote_phrase(0, 1, 1) == 1
        assert vocabulary.classes == (ClassDefinition.named("car"), ClassDefinition.named("taxi"))

    def test_prompt_that_cannot_name_a_class_stays(self) -> None:
        car: ClassDefinition = ClassDefinition("car", ("car", "ratio 1:2"))
        vocabulary: ClassVocabulary = self._vocabulary_of(car)
        with pytest.raises(ValueError):
            _ = vocabulary.promote_phrase(0, 1, 1)
        assert vocabulary.classes == (car,)

    def test_moving_a_prompt_to_a_missing_class_changes_nothing(self) -> None:
        car: ClassDefinition = ClassDefinition("car", ("car", "taxi"))
        vocabulary: ClassVocabulary = self._vocabulary_of(car)
        with pytest.raises(IndexError):
            vocabulary.move_phrase(0, 1, 5, 0)
        assert vocabulary.classes == (car,)

    @staticmethod
    def _vocabulary_of(definition: ClassDefinition) -> ClassVocabulary:
        vocabulary: ClassVocabulary = ClassVocabulary()
        vocabulary.insert(0, definition)
        return vocabulary
