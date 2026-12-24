from dataclasses import dataclass

from ...results import RecognitionTask
from ..compute.device import ComputeDevice
from ..compute.precision import ComputePrecision
from ..models.model_overrides import ModelOverrides
from ..presets.selection import ModelSelection


@dataclass(frozen=True)
class ModelSetup:
    """
    Preset chosen in the model settings, with the device, precision and overrides of the kind of model it builds.

    ``RecognitionModel.setup_of`` reads it from the flat ``ModelSelection`` of the session file and the model settings
    panel, and ``as_selection`` writes it back, so that values a kind of model does not read never reach it.

    Attributes
    ----------
    task : RecognitionTask
        Task of the preset.
    backend : str
        Model family of the preset.
    preset_name : str
        Preset name within the backend.
    device : ComputeDevice
        Device to run on.
    precision : ComputePrecision
        Floating-point type to run in.
    overrides : ModelOverrides
        Values of the preset changed by the user, of the type of the model class reading the preset.
    picture_long_side_limit : int | None
        Pixels the long side of a recognized picture may have at most; ``None`` recognizes pictures at full size.
    """

    task: RecognitionTask
    backend: str
    preset_name: str
    device: ComputeDevice
    precision: ComputePrecision
    overrides: ModelOverrides
    picture_long_side_limit: int | None = None

    def as_selection(self) -> ModelSelection:
        """
        Flat form saved in the session file and sent to the model settings panel.

        Returns
        -------
        ModelSelection
            Preset, device and precision with the overrides in their fields; the fields of other kinds of model are
            empty.
        """
        return self.overrides.written_into(
            ModelSelection(
                task=self.task,
                backend=self.backend,
                preset_name=self.preset_name,
                device=self.device,
                precision=self.precision,
                picture_long_side_limit=self.picture_long_side_limit,
            )
        )
