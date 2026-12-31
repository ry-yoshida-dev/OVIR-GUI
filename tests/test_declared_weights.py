from pathlib import Path

import pytest
from image_encoding import EncoderBackend
from model_downloader import HubSnapshot, ModelWeights, WeightsSettings

from ovir_gui.inference import WeightsStorage
from ovir_gui.inference.weights.declared import DeclaredWeights

REPOSITORY: str = "openai/clip-vit-base-patch32"
NAME: str = "clip-vit-base-patch32"
OTHER_COMMIT_HASH: str = "0123456789abcdef0123456789abcdef01234567"


def declared_snapshot() -> HubSnapshot:
    weights: ModelWeights = EncoderBackend.CLIP.checkpoint_loader.WEIGHTS.get(NAME)
    assert isinstance(weights.files, HubSnapshot)
    return weights.files


def cache_files(hub_cache: Path, revision: str, names: list[str]) -> None:
    repository: Path = hub_cache / ("models--" + REPOSITORY.replace("/", "--"))
    for name in names:
        file: Path = repository / "snapshots" / revision / name
        file.parent.mkdir(parents=True, exist_ok=True)
        _ = file.write_text("content")


class TestDeclaredWeights:
    """
    Weights the libraries name by short names go by their hub ids, and are complete with every declared file at the
    declared revision, whatever the latest revision of the repository is.
    """

    @pytest.mark.parametrize(
        ("name", "weights_path"),
        [
            (NAME, REPOSITORY),
            (REPOSITORY, REPOSITORY),
            ("owlv2-base-patch16-ensemble", "google/owlv2-base-patch16-ensemble"),
            ("sam2.1-hiera-tiny", "facebook/sam2.1-hiera-tiny"),
            ("facebook/sam3", "facebook/sam3"),
            ("yoloe-11l-seg.pt", "yoloe-11l-seg.pt"),
        ],
    )
    def test_weights_go_by_their_hub_id(self, name: str, weights_path: str) -> None:
        assert DeclaredWeights.path_of(WeightsSettings(name=name)) == weights_path

    def test_every_declared_file_makes_weights_complete(self, tmp_path: Path) -> None:
        names: list[str] = [file.path for file in declared_snapshot().files]
        storage: WeightsStorage = WeightsStorage(tmp_path, [])
        assert not storage.is_complete(REPOSITORY)
        cache_files(tmp_path, declared_snapshot().revision, names[1:])
        assert not storage.is_complete(REPOSITORY)
        cache_files(tmp_path, declared_snapshot().revision, names[:1])
        assert storage.is_complete(REPOSITORY)

    def test_another_revision_is_not_the_declared_one(self, tmp_path: Path) -> None:
        cache_files(tmp_path, OTHER_COMMIT_HASH, [file.path for file in declared_snapshot().files])
        assert not WeightsStorage(tmp_path, []).is_complete(REPOSITORY)
