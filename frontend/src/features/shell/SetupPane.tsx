import { useMemo, useState } from "react";
import { api } from "@/api/client";
import type {
  ClassDrawing,
  DrawingKindValue,
  MediaEntry,
  ModelSelection,
  TaskValue,
  WorkspaceState,
} from "@/api/types";
import type { Call } from "@/behaviors/useActionRunner";
import type { SectionName } from "@/state/useLayoutState";
import type { ModelSelector } from "@/features/models/useModelSelection";
import { AddMediaMenu } from "@/features/media/AddMediaMenu";
import type { AppDialog } from "./AppDialogs";
import { ClassEditor } from "@/features/classes/ClassEditor";
import { classUseNoteOf } from "@/domain/classUse";
import { effectiveMediaSelection } from "@/domain/mediaSelection";
import { inferenceProgressOf } from "@/domain/inferenceProgress";
import { unusedPromptReasonOf } from "@/domain/unusedPrompt";
import { ClassesGlyph, GearGlyph, MediaGlyph, ModelGlyph, TrashGlyph } from "@/components/Glyphs";
import { InferControl } from "@/features/inference/InferControl";
import { InferProgress } from "@/features/inference/InferProgress";
import { InferenceSettings } from "@/features/inference/InferenceSettings";
import { InfoTip } from "@/components/InfoTip";
import { MediaList } from "@/features/media/MediaList";
import type { MenuEntry } from "@/components/Menu";
import { ModelPanel } from "@/features/models/ModelPanel";
import { PaneHeader } from "./PaneHeader";
import { PopoverButton } from "@/components/PopoverButton";
import { Section } from "@/components/Section";

interface SetupPaneProps {
  readonly state: WorkspaceState;
  readonly task: TaskValue;
  readonly width: number;
  readonly orderedMedia: MediaEntry[];
  readonly currentPath: string | null;
  readonly modelSelector: ModelSelector;
  readonly call: Call;
  readonly isCollapsed: (section: SectionName) => boolean;
  readonly onToggleSection: (section: SectionName) => void;
  readonly onReport: (text: string) => void;
  readonly onOpenDialog: (dialog: AppDialog) => void;
  readonly onOpenMenu: (target: HTMLElement, entries: MenuEntry[]) => void;
  readonly onUploadFiles: () => void;
  readonly onUploadFolder: () => void;
  readonly onShowMedia: (path: string) => void;
  readonly onStartDrawing: (kind: DrawingKindValue, className: string) => void;
  readonly onShowDrawing: (drawing: ClassDrawing, className: string) => void;
  readonly onInfer: () => void;
  readonly onCancel: () => void;
}

/**
 * Left pane holding the model, the classes and the open media, with the inference control below them.
 */
