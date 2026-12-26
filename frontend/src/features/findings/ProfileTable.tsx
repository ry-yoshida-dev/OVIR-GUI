import { type ReactElement, useState } from "react";
import type { Profile } from "@/api/types";
import { clamp } from "@/domain/numbers";
import { withMembership } from "@/domain/sets";
import { countedNoun } from "@/domain/statisticsFormat";
import { useDialogs } from "@/components/DialogHost";
import { ProfilesGlyph } from "@/components/glyphs/ProfilesGlyph";
import { TrashGlyph } from "@/components/glyphs/TrashGlyph";
import { MixedCheckbox } from "@/components/MixedCheckbox";
import { Section } from "@/components/Section";
import "./Findings.css";

interface ProfileTableProps {
  readonly profiles: readonly Profile[];
  readonly shownKey: string | null;
  readonly comparedKey: string | null;
  /** Why outdated pictures cannot be inferred again now; null while they can. */
  readonly busyReason: string | null;
  readonly isCollapsed: boolean;
  readonly onToggleCollapsed: () => void;
  readonly onSelect: (key: string) => void;
  readonly onRemove: (keys: readonly string[]) => void;
  readonly onUpdateOutdated: () => void;
}

interface ProfileDetail {
  readonly name: string;
  readonly valueOf: (profile: Profile) => string;
}

function detailsOf(profiles: readonly Profile[]): readonly ProfileDetail[] {
  const optionNames = [...new Set(profiles.flatMap((profile) => profile.options.map((option) => option.name)))];
  return [
    { name: "Device", valueOf: (profile: Profile) => profile.device },
    { name: "Precision", valueOf: (profile: Profile) => profile.precision },
    ...optionNames.map((name) => ({
      name,
      valueOf: (profile: Profile) => profile.options.find((option) => option.name === name)?.value ?? "",
    })),
  ];
}

function isVideoOpen(profile: Profile): boolean {
  return profile.expected_frame_count !== profile.file_count;
}

function progressText(profile: Profile): string {
  return isVideoOpen(profile)
    ? `${profile.recognized_frame_count}/${profile.expected_frame_count} frames`
    : `${profile.done_file_count}/${profile.file_count} files`;
}

function progressTooltip(profile: Profile): string {
  return (
    `${profile.done_file_count} of ${countedNoun(profile.file_count, "open file")} fully recognized\n` +
    `${profile.recognized_frame_count} of ${countedNoun(profile.expected_frame_count, "picture")} recognized`
  );
}

function outdatedTextOf(profile: Profile): string {
  return `${countedNoun(profile.outdated_count, "picture")} ${profile.outdated_count === 1 ? "was" : "were"}`;
}

function speedText(profile: Profile): string {
  const seconds = profile.median_inference_seconds;
  return seconds === null ? "–" : `${Math.round(seconds * 1000).toLocaleString("en-US")} ms`;
}

function rowTooltip(profile: Profile): string {
  const options = profile.options.map((option) => `\n${option.name}: ${option.value}`).join("");
  return `${profile.weights_path}\nDevice: ${profile.device}\nPrecision: ${profile.precision}${options}`;
}

