from collections.abc import Iterator
from pathlib import Path
from typing import cast

import cv2
import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx import Response

from ovir_gui.inference import DeviceAvailability, ModelSelector, PresetCatalog
from ovir_gui.web import EmbeddingPolicy, WebApplication
from ovir_gui.workspace import WorkspaceStores

ACCESS_TOKEN = "test-token"
IMAGE_WIDTH = 64
IMAGE_HEIGHT = 48
JsonDict = dict[str, object]


class TestPicturePromptRoutes:
    """
    Exemplar boxes and object marks are drawn on open pictures, shown in the state and remembered, and every
    segmentation model can be used in every way it offers; no model is loaded.
    """

    @pytest.fixture
    def media_directory(self, tmp_path: Path) -> Path:
        directory: Path = tmp_path / "media"
        directory.mkdir()
        for name in ("first.png", "second.png"):
            _ = cv2.imwrite(str(directory / name), np.zeros((IMAGE_HEIGHT, IMAGE_WIDTH, 3), dtype=np.uint8))
        return directory

    @pytest.fixture
    def client(self, tmp_path: Path, media_directory: Path) -> Iterator[TestClient]:
        application: FastAPI = WebApplication(
            ModelSelector(PresetCatalog.from_packages(), DeviceAvailability.detect()),
            WorkspaceStores.in_directory(tmp_path / "data"),
            [],
            tmp_path,
            ACCESS_TOKEN,
            "ovir_gui_test",
            EmbeddingPolicy(),
        ).build()
        with TestClient(application) as client:
            _ = client.get(f"/?token={ACCESS_TOKEN}")
            assert client.put("/api/inference", json={"mode": "shown", "is_auto": False}).status_code == 200
            paths: list[str] = [str(media_directory / "first.png"), str(media_directory / "second.png")]
            assert client.post("/api/media/open", json={"paths": paths}).status_code == 200
            yield client

    @staticmethod
    def switch_to_segmentation(client: TestClient, media_directory: Path) -> None:
        assert client.put("/api/task", json={"task": "segmentation"}).status_code == 200
        paths: list[str] = [str(media_directory / "first.png"), str(media_directory / "second.png")]
        assert client.post("/api/media/open", json={"paths": paths}).status_code == 200

    @staticmethod
    def picture_prompt(client: TestClient) -> JsonDict:
        state: JsonDict = client.get("/api/state").json()
        prompt: object = state["picture_prompt"]
        assert isinstance(prompt, dict)
        return prompt

    def test_marks_get_new_object_ids_and_are_refined(self, client: TestClient, media_directory: Path) -> None:
        picture: JsonDict = {"path": str(media_directory / "first.png"), "frame": None}
        created: Response = client.put(
            "/api/prompts/marks", json={**picture, "class_name": "person", "positive_points": [[10, 12]]}
        )
        assert created.status_code == 200
        object_id: object = created.json()["object_id"]
        assert object_id == 1
        refined: Response = client.put(
            "/api/prompts/marks",
            json={
                **picture,
                "object_id": object_id,
                "class_name": "person",
                "positive_points": [[10, 12]],
                "negative_points": [[20, 22]],
                "box": [2, 2, 30, 30],
            },
        )
        assert refined.json() == {"object_id": 1}
        prompt: JsonDict = self.picture_prompt(client)
        assert prompt["marks"] == [
            {
                "object_id": 1,
                "class_name": "person",
                "positive_points": [[10.0, 12.0]],
                "negative_points": [[20.0, 22.0]],
                "box": [2.0, 2.0, 30.0, 30.0],
            }
        ]
        assert prompt["next_object_id"] == 2

    def test_exemplars_are_added_and_removed(self, client: TestClient, media_directory: Path) -> None:
        picture: JsonDict = {"path": str(media_directory / "first.png"), "frame": None}
        for is_positive in (True, False):
            response: Response = client.post(
                "/api/prompts/exemplars",
                json={**picture, "class_name": "car", "box": [1, 1, 20, 20], "is_positive": is_positive},
            )
            assert response.status_code == 200
        assert [entry["is_positive"] for entry in self.exemplars(client)] == [True, False]
        removed: JsonDict = {**picture, "exemplar_id": self.exemplars(client)[0]["exemplar_id"]}
        for _ in range(2):
            assert client.post("/api/prompts/exemplars/remove", json=removed).status_code == 200
        assert [entry["is_positive"] for entry in self.exemplars(client)] == [False]

    def test_clearing_is_undone_and_redone(self, client: TestClient, media_directory: Path) -> None:
        path: str = str(media_directory / "first.png")
        picture: JsonDict = {"path": path, "frame": None}
        for box in ([1, 1, 20, 20], [5, 5, 30, 30]):
            response: Response = client.post(
                "/api/prompts/exemplars", json={**picture, "class_name": "car", "box": box, "is_positive": True}
            )
            assert response.status_code == 200
        assert client.post("/api/prompts/clear", json=picture).status_code == 200
        assert self.exemplars(client) == []
        assert self.picture_prompt(client)["can_undo"] is True
        assert client.post("/api/prompts/undo", json={"path": path}).status_code == 200
        assert len(self.exemplars(client)) == 2
        assert self.picture_prompt(client)["can_redo"] is True
        assert client.post("/api/prompts/redo", json={"path": path}).status_code == 200
        assert self.exemplars(client) == []
        assert client.post("/api/prompts/redo", json={"path": path}).status_code == 400

    def exemplars(self, client: TestClient) -> list[JsonDict]:
        exemplars: object = self.picture_prompt(client)["exemplars"]
        assert isinstance(exemplars, list)
        return [entry for entry in exemplars if isinstance(entry, dict)]

    def test_drawings_of_unknown_classes_are_refused(self, client: TestClient, media_directory: Path) -> None:
        picture: JsonDict = {"path": str(media_directory / "first.png"), "frame": None}
        for class_name in ("unicorn", " "):
            response: Response = client.put(
                "/api/prompts/marks", json={**picture, "class_name": class_name, "box": [1, 1, 5, 5]}
            )
            assert response.status_code == 400
        assert self.picture_prompt(client)["marks"] == []

    @staticmethod
    def segmentation_model(client: TestClient) -> JsonDict:
        return cast(JsonDict, client.get("/api/state").json()["model"])

    def choose_segmenter(self, client: TestClient, family: str, preset: str) -> None:
        assert client.put("/api/task", json={"task": "segmentation"}).status_code == 200
        response: Response = client.put("/api/model/preset", json={"family": family, "preset_name": preset})
        assert response.status_code == 200

    @staticmethod
    def use(client: TestClient, target: str, is_tracking: bool | None) -> Response:
        return client.put("/api/model/usage", json={"target": target, "is_tracking": is_tracking})

    def test_segmentation_weights_are_offered_once(self, client: TestClient) -> None:
        assert client.put("/api/task", json={"task": "segmentation"}).status_code == 200
        families: list[JsonDict] = cast(list[JsonDict], self.segmentation_model(client)["families"])
        weights_paths: list[object] = [
            preset["weights_path"] for family in families for preset in cast(list[JsonDict], family["presets"])
        ]
        assert len(weights_paths) == len(set(weights_paths))

    @pytest.mark.parametrize(
        ("family", "preset", "targets", "is_tracking_available"),
        [
            ("sam3", "original", ["all_matches", "everything"], True),
            ("sam3", "litetext_s0", ["all_matches"], False),
            ("sam2", "hiera_tiny", ["all_matches", "everything"], True),
            ("sam", "vit_base", ["all_matches", "everything"], False),
            ("florence2", "base", ["all_matches", "single_match"], False),
        ],
    )
    def test_models_offer_the_usages_they_run(
        self, client: TestClient, family: str, preset: str, targets: list[str], is_tracking_available: bool
    ) -> None:
        self.choose_segmenter(client, family, preset)
        usage: JsonDict = cast(JsonDict, self.segmentation_model(client)["usage"])
        offered: list[JsonDict] = cast(list[JsonDict], usage["targets"])
        assert [entry["value"] for entry in offered if entry["is_available"]] == targets
        assert usage["is_tracking_available"] is is_tracking_available
        assert (usage["target"], usage["is_tracking"]) == ("all_matches", False)

    @pytest.mark.parametrize(
        ("family", "preset", "target", "is_tracking", "backend", "drawing_kinds"),
        [
            ("sam3", "original", "all_matches", False, "sam3", {"exemplar": True, "mark": True}),
            ("sam3", "original", "all_matches", True, "concept_tracker/sam3", {"exemplar": False, "mark": True}),
            ("sam3", "original", "everything", False, "mask_generation/sam3", {"exemplar": False, "mark": False}),
            ("sam3", "litetext_s0", "all_matches", False, "sam3", {"exemplar": True, "mark": False}),
            ("sam2", "hiera_tiny", "all_matches", True, "tracker/sam2", {"exemplar": False, "mark": True}),
            ("florence2", "base", "single_match", False, "florence2_referring", {"exemplar": False, "mark": True}),
        ],
    )
    def test_usage_decides_the_model_that_runs(
        self,
        client: TestClient,
        family: str,
        preset: str,
        target: str,
        is_tracking: bool,
        backend: str,
        drawing_kinds: dict[str, bool],
    ) -> None:
        self.choose_segmenter(client, family, preset)
        assert self.use(client, target, is_tracking).status_code == 200
        model: JsonDict = self.segmentation_model(client)
        assert model["family"] == family
        assert cast(JsonDict, model["selection"])["backend"] == backend
        assert model["drawing_kinds"] == [
            {"value": kind, "is_used": is_used} for kind, is_used in drawing_kinds.items()
        ]
        assert model["is_sequential"] is is_tracking

    def test_unavailable_usages_are_refused_or_not_tracked(self, client: TestClient) -> None:
        self.choose_segmenter(client, "sam3", "original")
        assert self.use(client, "single_match", False).status_code == 400
        assert self.use(client, "everything", True).status_code == 200
        usage: JsonDict = cast(JsonDict, self.segmentation_model(client)["usage"])
        assert (usage["target"], usage["is_tracking"]) == ("everything", False)

    def test_detection_has_no_usage(self, client: TestClient) -> None:
        assert self.segmentation_model(client)["usage"] is None
        assert self.use(client, "everything", False).status_code == 400

    def test_another_model_keeps_the_usage_it_offers(self, client: TestClient) -> None:
        self.choose_segmenter(client, "sam3", "original")
        assert self.use(client, "everything", False).status_code == 200
        self.choose_segmenter(client, "sam2", "hiera_tiny")
        assert cast(JsonDict, self.segmentation_model(client)["usage"])["target"] == "everything"
        self.choose_segmenter(client, "florence2", "base")
        assert cast(JsonDict, self.segmentation_model(client)["usage"])["target"] == "all_matches"

    def test_returning_to_a_usage_restores_its_thresholds(self, client: TestClient) -> None:
        self.choose_segmenter(client, "sam2", "hiera_tiny")
        selection: JsonDict = cast(JsonDict, self.segmentation_model(client)["selection"])
        assert client.put("/api/model", json={**selection, "nms_iou_threshold": 0.3}).status_code == 200
        assert self.use(client, "all_matches", True).status_code == 200
        assert self.use(client, "all_matches", False).status_code == 200
        assert cast(JsonDict, self.segmentation_model(client)["selection"])["nms_iou_threshold"] == 0.3

    def test_tracking_is_kept_while_everything_is_segmented(self, client: TestClient) -> None:
        self.choose_segmenter(client, "sam2", "hiera_tiny")
        for is_tracking in (True, False):
            assert self.use(client, "all_matches", is_tracking).status_code == 200
            assert self.use(client, "everything", None).status_code == 200
            assert cast(JsonDict, self.segmentation_model(client)["usage"])["is_tracking"] is False
            assert self.use(client, "all_matches", None).status_code == 200
            assert cast(JsonDict, self.segmentation_model(client)["usage"])["is_tracking"] is is_tracking

    def batch_size(self, client: TestClient) -> object:
        return cast(JsonDict, self.segmentation_model(client)["selection"])["batch_size"]

    def test_usages_run_with_their_own_batch_size_until_it_is_changed(self, client: TestClient) -> None:
        self.choose_segmenter(client, "sam2", "hiera_tiny")
        assert self.batch_size(client) == 4
        assert self.use(client, "everything", None).status_code == 200
        assert self.batch_size(client) is None
        assert self.use(client, "all_matches", None).status_code == 200
        assert self.batch_size(client) == 4
        selection: JsonDict = cast(JsonDict, self.segmentation_model(client)["selection"])
        assert client.put("/api/model", json={**selection, "batch_size": 8}).status_code == 200
        assert self.use(client, "everything", None).status_code == 200
        assert self.use(client, "all_matches", None).status_code == 200
        assert self.batch_size(client) == 8

    def test_detection_offers_no_drawing(self, client: TestClient) -> None:
        assert client.get("/api/state").json()["model"]["drawing_kinds"] == []

    def test_classes_count_their_drawings(self, client: TestClient, media_directory: Path) -> None:
        self.switch_to_segmentation(client, media_directory)
        first: JsonDict = {"path": str(media_directory / "first.png"), "frame": None}
        second: JsonDict = {"path": str(media_directory / "second.png"), "frame": None}
        for picture in (first, second):
            _ = client.put("/api/prompts/marks", json={**picture, "class_name": "person", "box": [1, 1, 9, 9]})
        _ = client.post(
            "/api/prompts/exemplars", json={**first, "class_name": "person", "box": [2, 2, 8, 8], "is_positive": True}
        )
        classes: object = client.get("/api/state").json()["classes"]
        assert isinstance(classes, list)
        counts: dict[str, tuple[object, object]] = {
            str(entry["name"]): (entry["exemplar_count"], entry["object_count"])
            for entry in classes
            if isinstance(entry, dict)
        }
        assert counts["person"] == (1, 2)

    def test_classes_list_their_drawings_by_picture(self, client: TestClient, media_directory: Path) -> None:
        self.switch_to_segmentation(client, media_directory)
        first: JsonDict = {"path": str(media_directory / "first.png"), "frame": None}
        second: JsonDict = {"path": str(media_directory / "second.png"), "frame": None}
        _ = client.put("/api/prompts/marks", json={**second, "class_name": "person", "positive_points": [[4, 5]]})
        _ = client.put("/api/prompts/marks", json={**first, "class_name": "person", "box": [1, 1, 9, 9]})
        _ = client.post(
            "/api/prompts/exemplars", json={**first, "class_name": "person", "box": [2, 2, 8, 8], "is_positive": False}
        )
        classes: list[JsonDict] = client.get("/api/state").json()["classes"]
        person: JsonDict = next(entry for entry in classes if entry["name"] == "person")
        drawings: list[JsonDict] = cast(list[JsonDict], person["drawings"])
        assert [(entry["label"], entry["kind"]) for entry in drawings] == [
            ("first.png", "exemplar"),
            ("first.png", "mark"),
            ("second.png", "mark"),
        ]
        [exemplar] = drawings[0]["boxes"]
        assert (exemplar["box"], exemplar["is_positive"]) == ([2, 2, 8, 8], False)
        assert drawings[1]["box"] == [1, 1, 9, 9]
        assert drawings[2]["positive_points"] == [[4, 5]]

    @pytest.mark.parametrize(
        ("stored", "running", "preset"),
        [("promptable/sam2", "sam2", "hiera_tiny"), ("tracker/sam3", "concept_tracker/sam3", "original")],
    )
    def test_presets_reading_marks_only_move_to_the_model_reading_both(
        self, client: TestClient, stored: str, running: str, preset: str
    ) -> None:
        self.choose_segmenter(client, "sam3", "original")
        selection: JsonDict = cast(JsonDict, self.segmentation_model(client)["selection"])
        response: Response = client.put("/api/model", json={**selection, "backend": stored, "preset_name": preset})
        assert response.status_code == 200
        moved: JsonDict = cast(JsonDict, self.segmentation_model(client)["selection"])
        assert (moved["backend"], moved["preset_name"]) == (running, preset)

    def test_backends_are_not_model_families(self, client: TestClient) -> None:
        assert client.put("/api/task", json={"task": "segmentation"}).status_code == 200
        response: Response = client.put(
            "/api/model/preset", json={"family": "mask_generation/sam3", "preset_name": "original"}
        )
        assert response.status_code == 400

    def test_drawings_survive_a_restart(self, tmp_path: Path, client: TestClient, media_directory: Path) -> None:
        picture: JsonDict = {"path": str(media_directory / "second.png"), "frame": None}
        _ = client.put("/api/prompts/marks", json={**picture, "class_name": "dog", "box": [3, 3, 9, 9]})
        stored: str = (tmp_path / "data" / "picture_prompts.json").read_text(encoding="utf-8")
        assert '"class": "dog"' in stored

    def test_mark_model_without_marks_tells_to_mark_objects(self, client: TestClient, media_directory: Path) -> None:
        self.switch_to_segmentation(client, media_directory)
        self.choose_segmenter(client, "sam2", "hiera_tiny")
        assert self.use(client, "all_matches", True).status_code == 200
        for request in ("/api/run", "/api/run-all"):
            reply: JsonDict = client.post(request, json={"is_skipping_approved": False}).json()
            assert reply["status"] == "rejected"
            assert "segments the objects you mark" in str(reply["message"])
