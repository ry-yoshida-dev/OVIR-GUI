import type { InferenceModeValue, InferenceState } from "@/api/types";
import { GearGlyph } from "@/components/Glyphs";
import { InferenceModeSettings } from "./InferenceModeSettings";
import { PopoverButton } from "@/components/PopoverButton";

interface InferControlProps {
  readonly isDisabled: boolean;
  readonly inference: InferenceState;
  readonly frameStep: number;
  readonly onInfer: () => void;
  readonly onInferenceChange: (mode: InferenceModeValue, isAuto: boolean) => void;
  readonly onRetry: () => void;
  readonly onFrameStepChange: (frameStep: number) => void;
}

export function InferControl({ isDisabled, inference, frameStep, onInfer, onInferenceChange, onRetry, onFrameStepChange }: InferControlProps) {
  const label = inference.modes.find((mode) => mode.value === inference.mode)?.label ?? inference.mode;
  return (
    <div className="infer-control">
      <button className="infer-button" disabled={isDisabled} onClick={onInfer} title={`Infer: ${label.toLowerCase()}`}>
        Infer
        <span className="infer-scope">
          {label}
          {inference.is_auto ? " · auto" : ""}
        </span>
      </button>
      <PopoverButton
        className="infer-settings"
        label="Inference mode"
        title={inference.pause_reason !== null ? "Automatic inference stopped after an error" : "What is inferred"}
        trigger={
          <>
            <GearGlyph />
            {inference.pause_reason !== null && <span className="attention-badge" />}
          </>
        }
        isOpeningUpward
      >
        <div className="popover-title">Inference</div>
        <InferenceModeSettings
          inference={inference}
          frameStep={frameStep}
          onChange={onInferenceChange}
          onRetry={onRetry}
          onFrameStepChange={onFrameStepChange}
        />
      </PopoverButton>
    </div>
  );
}
