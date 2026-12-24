import json

import pytest

from ovir_gui.data_types import JsonObject
from ovir_gui.web.json_encoder import JsonEncoder


class TestJsonEncoder:
    """A document whose list is encoded entry by entry reads like one encoded at once."""

    @pytest.mark.parametrize("entry_count", [0, 1, 3])
    def test_list_joins_the_other_members(self, entry_count: int) -> None:
        document: JsonObject = {"path": 'a "quoted" 写真.png', "since": None}
        entries: list[JsonObject] = [{"frame": index, "score": 0.5} for index in range(entry_count)]
        encoded: bytes = JsonEncoder.encode_with_list(document, "frames", map(JsonEncoder.encode, entries))
        assert json.loads(encoded) == {**document, "frames": entries}

    def test_numbers_that_are_not_finite_become_null(self) -> None:
        assert JsonEncoder.encode([float("nan"), float("inf"), 1.5]) == b"[null,null,1.5]"

    @pytest.mark.parametrize("document", [{}, {"frames": 1}])
    def test_list_must_be_one_more_member(self, document: JsonObject) -> None:
        with pytest.raises(ValueError, match="frames"):
            JsonEncoder.encode_with_list(document, "frames", [])