export function ProfileTable({
  profiles,
  shownKey,
  comparedKey,
  busyReason,
  isCollapsed,
  onToggleCollapsed,
  onSelect,
  onRemove,
  onUpdateOutdated,
}: ProfileTableProps): ReactElement {
  const dialogs = useDialogs();
  const [checkedKeys, setCheckedKeys] = useState<ReadonlySet<string>>(new Set());
  const checked = profiles.filter((profile) => checkedKeys.has(profile.key));
  const differingDetails = detailsOf(profiles).filter(
    (detail) => new Set(profiles.map((profile) => detail.valueOf(profile))).size > 1,
  );

  const setChecked = (key: string, isChecked: boolean) =>
    setCheckedKeys((current) => withMembership(current, key, isChecked));

  const remove = async () => {
    if (checked.length === 0) return;
    const findingCount = checked.reduce((total, profile) => total + profile.finding_count, 0);
    const [only] = checked;
    const isConfirmed = await dialogs.confirm({
      title: "Remove Model Results",
      message:
        checked.length === 1 && only !== undefined
          ? `Forget the ${countedNoun(findingCount, "finding")} of ${only.backend}/${only.model_name} (${only.options_text}) on ${countedNoun(only.recognized_frame_count, "picture")}?`
          : `Forget the ${countedNoun(findingCount, "finding")} of ${checked.length} models?`,
      confirmLabel: "Remove",
      isDanger: true,
    });
    if (!isConfirmed) return;
    onRemove(checked.map((profile) => profile.key));
    setCheckedKeys(new Set());
  };
  return (
    <Section
      title="Models"
      icon={<ProfilesGlyph />}
      count={profiles.length}
      isCollapsed={isCollapsed}
      onToggle={onToggleCollapsed}
      isStretched
      isFlush
      actions={
        <button
          className="section-action"
          disabled={checked.length === 0}
          onClick={() => void remove()}
          title="Remove the checked models (Delete)"
          aria-label="Remove the checked models"
        >
          <TrashGlyph />
        </button>
      }
    >
      <div
        className="table-wrap"
        tabIndex={0}
        onKeyDown={(event) => {
          if (event.key === "Delete" || event.key === "Backspace") void remove();
          if (event.key === "ArrowDown" || event.key === "ArrowUp") {
            event.preventDefault();
            const index = profiles.findIndex((profile) => profile.key === shownKey);
            const next = profiles[clamp(index + (event.key === "ArrowDown" ? 1 : -1), 0, profiles.length - 1)];
            if (next !== undefined && next.key !== shownKey) onSelect(next.key);
          }
        }}
      >
        <table className="data-table fitted">
          <thead>
            <tr>
              <th>
                <MixedCheckbox
                  checkedCount={checked.length}
                  totalCount={profiles.length}
                  title="Check every model"
                  onChange={(isChecked) =>
                    setCheckedKeys(new Set(isChecked ? profiles.map((profile) => profile.key) : []))
                  }
                />
              </th>
              <th>Backend</th>
              <th>Preset</th>
              {differingDetails.map((detail) => (
                <th key={detail.name}>{detail.name}</th>
              ))}
              <th title="How much of the open media this model has recognized">Progress</th>
              <th title="Objects found across the recognized pictures">Findings</th>
              <th title="Typical time the model takes per picture (median)">Speed</th>
              <th />
              <th className="filler" />
            </tr>
          </thead>
          <tbody>
            {profiles.length === 0 && (
              <tr className="status">
                <td colSpan={8 + differingDetails.length}>No results yet. Open images or videos to fill this table.</td>
              </tr>
            )}
            {profiles.map((profile) => (
              <tr
                key={profile.key}
                className={profile.key === shownKey ? "selected" : ""}
                onClick={() => onSelect(profile.key)}
                title={rowTooltip(profile)}
              >
                <td>
                  <input
                    type="checkbox"
                    checked={checkedKeys.has(profile.key)}
                    onClick={(event) => event.stopPropagation()}
                    onChange={(event) => setChecked(profile.key, event.target.checked)}
                  />
                </td>
                <td>{profile.backend}</td>
                <td>
                  {profile.model_name}
                  {profile.key === comparedKey && <span className="badge profile-compared-badge">compared</span>}
                </td>
                {differingDetails.map((detail) => (
                  <td key={detail.name} className="ellipsis" title={detail.valueOf(profile)}>
                    {detail.valueOf(profile)}
                  </td>
                ))}
                <td className="number" title={progressTooltip(profile)}>
                  {progressText(profile)}
                </td>
                <td className="number">{profile.finding_count}</td>
                <td className="number">{speedText(profile)}</td>
                <td>
                  {profile.outdated_count > 0 &&
                    (profile.key === shownKey ? (
                      <button
                        className="ghost small"
                        disabled={busyReason !== null}
                        title={
                          busyReason ??
                          `${outdatedTextOf(profile)} recognized before the classes or the files changed; recognize them again`
                        }
                        onClick={(event) => {
                          event.stopPropagation();
                          onUpdateOutdated();
                        }}
                      >
                        Re-run ({profile.outdated_count})
                      </button>
                    ) : (
                      <span
                        className="profile-outdated"
                        title={`${outdatedTextOf(profile)} recognized before the classes or the files changed; select this model to re-run them`}
                      >
                        ⚠ {profile.outdated_count}
                      </span>
                    ))}
                </td>
                <td className="filler" />
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Section>
  );
}
