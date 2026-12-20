from dataclasses import dataclass

import pytest

from ovir_gui.workspace.step_history import StepHistory


@dataclass(frozen=True)
class NamedStep:
    description: str


class TestStepHistory:
    """
    Changes are undone and redone in turn for their owner only, a new change forgets the undone ones, and the oldest
    changes are dropped past the limit.
    """

    def test_steps_are_undone_and_redone_in_turn(self) -> None:
        history: StepHistory[NamedStep] = StepHistory()
        owner: object = object()
        history.record(owner, NamedStep("first"))
        history.record(owner, NamedStep("second"))
        assert history.take_undo(owner).description == "second"
        assert history.undo_description(owner) == "first"
        assert history.redo_description(owner) == "second"
        assert history.take_redo(owner).description == "second"
        assert history.redo_description(owner) is None

    def test_another_owner_starts_anew(self) -> None:
        history: StepHistory[NamedStep] = StepHistory()
        first: object = object()
        second: object = object()
        history.record(first, NamedStep("first"))
        assert history.undo_description(second) is None
        with pytest.raises(IndexError):
            _ = history.take_undo(second)
        history.record(second, NamedStep("second"))
        assert history.undo_description(first) is None
        _ = history.take_undo(second)
        assert history.undo_description(second) is None

    def test_oldest_steps_are_dropped_past_the_limit(self) -> None:
        history: StepHistory[NamedStep] = StepHistory()
        owner: object = object()
        for index in range(StepHistory.STEP_LIMIT + 5):
            history.record(owner, NamedStep(str(index)))
        undone: list[str] = []
        while history.undo_description(owner) is not None:
            undone.append(history.take_undo(owner).description)
        assert len(undone) == StepHistory.STEP_LIMIT
        assert undone[-1] == "5"

    def test_steps_list_what_can_still_be_undone_or_redone(self) -> None:
        history: StepHistory[NamedStep] = StepHistory()
        owner: object = object()
        history.record(owner, NamedStep("first"))
        history.record(owner, NamedStep("second"))
        _ = history.take_undo(owner)
        assert [step.description for step in history.steps(owner)] == ["first", "second"]
        assert history.steps(object()) == ()
