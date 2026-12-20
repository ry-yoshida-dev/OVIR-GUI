import { checked, type Guard, isRecord } from "@/domain/guards";
import {
  isActionReply,
  isBrowserLogin,
  isClassSetList,
  isClassSetPreview,
  isDirectoryListing,
  isEmbeddingPolicy,
  isExportPlan,
  isFolderEntryCount,
  isFramePayload,
  isHubLogin,
  isLabelPreview,
  isObjectDocument,
  isReferenceDraft,
  isResults,
  isSetMarkReply,
  isShowReply,
  isStatistics,
  isClosedUploads,
  isStoredWeights,
  isTimeline,
  isVideoFrames,
  isWeightsAccess,
  isWorkspaceState,
} from "./payloadGuards";
import type {
  Box,
  DuplicateSuppression,
  ExportPreviewRequest,
  ExportRequest,
  InferenceModeValue,
  LabelModeValue,
  MarkEntry,
  MediaKindValue,
  ModelSelection,
  PlaybackValue,
  PictureFindings,
  PictureKey,
  SegmentationTargetValue,
  TaskValue,
  Thresholds,
} from "./types";

export const SHOW_URL = "/api/media/show";

export class ApiError extends Error {}

/** One problem the server found in a request body, e.g. "body.frame: Input should be a valid integer". */
function problemText(problem: unknown): string {
  if (!isRecord(problem) || typeof problem.msg !== "string")
    return JSON.stringify(problem);
  const location = Array.isArray(problem.loc) ? problem.loc.join(".") : "";
  return location === "" ? problem.msg : `${location}: ${problem.msg}`;
}

async function detailOf(response: Response): Promise<string> {
  const payload: unknown = await response.json().catch(() => null);
  const detail = isRecord(payload) ? payload.detail : undefined;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map(problemText).join("; ");
  return `${response.status} ${response.statusText}`;
}

async function send(
  method: string,
  url: string,
  body?: unknown,
  isEditAnnounced = true,
): Promise<Response> {
  const init: RequestInit = { method };
  if (body instanceof FormData) {
    init.body = body;
  } else if (body !== undefined) {
    init.body = JSON.stringify(body);
    init.headers = { "Content-Type": "application/json" };
  }
  const response = await fetch(url, init);
  if (!response.ok) throw new ApiError(await detailOf(response));
  if (method !== "GET" && isEditAnnounced) {
    for (const listener of editListeners) listener(url);
  }
  return response;
}

type EditListener = (url: string) => void;

const editListeners = new Set<EditListener>();

/**
 * Calls the listener with the address of every request the server has carried out that can change its state, returning
 * what stops it. Pictures passed over while seeking are left out: the browser already shows them, and the picture the
 * seek ends on is announced.
 */
export function onEdited(listener: EditListener): () => void {
  editListeners.add(listener);
  return () => {
    editListeners.delete(listener);
  };
}

async function request<T>(
  method: string,
  url: string,
  guard: Guard<T>,
  body?: unknown,
  isEditAnnounced = true,
): Promise<T> {
  const response = await send(method, url, body, isEditAnnounced);
  const payload: unknown = await response.json();
  return checked(guard, payload, `${method} ${url.split("?", 1)[0] ?? url}`);
}

async function requestBlob(
  method: string,
  url: string,
  body?: unknown,
  isEditAnnounced = true,
): Promise<Blob> {
  const response = await send(method, url, body, isEditAnnounced);
  return response.blob();
}

function singleFileForm(file: File): FormData {
  const form = new FormData();
  form.append("file", file, file.name);
  return form;
}

const get = <T>(url: string, guard: Guard<T>): Promise<T> =>
  request("GET", url, guard);
const ask = <T>(url: string, guard: Guard<T>, body: unknown = {}): Promise<T> =>
  request("POST", url, guard, body);
// A POST that only reads, e.g. because its body is too large for an address; it is not announced as an edit.
const inquire = <T>(url: string, guard: Guard<T>, body: unknown = {}): Promise<T> =>
  request("POST", url, guard, body, false);
const post = async (url: string, body: unknown = {}): Promise<void> => {
  await send("POST", url, body);
};
const put = async (url: string, body: unknown): Promise<void> => {
  await send("PUT", url, body);
};
const remove = async (url: string): Promise<void> => {
  await send("DELETE", url);
};

