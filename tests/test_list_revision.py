from ovir_gui.web.payloads.list_revision import ListRevision


class TestListRevision:
    """Revisions a browser can follow from, until the list changes shape or the server runs again."""

    def test_only_a_change_counts_a_generation(self) -> None:
        revision: ListRevision = ListRevision()
        revision.advance(False, False)
        assert revision.generation == 0
        revision.advance(True, False)
        assert revision.generation == 1

    def test_revisions_since_the_last_change_of_shape_are_followed(self) -> None:
        revision: ListRevision = ListRevision()
        revision.advance(False, True)
        held: str = revision.text
        revision.advance(True, False)
        assert revision.base_generation(held) == 1
        revision.advance(False, True)
        assert revision.base_generation(held) is None
        assert revision.base_generation(revision.text) == 3

    def test_revisions_of_another_run_or_malformed_are_not_followed(self) -> None:
        revision: ListRevision = ListRevision()
        revision.advance(True, True)
        assert revision.base_generation(None) is None
        assert revision.base_generation("elsewhere.1") is None
        assert revision.base_generation(revision.text.partition(".")[0] + ".x") is None
        assert revision.base_generation(revision.text.partition(".")[0] + ".9") is None
