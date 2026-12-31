from pathlib import Path

import pytest
from PIL import Image

from ovir_gui.prompting import ReferenceBox, ReferenceImage
from ovir_gui.storage import ClassSet, ClassSetArchive, ClassSetStore
from ovir_gui.vocabulary import ClassDefinition


class TestClassSetStore:
    """
    Saved class sets keep their classes, prompts, reference boxes and reference pixels.
    """

    @pytest.fixture
    def store(self, tmp_path: Path) -> ClassSetStore:
        return ClassSetStore(tmp_path / "data")

    @pytest.fixture
    def class_set(self) -> ClassSet:
        red: Image.Image = Image.new("RGB", (12, 8), (255, 0, 0))
        blue: Image.Image = Image.new("RGB", (6, 6), (0, 0, 255))
        red_image: ReferenceImage = ReferenceImage.from_image("red.png", red)
        blue_image: ReferenceImage = ReferenceImage.from_image("blue.png", blue)
        return ClassSet(
            classes=(ClassDefinition("車", ("car", "suv")), ClassDefinition("dog", ("dog",))),
            reference_boxes=(
                ReferenceBox(reference_image=red_image, class_name="車", left=1.0, top=2.0, right=9.5, bottom=7.0),
                ReferenceBox(reference_image=blue_image, class_name="dog", left=0.0, top=0.0, right=3.0, bottom=3.0),
            ),
            reference_pixels={red_image: red, blue_image: blue},
        )

    def test_class_set_is_read_back(self, store: ClassSetStore, class_set: ClassSet) -> None:
        store.write_class_set("街", class_set)
        loaded: ClassSet = store.read_class_set("街")
        assert loaded.classes == class_set.classes
        assert loaded.reference_boxes == class_set.reference_boxes
        for image, pixels in class_set.reference_pixels.items():
            assert loaded.reference_pixels[image].tobytes() == pixels.tobytes()
        assert store.entries[0].summary is not None
        assert store.entries[0].summary.reference_image_count == 2

    def test_one_reference_image_is_read_alone(self, store: ClassSetStore, class_set: ClassSet) -> None:
        store.write_class_set("set", class_set)
        for image, pixels in class_set.reference_pixels.items():
            assert store.read_reference_image("set", image.digest).tobytes() == pixels.tobytes()
        with pytest.raises(ValueError, match="no reference image"):
            _ = store.read_reference_image("set", "0" * 64)

    def test_hidden_files_are_not_listed(self, store: ClassSetStore, class_set: ClassSet) -> None:
        store.write_class_set("good", class_set)
        _ = (store.class_set_directory / "._good.ovirset").write_bytes(b"macOS metadata")
        assert store.class_set_names == ("good",)
        assert [entry.name for entry in store.entries] == ["good"]

    def test_set_whose_suffix_is_in_capitals_is_used_like_any_other(
        self, store: ClassSetStore, class_set: ClassSet
    ) -> None:
        store.write_class_set("good", class_set)
        store.write_class_set("other", class_set)
        lower: Path = store.class_set_directory / "other.ovirset"
        _ = lower.rename(lower.with_name("moved")).rename(lower.with_name("other.OVIRSET"))
        assert [entry.name for entry in store.entries] == ["good", "other"]
        assert store.read_class_set("other").classes == class_set.classes

    def test_unreadable_set_is_listed_without_a_summary(self, store: ClassSetStore) -> None:
        store.class_set_directory.mkdir(parents=True)
        _ = (store.class_set_directory / "broken.ovirset").write_bytes(b"not a zip file")
        assert store.entries[0].summary is None
        with pytest.raises(ValueError, match="broken"):
            _ = store.read_class_set("broken")

    def test_rename_refuses_the_name_of_another_set(self, store: ClassSetStore, class_set: ClassSet) -> None:
        store.write_class_set("first", class_set)
        store.write_class_set("second", class_set)
        with pytest.raises(FileExistsError):
            store.rename_class_set("first", "second")
        store.rename_class_set("first", "First")
        assert store.class_set_names == ("First", "second")
        store.delete_class_set("second")
        assert store.class_set_names == ("First",)

    def test_import_copies_valid_archives_only(self, store: ClassSetStore, class_set: ClassSet, tmp_path: Path) -> None:
        source: Path = tmp_path / "shared.ovirset"
        ClassSetArchive(source).write(class_set)
        store.import_archive(source, "shared")
        assert store.read_class_set("shared").classes == class_set.classes
        _ = source.write_bytes(b"not a zip file")
        with pytest.raises(ValueError, match="shared"):
            store.import_archive(source, "shared")
        assert store.read_class_set("shared").classes == class_set.classes

    @pytest.mark.parametrize("name", ["", " ", ".hidden", "a/b", "a\\b", "a:b"])
    def test_names_unusable_as_files_are_refused(self, store: ClassSetStore, class_set: ClassSet, name: str) -> None:
        with pytest.raises(ValueError, match="Class set name"):
            store.write_class_set(name, class_set)