const query = (parameters: Record<string, string>) =>
  new URLSearchParams(parameters).toString();
// Without a version the server answers so that the browser asks again whether the picture changed.
const versionQuery = (version: string | null): Record<string, string> =>
  version === null ? {} : { v: version };
const maxSideQuery = (maxSide: number | undefined): Record<string, string> =>
  maxSide === undefined ? {} : { max_side: String(maxSide) };

export const api = {
  /** The state, with every open file or only those whose entry changed since the media list the browser holds. */
  state: (mediaSince: string | null) =>
    get(
      mediaSince === null ? "/api/state" : `/api/state?media_since=${encodeURIComponent(mediaSince)}`,
      isWorkspaceState,
    ),
  /** The result table, or only what changed since the revision of the table the browser holds. */
  results: (since: string | null) =>
    get(since === null ? "/api/results" : `/api/results?since=${encodeURIComponent(since)}`, isResults),
  frame: (path: string, frame: number | null) =>
    get(
      `/api/frame?${query(frame === null ? { path } : { path, frame: String(frame) })}`,
      isFramePayload,
    ),
  timeline: (path: string) =>
    get(`/api/timeline?${query({ path })}`, isTimeline),
  videoFrames: (
    path: string,
    range: { afterFrame: number; untilFrame: number } | null = null,
  ) =>
    get(
      `/api/video-frames?${query(range === null ? { path } : { path, after: String(range.afterFrame), until: String(range.untilFrame) })}`,
      isVideoFrames,
    ),
  statistics: () => get("/api/statistics", isStatistics),

  openPaths: (paths: readonly string[]) => post("/api/media/open", { paths }),
  closeMedia: (paths: readonly string[]) => post("/api/media/close", { paths }),
  undoMedia: () => post("/api/media/undo"),
  redoMedia: () => post("/api/media/redo"),
  show: (
    path: string,
    frame: number | null,
    isPlaying = false,
    isPassedOver = false,
  ) =>
    request(
      "POST",
      SHOW_URL,
      isShowReply,
      { path, frame, is_playing: isPlaying },
      !isPassedOver,
    ),
  setSampling: (frameStep: number) =>
    put("/api/sampling", { frame_step: frameStep }),
  setInference: (mode: InferenceModeValue, isAuto: boolean) =>
    put("/api/inference", { mode, is_auto: isAuto }),
  retryInference: () => post("/api/inference/retry", {}),
  preparePlayback: (path: string) => post("/api/media/playback", { path }),
  upload: (files: { file: File; name: string }[], isFirstShown: boolean) => {
    const form = new FormData();
    for (const entry of files) {
      form.append("files", entry.file, entry.name);
    }
    return post(
      `/api/uploads?${query({ is_first_shown: String(isFirstShown) })}`,
      form,
    );
  },
  closedUploads: () => get("/api/uploads/closed", isClosedUploads),
  deleteClosedUploads: () => post("/api/uploads/closed/delete"),
  files: (path?: string) =>
    get(
      `/api/files${path === undefined ? "" : `?${query({ path })}`}`,
      isDirectoryListing,
    ),
  imageUrl: (path: string, version: string | null, maxSide?: number) =>
    `/api/media/image?${query({ path, ...versionQuery(version), ...maxSideQuery(maxSide) })}`,
  videoUrl: (path: string, version: string | null, playback: PlaybackValue) =>
    `/api/media/video?${query({ path, ...versionQuery(version), playback })}`,
  frameUrl: (
    path: string,
    frame: number,
    version: string | null,
    maxSide?: number,
  ) =>
    `/api/media/frame?${query({ path, frame: String(frame), ...versionQuery(version), ...maxSideQuery(maxSide) })}`,

  selectTask: (task: TaskValue) => put("/api/task", { task }),
  selectModel: (selection: ModelSelection) => put("/api/model", selection),
  selectPreset: (family: string, presetName: string) =>
    put("/api/model/preset", { family, preset_name: presetName }),
  selectUsage: (target: SegmentationTargetValue, isTracking: boolean | null) =>
    put("/api/model/usage", { target, is_tracking: isTracking }),
  storedWeights: () => get("/api/model/weights", isStoredWeights),
  deleteWeights: (weightsPath: string) =>
    post("/api/model/weights/delete", { weights_path: weightsPath }),
  acceptLicense: (dependency: string) =>
    post("/api/licenses/accept", { dependency }),
  weightsAccess: (weightsPath: string) =>
    get(
      `/api/model-hub/access?${query({ weights_path: weightsPath })}`,
      isWeightsAccess,
    ),
  logInWithToken: (token: string) =>
    ask("/api/model-hub/login/token", isHubLogin, { token }),
  startBrowserLogin: () =>
    ask("/api/model-hub/login/browser", isBrowserLogin),
  finishBrowserLogin: (userCode: string) =>
    ask("/api/model-hub/login/browser/wait", isHubLogin, {
      user_code: userCode,
    }),
  cancelBrowserLogin: (userCode: string) =>
    post("/api/model-hub/login/browser/cancel", { user_code: userCode }),
  logOutOfHub: () => post("/api/model-hub/logout"),
  resumeAfterAccess: () => post("/api/model-hub/recognition/resume"),
  declineAccess: () => post("/api/model-hub/recognition/decline"),
  run: (isSkippingApproved = false) =>
    ask("/api/run", isActionReply, { is_skipping_approved: isSkippingApproved }),
  runAll: (isSkippingApproved = false, startFrame: number | null = null) =>
    ask("/api/run-all", isActionReply, {
      is_skipping_approved: isSkippingApproved,
      start_frame: startFrame,
    }),
  updateOutdated: (isSkippingApproved = false) =>
    ask("/api/update-outdated", isActionReply, {
      is_skipping_approved: isSkippingApproved,
    }),
  cancel: () => post("/api/cancel"),

  selectProfile: (key: string) => post("/api/profiles/select", { key }),
  removeProfiles: (keys: readonly string[]) => post("/api/profiles/remove", { keys }),
  compare: (key: string | null) => put("/api/comparison", { key }),
  setAccepted: (findings: readonly PictureFindings[], isAccepted: boolean) =>
    post("/api/findings/acceptance", { findings, is_accepted: isAccepted }),
  undoAcceptance: () => post("/api/findings/acceptance/undo"),
  redoAcceptance: () => post("/api/findings/acceptance/redo"),
  setThresholds: (thresholds: Thresholds) => put("/api/thresholds", thresholds),
  setSuppression: (suppression: DuplicateSuppression) =>
    put("/api/suppression", suppression),
  setTextTemplates: (templates: readonly string[]) =>
    put("/api/text-templates", { templates }),
  setModelUnloading: (idleMinutes: number | null) =>
    put("/api/model-unloading", { idle_minutes: idleMinutes }),
  setLabelMode: (labelMode: LabelModeValue) =>
    put("/api/label-mode", { label_mode: labelMode }),
  tableCsv: (findings: { path: string; frame: number | null; index: number }[]) =>
    requestBlob("POST", "/api/findings/csv", { findings }, false),

  addClassRow: (text: string, classIndex: number | null, position: number) =>
    post("/api/classes/rows", { text, class_index: classIndex, position }),
  renameClass: (classIndex: number, name: string) =>
    put(`/api/classes/${classIndex}/name`, { name }),
  renamePhrase: (classIndex: number, phraseIndex: number, text: string) =>
    put(`/api/classes/${classIndex}/phrases/${phraseIndex}`, { text }),
  removeClassRows: (body: {
    class_indices: readonly number[];
    phrases: { class_index: number; phrase_index: number }[];
    references: { class_index: number; name: string; digest: string }[];
  }) => post("/api/classes/remove", body),
  movePhrase: (
    classIndex: number,
    phraseIndex: number,
    targetClassIndex: number | null,
    position: number,
  ) =>
    post("/api/classes/move-phrase", {
      class_index: classIndex,
      phrase_index: phraseIndex,
      target_class_index: targetClassIndex,
      position,
    }),
  moveReference: (
    classIndex: number,
    name: string,
    digest: string,
    targetClassIndex: number,
  ) =>
    post("/api/classes/move-reference", {
      class_index: classIndex,
      name,
      digest,
      target_class_index: targetClassIndex,
    }),
  replaceClassesText: (text: string) => put("/api/classes/text", { text }),
  clearClasses: () => post("/api/classes/clear"),
  loadClassFile: (file: File) =>
    post("/api/classes/file", singleFileForm(file)),
  referenceImageUrl: (name: string, digest: string) =>
    `/api/references/image?${query({ name, digest })}`,
  uploadReference: (file: File) =>
    inquire("/api/references/drafts", isReferenceDraft, singleFileForm(file)),
  openReference: (path: string) =>
    inquire("/api/references/drafts/path", isReferenceDraft, { path }),
  currentReference: () =>
    inquire("/api/references/drafts/current", isReferenceDraft),
  draftImageUrl: (draftId: string) =>
    `/api/references/drafts/${encodeURIComponent(draftId)}/image`,
  addReference: (draftId: string, classIndex: number, boxes: readonly (readonly number[])[]) =>
    post("/api/references", {
      draft_id: draftId,
      class_index: classIndex,
      boxes,
    }),

  classSets: () => get("/api/class-sets", isClassSetList),
  classSetPreview: (name: string) =>
    get(`/api/class-sets/${encodeURIComponent(name)}`, isClassSetPreview),
  classSetImageUrl: (name: string, digest: string) =>
    `/api/class-sets/${encodeURIComponent(name)}/image?${query({ digest })}`,
  saveClassSet: (name: string) => post("/api/class-sets/save", { name }),
  loadClassSet: (name: string) => post("/api/class-sets/load", { name }),
  renameClassSet: (name: string, newName: string) =>
    put(`/api/class-sets/${encodeURIComponent(name)}`, { name: newName }),
  deleteClassSet: (name: string) =>
    remove(`/api/class-sets/${encodeURIComponent(name)}`),
  importClassSet: (file: File) =>
    post("/api/class-sets/import", singleFileForm(file)),
  classSetFileUrl: (name: string) =>
    `/api/class-sets/${encodeURIComponent(name)}/file`,

  addExemplar: (
    picture: PictureKey,
    className: string,
    box: Box,
    isPositive: boolean,
  ) =>
    post("/api/prompts/exemplars", {
      ...picture,
      class_name: className,
      box,
      is_positive: isPositive,
    }),
  removeExemplar: (picture: PictureKey, index: number) =>
    post("/api/prompts/exemplars/remove", { ...picture, index }),
  setMark: (
    picture: PictureKey,
    mark: Omit<MarkEntry, "object_id"> & { object_id: number | null },
  ) =>
    request("PUT", "/api/prompts/marks", isSetMarkReply, { ...picture, ...mark }),
  removeMark: (picture: PictureKey, objectId: number) =>
    post("/api/prompts/marks/remove", { ...picture, object_id: objectId }),
  removeObject: (path: string, objectId: number) =>
    post("/api/prompts/marks/remove", {
      path,
      frame: null,
      object_id: objectId,
    }),
  clearPicturePrompts: (picture: PictureKey) =>
    post("/api/prompts/clear", picture),
  removeDrawings: (picture: PictureKey, exemplarIndices: readonly number[], objectIds: readonly number[]) =>
    post("/api/prompts/remove", { ...picture, exemplar_indices: exemplarIndices, object_ids: objectIds }),
  undoPicturePrompts: (path: string) => post("/api/prompts/undo", { path }),
  redoPicturePrompts: (path: string) => post("/api/prompts/redo", { path }),

  embedding: () => get("/api/embedding", isEmbeddingPolicy),
  resultDocument: (paths: readonly string[] | null) =>
    inquire("/api/results/document", isObjectDocument, { paths }),

  exportPlan: (media: MediaKindValue) =>
    get(`/api/export/plan?media=${media}`, isExportPlan),
  exportPreview: (body: ExportPreviewRequest) =>
    inquire("/api/export/preview", isLabelPreview, body),
  exportFolderEntryCount: (path: string) =>
    get(`/api/export/folder?path=${encodeURIComponent(path)}`, isFolderEntryCount),
  exportResults: (body: ExportRequest) =>
    ask("/api/export", isActionReply, body),
  cancelExport: () => post("/api/export/cancel"),
  exportDownloadUrl: "/api/export/download",
};

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

/**
 * Runs an action, passing the message of any error it throws to onError, and tells whether it succeeded.
 */
export async function attempt(
  action: () => Promise<unknown>,
  onError: (message: string) => void,
): Promise<boolean> {
  try {
    await action();
    return true;
  } catch (error) {
    onError(errorMessage(error));
    return false;
  }
}
