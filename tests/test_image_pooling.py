from dataclasses import replace

import pytest
from image_encoding import EncoderBackend

from ovir_gui.inference import (
    ClassificationModel,
    DeviceAvailability,
    ModelSelection,
    ModelSelector,
    PresetCatalog,
    RecognitionModel,
)
from ovir_gui.inference.models.classification.image_pooling import ImagePooling
from ovir_gui.results import RecognitionTask

FAMILIES: list[tuple[str, str, str]] = [
    ("clip", "openai_vit_b32", "class_token"),
    ("siglip", "v2_base_patch16_224", "attention"),
]


class TestImagePooling:
    """
    Sessions and profiles keep naming the pooling of a classifier, which the library takes as one switch.
    """

    @pytest.fixture
    def selector(self) -> ModelSelector:
        return ModelSelector(PresetCatalog.from_packages(), DeviceAvailability.detect())

    @pytest.mark.parametrize(("backend", "preset_name", "trained"), FAMILIES)
    def test_poolings_keep_their_names(
        self, selector: ModelSelector, backend: str, preset_name: str, trained: str
    ) -> None:
        assert ClassificationModel.image_poolings_of(backend) == (trained, "patch_mean")
        selection: ModelSelection = selector.preset_setup(
            RecognitionTask.CLASSIFICATION, backend, preset_name
        ).as_selection()
        assert selection.image_pooling == trained
        for pooling in (trained, "patch_mean"):
            model: RecognitionModel = selector.model_of(selector.setup_of(replace(selection, image_pooling=pooling)))
            assert isinstance(model, ClassificationModel)
            assert model.settings.encoder.features.is_patch_mean_embedded is (pooling == "patch_mean")
            assert model.overrides.image_pooling == pooling
            assert model.options[0].value == pooling

    def test_pooling_of_another_family_is_refused(self, selector: ModelSelector) -> None:
        model: RecognitionModel = selector.base_model(RecognitionTask.CLASSIFICATION, "clip", "openai_vit_b32")
        assert isinstance(model, ClassificationModel)
        with pytest.raises(ValueError, match="does not offer"):
            _ = ImagePooling.ATTENTION.applied_to(model.settings.encoder)

    def test_encoder_that_does_not_classify_has_no_pooling(self) -> None:
        with pytest.raises(ValueError, match="not a classifier family"):
            _ = ImagePooling.trained_of(EncoderBackend.DINO)
