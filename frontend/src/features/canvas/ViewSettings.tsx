import type { DisplayOptions } from "@/domain/displayOptions";
import type { TaskView } from "@/domain/taskViews";
import { StepperField } from "@/components/StepperField";

interface ViewSettingsProps {
  readonly taskView: TaskView;
  readonly display: DisplayOptions;
  readonly isComparisonAvailable: boolean;
  readonly onChange: (display: DisplayOptions) => void;
}

const MINIMUM_LINE_WIDTH = 1;
const MAXIMUM_LINE_WIDTH = 10;
const MASK_OPACITIES = [0.25, 0.45, 0.65];

export function ViewSettings({
  taskView,
  display,
  isComparisonAvailable,
  onChange,
}: ViewSettingsProps) {
  return (
    <div className="settings-group">
      <div className="settings-toggles">
        {taskView.displayToggles.map((toggle) => {
          const isDisabled =
            toggle.key === "isComparedShown" && !isComparisonAvailable;
          return (
            <label key={toggle.key} className={isDisabled ? "disabled" : ""}>
              <input
                type="checkbox"
                checked={display[toggle.key]}
                disabled={isDisabled}
                onChange={(event) =>
                  onChange({ ...display, [toggle.key]: event.target.checked })
                }
              />
              {toggle.label}
            </label>
          );
        })}
        <label title="Findings below their confidence threshold or removed as duplicates in Review stay visible but faded; uncheck to hide them">
          <input
            type="checkbox"
            checked={display.belowMinimum === "dim"}
            onChange={(event) =>
              onChange({
                ...display,
                belowMinimum: event.target.checked ? "dim" : "hide",
              })
            }
          />
          Show filtered-out findings (faded)
        </label>
      </div>
      <div className="form-grid">
        {taskView.isLineWidthShown && (
          <>
            <span>Line width</span>
            <StepperField
              key={taskView.task}
              initialValue={display.lineWidth}
              minimum={MINIMUM_LINE_WIDTH}
              maximum={MAXIMUM_LINE_WIDTH}
              unit="px"
              onChange={(width) => onChange({ ...display, lineWidth: width })}
            />
          </>
        )}
        {taskView.isMaskOpacityShown && (
          <>
            <span>Mask opacity</span>
            <select
              value={display.maskOpacity}
              onChange={(event) =>
                onChange({
                  ...display,
                  maskOpacity: Number(event.target.value),
                })
              }
            >
              {MASK_OPACITIES.map((opacity) => (
                <option key={opacity} value={opacity}>
                  {Math.round(opacity * 100)}%
                </option>
              ))}
            </select>
          </>
        )}
      </div>
    </div>
  );
}
