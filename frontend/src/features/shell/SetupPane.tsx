import { type KeyboardEvent, type ReactNode, useMemo, useState } from "react";
import { api } from "@/api/client";
import type {
  ClassDrawing,
  DrawingKindValue,
  MediaEntry,
  TaskValue,
  WorkspaceState,
} from "@/api/types";
import { isTyping } from "@/behaviors/typingTarget";
import { undoStepOf } from "@/behaviors/undoKeys";
import type { Call } from "@/behaviors/useActionRunner";
import type { SectionName } from "@/state/useLayoutState";
import type { ModelSelector } from "@/features/models/useModelSelection";
import { AddMediaMenu } from "@/features/media/AddMediaMenu";
import type { AppDialog } from "./AppDialogs";
import { ClassEditor } from "@/features/classes/ClassEditor";
import { classUseNoteOf } from "@/domain/classUse";
import { effectiveMediaSelection } from "@/domain/mediaSelection";
import { shortcutText } from "@/domain/shortcutText";
import { unusedPromptReasonOf } from "@/domain/unusedPrompt";
import { ClassesGlyph } from "@/components/glyphs/ClassesGlyph";
import { GearGlyph } from "@/components/glyphs/GearGlyph";
import { MediaGlyph } from "@/components/glyphs/MediaGlyph";
import { ModelGlyph } from "@/components/glyphs/ModelGlyph";
import { TrashGlyph } from "@/components/glyphs/TrashGlyph";
import { UndoRedoButtons } from "@/components/UndoRedoButtons";
import { InferControl } from "@/features/inference/InferControl";
import { InferProgress } from "@/features/inference/InferProgress";
import { useInferenceProgress } from "@/features/inference/useInferenceProgress";
import { InferenceSettings } from "@/features/inference/InferenceSettings";
import { isAnyDialogOpen } from "@/components/Dialog";
import { InfoTip } from "@/components/InfoTip";
import { MediaList } from "@/features/media/MediaList";
import type { MenuEntry } from "@/components/Menu";
import { busyReasonOf } from "@/domain/busyReason";
import { ModelPanel } from "@/features/models/ModelPanel";
import { PaneHeader } from "./PaneHeader";
import { PopoverButton } from "@/components/PopoverButton";
import { Section } from "@/components/Section";

interface SetupPaneProps {
  readonly state: WorkspaceState;
  readonly task: TaskValue;
  readonly width: number;
  readonly orderedMedia: readonly MediaEntry[];
  readonly currentPath: string | null;
  readonly modelSelector: ModelSelector;
  readonly call: Call;
  readonly isCollapsed: (section: SectionName) => boolean;
  readonly onToggleSection: (section: SectionName) => void;
  readonly onReport: (text: string) => void;
  readonly onOpenDialog: (dialog: AppDialog) => void;
  readonly onOpenMenu: (target: HTMLElement, entries: readonly MenuEntry[], completed?: Promise<readonly MenuEntry[]>) => void;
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
}: SetupPaneProps): ReactNode {
  const [checkedMediaPaths, setCheckedMediaPaths] = useState<Set<string>>(new Set());
  const openPaths = useMemo(() => new Set(orderedMedia.map((entry) => entry.path)), [orderedMedia]);
  if ([...checkedMediaPaths].some((path) => !openPaths.has(path)))
    setCheckedMediaPaths(new Set([...checkedMediaPaths].filter((path) => openPaths.has(path))));
  const checkedPaths = effectiveMediaSelection(orderedMedia, checkedMediaPaths, null);
  const model = modelSelector.model ?? state.model;
  const removeMedia = (paths: readonly string[]) => void call(() => api.closeMedia(paths));
  const inference = useInferenceProgress(state, onCancel);
  const busyReason = busyReasonOf(state);
  const undoClasses = () => void call(() => api.undoClasses());
  const redoClasses = () => void call(() => api.redoClasses());
  const onClassesKeyDown = (event: KeyboardEvent) => {
    const step = undoStepOf(event);
    if (step === null || isTyping(event.target) || isAnyDialogOpen()) return;
    // Also with nothing left to undo here, so that the drawings on the picture are not undone instead.
    event.preventDefault();
    if (step === "undo" && state.class_history.undo !== null) undoClasses();
    if (step === "redo" && state.class_history.redo !== null) redoClasses();
  };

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
                title="Runtime settings: device, precision, batch size, unloading the model"
                trigger={<GearGlyph />}
              >
                <div className="popover-title">Runtime</div>
                <InferenceSettings
                  model={model}
                  task={task}
                  disabledReason={busyReason}
                  onChange={modelSelector.changeSettings}
                  onUnloadingChange={(idleMinutes) => void call(() => api.setModelUnloading(idleMinutes))}
                />
              </PopoverButton>
            </>
          }
        >
          <ModelPanel
            model={model}
            disabledReason={busyReason}
            examplePrompt={state.classes[0]?.phrases[0] ?? state.classes[0]?.name ?? "dog"}
            call={call}
            onSelectPreset={(family, preset) =>
              void modelSelector.selectPreset(family, preset)
            }
            onSelectUsage={(target, isTracking) =>
              void modelSelector.selectUsage(target, isTracking)
            }
            onSettingsChange={modelSelector.changeSettings}
          />
        </Section>
        <Section
          title="Classes"
          icon={<ClassesGlyph />}
          actions={
            <>
              <UndoRedoButtons
                history={state.class_history}
                onUndo={undoClasses}
                onRedo={redoClasses}
              />
              <InfoTip label="Editing classes">
                Double-click to rename or add a class. Write{" "}
                <span className="snippet">car: car, suv</span> to query a class by
                several prompts; drag prompts between classes. {shortcutText("Z")} undoes and{" "}
                {shortcutText("Z", true)} redoes changes while the focus is here.
              </InfoTip>
            </>
          }
          count={state.classes.length}
          note={classUseNoteOf(state.model.prompt_mode)}
          onKeyDown={onClassesKeyDown}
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
              <UndoRedoButtons
                history={state.media_history}
                onUndo={() => void call(() => api.undoMedia())}
                onRedo={() => void call(() => api.redoMedia())}
              />
              <button
                className="section-action"
                disabled={checkedPaths.length === 0}
                onClick={() => removeMedia(checkedPaths)}
                title="Remove the checked files from the list; their results are kept and Undo brings them back (Delete)"
                aria-label="Remove the checked files"
              >
                <TrashGlyph />
              </button>
              <AddMediaMenu
                call={call}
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
          disabledReason={busyReason}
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
        <InferProgress progress={inference.progress} remaining={inference.remaining} onCancel={inference.cancel} />
      </div>
    </div>
  );
}
