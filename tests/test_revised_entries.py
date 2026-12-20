from ovir_gui.web.payloads.revised_entries import RevisedEntries


class TestRevisedEntries:
    """Lists sent to browsers whole, or as the entries changed since the revision a browser holds."""

    def test_a_browser_without_the_list_gets_every_entry(self) -> None:
        entries: RevisedEntries = RevisedEntries()
        entries.update([("a", {"n": 1}), ("b", {"n": 2})])
        assert entries.since(None) == (None, [{"n": 1}, {"n": 2}])
        assert entries.since("elsewhere.1") == (None, [{"n": 1}, {"n": 2}])

    def test_a_browser_holding_the_list_gets_the_changed_entries(self) -> None:
        entries: RevisedEntries = RevisedEntries()
        entries.update([("a", {"n": 1}), ("b", {"n": 2})])
        held: str = entries.revision
        entries.update([("a", {"n": 1}), ("b", {"n": 2})])
        assert entries.revision == held
        assert entries.since(held) == (held, [])
        entries.update([("a", {"n": 1}), ("b", {"n": 3})])
        assert entries.revision != held
        assert entries.since(held) == (held, [{"n": 3}])

    def test_other_keys_send_the_whole_list(self) -> None:
        entries: RevisedEntries = RevisedEntries()
        entries.update([("a", {"n": 1}), ("b", {"n": 2})])
        held: str = entries.revision
        entries.update([("b", {"n": 2}), ("a", {"n": 1})])
        assert entries.since(held) == (None, [{"n": 2}, {"n": 1}])
        reordered: str = entries.revision
        entries.update([("b", {"n": 2})])
        assert entries.since(reordered) == (None, [{"n": 2}])