export function SetupPane({
  state,
  task,
  width,
  orderedMedia,
  currentPath,
  modelSelector,
  call,
  isCollapsed,
  onToggleSection,
  onReport,
  onOpenDialog,
  onOpenMenu,
  onUploadFiles,
  onUploadFolder,
  onShowMedia,
  onStartDrawing,
  onShowDrawing,
  onInfer,
  onCancel,
}: SetupPaneProps) {
  const [checkedMediaPaths, setCheckedMediaPaths] = useState<Set<string>>(new Set());
  const openPaths = useMemo(() => new Set(orderedMedia.map((entry) => entry.path)), [orderedMedia]);
  if ([...checkedMediaPaths].some((path) => !openPaths.has(path)))
    setCheckedMediaPaths(new Set([...checkedMediaPaths].filter((path) => openPaths.has(path))));
  const checkedPaths = effectiveMediaSelection(orderedMedia, checkedMediaPaths, null);
  const removeMedia = (paths: string[]) => void call(() => api.closeMedia(paths));

  return (
    <div className="pane" style={{ width, flex: "none" }}>
      <PaneHeader title="Setup" />
      <div className="pane-body">
        <Section
          title="Model"
          icon={<ModelGlyph />}
          isCollapsed={isCollapsed("model")}
          onToggle={() => onToggleSection("model")}
          actions={
            <>
              {state.model.description !== "" && (
                <InfoTip label="How this model is used">
                  {state.model.description}
                </InfoTip>
              )}
              <PopoverButton
                className="section-action runtime-button"
                label="Runtime settings"
                title="Runtime settings: device, precision, batch size"
                trigger={<GearGlyph />}
              >
                <div className="popover-title">Runtime</div>
                <InferenceSettings
                  model={state.model}
                  task={task}
                  isDisabled={state.is_busy}
                  onChange={(selection: ModelSelection) =>
                    void modelSelector.selectModel(selection)
                  }
                />
              </PopoverButton>
            </>
          }
        >
          <ModelPanel
            model={state.model}
            isDisabled={state.is_busy}
            examplePrompt={state.classes[0]?.phrases[0] ?? state.classes[0]?.name ?? "dog"}
            call={call}
            onReport={onReport}
            onSelectPreset={(family, preset) =>
              void modelSelector.selectPreset(family, preset)
            }
            onSelectUsage={(target, isTracking) =>
              void modelSelector.selectUsage(target, isTracking)
            }
            onSelectionChange={(selection) =>
              void modelSelector.selectModel(selection)
            }
          />
        </Section>
        <Section
          title="Classes"
          icon={<ClassesGlyph />}
          actions={
            <InfoTip label="Editing classes">
              Double-click to rename or add a class. Write{" "}
              <span className="snippet">car: car, suv</span> to query a class by
              several phrases; drag phrases between classes.
            </InfoTip>
          }
          count={state.classes.length}
          note={classUseNoteOf(state.model.prompt_mode)}
          isCollapsed={isCollapsed("classes")}
          onToggle={() => onToggleSection("classes")}
          isStretched
        >
          <ClassEditor
            key={task}
            isUsed={state.model.prompt_mode !== "automatic"}
            classes={state.classes}
            classSet={state.class_set}
            isImagePromptSupported={state.model.is_image_prompt_supported}
            drawingKinds={state.model.drawing_kinds}
            isPointSupported={state.model.is_point_supported}
            unusedReasonOf={(kind) => unusedPromptReasonOf(kind, state.model)}
            labelMode={task === "classification" ? state.label_mode : null}
            onLabelModeChange={(labelMode) =>
              void call(() => api.setLabelMode(labelMode))
            }
            onReport={onReport}
            onAddImagePrompt={(classIndex) =>
              onOpenDialog({ kind: "reference", classIndex })
            }
            onStartDrawing={onStartDrawing}
            onShowDrawing={onShowDrawing}
            onOpenLibrary={() => onOpenDialog({ kind: "class-sets" })}
            onEditAsText={() => onOpenDialog({ kind: "class-text" })}
          />
        </Section>
        <Section
          title="Media"
          icon={<MediaGlyph />}
          count={state.media.length}
          isCollapsed={isCollapsed("media")}
          onToggle={() => onToggleSection("media")}
          isStretched
          actions={
            <>
              <button
                className="section-action"
                disabled={checkedPaths.length === 0}
                onClick={() => removeMedia(checkedPaths)}
                title="Remove the checked files from the list; their results are kept (Delete)"
                aria-label="Remove the checked files"
              >
                <TrashGlyph />
              </button>
              <AddMediaMenu
                onUploadFiles={onUploadFiles}
                onUploadFolder={onUploadFolder}
                onOpenFromServer={() => onOpenDialog({ kind: "browse" })}
                onOpenMenu={onOpenMenu}
              />
            </>
          }
        >
          <MediaList
            media={orderedMedia}
            currentPath={currentPath}
            backgroundKey={state.background_key}
            checkedPaths={checkedMediaPaths}
            isCollapsed={isCollapsed}
            onToggleGroup={onToggleSection}
            onCheckedChange={setCheckedMediaPaths}
            onSelect={onShowMedia}
            onRemove={removeMedia}
          />
        </Section>
      </div>
      <div className="pane-footer">
        <InferControl
          isDisabled={state.is_busy}
          inference={state.inference}
          frameStep={state.sampling.frame_step}
          onInfer={onInfer}
          onInferenceChange={(mode, isAuto) =>
            void call(() => api.setInference(mode, isAuto))
          }
          onRetry={() => void call(() => api.retryInference())}
          onFrameStepChange={(frameStep) =>
            void call(() => api.setSampling(frameStep))
          }
        />
        <InferProgress
          progress={inferenceProgressOf(state)}
          onCancel={onCancel}
        />
      </div>
    </div>
  );
}
