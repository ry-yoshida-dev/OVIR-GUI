import type { ReactElement } from "react";
import type { InferenceModeValue, InferenceState } from "@/api/types";
import { GearGlyph } from "@/components/glyphs/GearGlyph";
import { InferenceModeSettings } from "./InferenceModeSettings";
import { PopoverButton } from "@/components/PopoverButton";
import "./Inference.css";

interface InferControlProps {
  /** Why inference cannot start now; null while it can. */
  readonly disabledReason: string | null;
  readonly inference: InferenceState;
  readonly frameStep: number;
  readonly onInfer: () => void;
  readonly onInferenceChange: (mode: InferenceModeValue, isAuto: boolean) => void;
  readonly onRetry: () => void;
  readonly onFrameStepChange: (frameStep: number) => void;
}

export function InferControl({ disabledReason, inference, frameStep, onInfer, onInferenceChange, onRetry, onFrameStepChange }: InferControlProps): ReactElement {
  const label = inference.modes.find((mode) => mode.value === inference.mode)?.label ?? inference.mode;
  return (
    <div className="infer-control">
      <button className="infer-button" disabled={disabledReason !== null} onClick={onInfer} title={disabledReason ?? `Infer: ${label.toLowerCase()}`}>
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
