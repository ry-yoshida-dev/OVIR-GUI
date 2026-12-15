import { type MouseEvent, useEffect, useEffectEvent, useMemo, useRef } from "react";
import type { MediaEntry, PictureKey } from "@/api/types";
import type { SectionName } from "@/state/useLayoutState";
import { groupMedia } from "@/domain/mediaGroups";
import { effectiveMediaSelection } from "@/domain/mediaSelection";
import { clamp } from "@/domain/numbers";
import { withMembership } from "@/domain/sets";
import { MediaKindGlyph } from "./MediaKindGlyph";
import { MediaListRow } from "./MediaListRow";
import { onPressKeys } from "@/behaviors/pressKeys";
import { useStableCallback } from "@/behaviors/useStableCallback";
import { useMenu } from "@/components/Menu";
import { MixedCheckbox } from "@/components/MixedCheckbox";

interface MediaListProps {
  readonly media: readonly MediaEntry[];
  readonly currentPath: string | null;
  readonly backgroundKey: PictureKey | null;
  readonly checkedPaths: ReadonlySet<string>;
  readonly isCollapsed: (section: SectionName) => boolean;
  readonly onToggleGroup: (section: SectionName) => void;
  readonly onCheckedChange: (paths: Set<string>) => void;
  readonly onSelect: (path: string) => void;
  readonly onRemove: (paths: readonly string[]) => void;
}

export function MediaList({
  media,
  currentPath,
  backgroundKey,
  checkedPaths,
  isCollapsed,
  onToggleGroup,
  onCheckedChange,
  onSelect,
  onRemove,
}: MediaListProps) {
  const container = useRef<HTMLDivElement>(null);
  const menu = useMenu();
  const groups = useMemo(() => groupMedia(media), [media]);
  const shownMedia = groups.filter((group) => !isCollapsed(group.section)).flatMap((group) => group.entries);

  const currentGroup = groups.find((group) => group.entries.some((entry) => entry.path === currentPath));
  const isCurrentFolded = currentGroup !== undefined && isCollapsed(currentGroup.section);

  const unfoldCurrentGroup = useEffectEvent(() => {
    if (currentGroup !== undefined && isCurrentFolded) onToggleGroup(currentGroup.section);
  });

  useEffect(() => {
    unfoldCurrentGroup();
  }, [currentPath]);

  useEffect(() => {
    if (currentPath === null || isCurrentFolded) return;
    const element = container.current?.querySelector<HTMLElement>(`[data-path="${CSS.escape(currentPath)}"]`);
    element?.scrollIntoView({ block: "nearest" });
  }, [currentPath, isCurrentFolded]);

  const step = (delta: number) => {
    const index = shownMedia.findIndex((entry) => entry.path === currentPath);
    const next = shownMedia[clamp(index + delta, 0, shownMedia.length - 1)];
    if (next !== undefined && next.path !== currentPath) onSelect(next.path);
  };

  const setGroupChecked = (entries: readonly MediaEntry[], isChecked: boolean) => {
    const next = new Set(checkedPaths);
    for (const entry of entries) {
      if (isChecked) next.add(entry.path);
      else next.delete(entry.path);
    }
    onCheckedChange(next);
  };

  const select = useStableCallback(onSelect);
  const check = useStableCallback((path: string, isChecked: boolean) =>
    onCheckedChange(withMembership(checkedPaths, path, isChecked)),
  );
  const openRowMenu = useStableCallback((event: MouseEvent, path: string) => {
    event.preventDefault();
    const paths = checkedPaths.has(path) ? effectiveMediaSelection(media, checkedPaths, null) : [path];
    menu.open(event.clientX, event.clientY, [
      {
        label: paths.length === 1 ? "Remove" : `Remove ${paths.length} Files`,
        shortcut: "Del",
        onSelect: () => onRemove(paths),
      },
      { label: "Remove All", onSelect: () => onRemove(media.map((item) => item.path)) },
    ]);
  });

  return (
    <>
      <div
        ref={container}
        className="list"
        tabIndex={0}
        onKeyDown={(event) => {
          if (event.key === "ArrowUp" || event.key === "PageUp") {
            event.preventDefault();
            step(-1);
          } else if (event.key === "ArrowDown" || event.key === "PageDown") {
            event.preventDefault();
            step(1);
          } else if (event.key === "Delete" || event.key === "Backspace") {
            event.preventDefault();
            const paths = effectiveMediaSelection(media, checkedPaths, currentPath);
            if (paths.length > 0) onRemove(paths);
          }
        }}
      >
        {media.length === 0 && <div className="list-item faint">Nothing open.</div>}
        {groups.map((group) => {
          const isGroupCollapsed = isCollapsed(group.section);
          const doneCount = group.entries.filter((entry) => entry.state === "done").length;
          return (
          <div key={group.kind} className="list-group" role="group" aria-label={group.label}>
            <div
              className="list-group-heading is-toggle"
              aria-expanded={!isGroupCollapsed}
              title={isGroupCollapsed ? `Show the ${group.label.toLowerCase()}` : `Fold the ${group.label.toLowerCase()}`}
              role="button"
              tabIndex={0}
              onClick={() => onToggleGroup(group.section)}
              onKeyDown={onPressKeys(() => onToggleGroup(group.section))}
            >
              <span className="list-group-toggle" aria-hidden="true">
                {isGroupCollapsed ? "▸" : "▾"}
              </span>
              <MixedCheckbox
                checkedCount={group.entries.filter((entry) => checkedPaths.has(entry.path)).length}
                totalCount={group.entries.length}
                title={`Check every file in ${group.label}`}
                onChange={(isChecked) => setGroupChecked(group.entries, isChecked)}
              />
              <MediaKindGlyph kind={group.kind} />
              <span>{group.label}</span>
              <span className="faint">{group.entries.length}</span>
              <span className="list-group-progress faint">
                {doneCount}/{group.entries.length} inferred
              </span>
            </div>
            {!isGroupCollapsed &&
              group.entries.map((entry) => (
                <MediaListRow
                  key={entry.path}
                  entry={entry}
                  isCurrent={entry.path === currentPath}
                  isChecked={checkedPaths.has(entry.path)}
                  isInferring={backgroundKey?.path === entry.path}
                  onSelect={select}
                  onCheck={check}
                  onOpenMenu={openRowMenu}
                />
              ))}
          </div>
          );
        })}
      </div>
      {menu.element}
    </>
  );
}
