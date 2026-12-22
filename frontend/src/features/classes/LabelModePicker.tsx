import type { ReactNode } from "react";
import type { LabelModeState, LabelModeValue } from "@/api/types";
import { PicturePicker } from "@/components/PicturePicker";
import { LabelModePicture } from "./LabelModePicture";

interface LabelModePickerProps {
  readonly labelMode: LabelModeState;
  readonly onChange: (labelMode: LabelModeValue) => void;
}

/**
 * Field choosing whether a classified picture gets only its best class or every class reaching its minimum, pictured
 * on the scores of three classes. Switching needs no new inference.
 */
export function LabelModePicker({ labelMode, onChange }: LabelModePickerProps): ReactNode {
  return (
    <PicturePicker
      label="Label type"
      description="Which classes a picture is labeled with, judged from the confidence of each class. Switching needs no new inference."
      chosen={labelMode.value}
      options={labelMode.modes.map((mode) => ({
        value: mode.value,
        title: mode.title,
        picture: <LabelModePicture mode={mode.value} />,
        isAvailable: true,
      }))}
      isDisabled={false}
      title="How many classes each picture gets; switching needs no new inference"
      onChoose={onChange}
    />
  );
}
