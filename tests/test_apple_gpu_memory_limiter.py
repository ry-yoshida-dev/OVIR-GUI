from ovir_gui.inference import AppleGpuMemoryLimiter


class TestAppleGpuMemoryLimiter:
    """
    The MPS backend is capped at the recommended working set unless the environment sets its own limits.
    """

    def test_sets_both_limits_when_none_is_set(self) -> None:
        environment: dict[str, str] = {}
        AppleGpuMemoryLimiter.apply(environment)
        assert environment == {
            "PYTORCH_MPS_HIGH_WATERMARK_RATIO": "1.0",
            "PYTORCH_MPS_LOW_WATERMARK_RATIO": "0.8",
        }

    def test_keeps_a_limit_set_by_the_user(self) -> None:
        environment: dict[str, str] = {"PYTORCH_MPS_HIGH_WATERMARK_RATIO": "0.0"}
        AppleGpuMemoryLimiter.apply(environment)
        assert environment == {"PYTORCH_MPS_HIGH_WATERMARK_RATIO": "0.0"}
