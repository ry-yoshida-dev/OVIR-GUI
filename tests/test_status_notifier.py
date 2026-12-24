from ovir_gui.workspace import StatusNotifier


class TestStatusNotifier:
    """A warning stays beside the later status messages until the user dismisses that very warning."""

    def test_later_status_keeps_the_warning(self) -> None:
        notifier: StatusNotifier = StatusNotifier()
        notifier.inform("GPU memory ran out.", is_warning=True)
        notifier.inform("Done.")
        assert notifier.status_message == "Done."
        assert not notifier.status.is_warning
        assert notifier.warning is not None
        assert notifier.warning.text == "GPU memory ran out."

    def test_value_a_file_cannot_hold_is_reported_like_a_failed_write(self) -> None:
        notifier: StatusNotifier = StatusNotifier()
        notifier.save_reporting_failure(lambda: self._encode("\udc89"), "Could not save the session")
        assert notifier.status_message == "Could not save the session."

    def test_only_the_named_warning_is_dismissed(self) -> None:
        notifier: StatusNotifier = StatusNotifier()
        notifier.inform("First.", is_warning=True)
        first_serial: int = notifier.status_serial
        notifier.inform("Second.", is_warning=True)
        notifier.dismiss_warning(first_serial)
        assert notifier.warning is not None
        assert notifier.warning.text == "Second."
        notifier.dismiss_warning(notifier.warning.serial)
        assert notifier.warning is None

    @staticmethod
    def _encode(text: str) -> None:
        _ = text.encode("utf-8")
