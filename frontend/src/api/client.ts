import { ConnectionLostError } from "@/domain/connectionLostError";
import { errorMessage } from "@/domain/errorMessage";
import { checked, type Guard, isRecord, parsedOrNull } from "@/domain/guards";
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
  isFrameTimes,
  isHubLogin,
  isLabelPreview,
  isObjectDocument,
  isOpenReply,
  isReferenceDraft,
  isResults,
  isSetMarkReply,
  isShowReply,
  isStatistics,
  isClosedUploads,
  isMissingFiles,
  isStoredWeights,
  isTimeline,
  isVideoFrames,
  isWeightsAccess,
  isWorkspaceState,
} from "./payloadGuards";
import type {
  ActionReply,
  Box,
  BrowserLoginPayload,
  ClassSetListEntry,
  ClassSetPreview,
  ClosedUploadsPayload,
  DirectoryListing,
  DuplicateSuppression,
  ExportPlan,
  ExportPreviewRequest,
  ExportRequest,
  FramePayload,
  FrameTimesPayload,
  HubLoginPayload,
  InferenceModeValue,
  LabelModeValue,
  LabelPreview,
  MarkEntry,
  MediaKindValue,
  MissingFilesPayload,
  ModelSelection,
  ObjectDocument,
  OpenReply,
  PictureFindings,
  PictureKey,
  PlaybackValue,
  ReferenceDraft,
  ResultsUpdate,
  SegmentationTargetValue,
  ShowReply,
  StateUpdate,
  StatisticsPayload,
  StoredWeightsPayload,
  TaskValue,
  Thresholds,
  TimelinePayload,
  VideoFramesPayload,
  WeightsAccessPayload,
} from "./types";

export const SHOW_URL = "/api/media/show";
export const FORBIDDEN_STATUS = 403;

/** The server answered a request with an error. */
export class ApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

/** One problem the server found in a request body, e.g. "body.frame: Input should be a valid integer". */
function problemText(problem: unknown): string {
  if (!isRecord(problem) || typeof problem.msg !== "string")
    return JSON.stringify(problem);
  const location = Array.isArray(problem.loc) ? problem.loc.join(".") : "";
  return location === "" ? problem.msg : `${location}: ${problem.msg}`;
}

async function detailOf(response: Response): Promise<string> {
  const text = await response.text().catch(() => "");
  // Requests without the access token are refused in plain text, before they reach the routes answering in JSON.
  const isPlain = response.status === FORBIDDEN_STATUS && response.headers.get("Content-Type")?.startsWith("text/plain") === true;
  if (isPlain && text !== "") return text;
  const detail = parsedOrNull(isRecord, text)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map(problemText).join("; ");
  return `${response.status} ${response.statusText}`;
}

/** Runs a part of a request that fails with a TypeError when the server cannot be reached or stops answering. */
async function connected<T>(run: () => Promise<T>): Promise<T> {
  try {
    return await run();
  } catch (error) {
    throw error instanceof TypeError ? new ConnectionLostError({ cause: error }) : error;
  }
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
  const response = await connected(() => fetch(url, init));
  if (!response.ok) throw new ApiError(await detailOf(response), response.status);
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
  const payload = await connected((): Promise<unknown> => response.json());
  return checked(guard, payload, `${method} ${url.split("?", 1)[0] ?? url}`);
}

async function requestBlob(
  method: string,
  url: string,
  body?: unknown,
  isEditAnnounced = true,
): Promise<Blob> {
  const response = await send(method, url, body, isEditAnnounced);
  return connected(() => response.blob());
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
  state: (mediaSince: string | null): Promise<StateUpdate> =>
    get(
      mediaSince === null ? "/api/state" : `/api/state?media_since=${encodeURIComponent(mediaSince)}`,
      isWorkspaceState,
    ),
  /** The result table, or only what changed since the revision of the table the browser holds. */
  results: (since: string | null): Promise<ResultsUpdate> =>
    get(since === null ? "/api/results" : `/api/results?since=${encodeURIComponent(since)}`, isResults),
  frame: (path: string, frame: number | null): Promise<FramePayload> =>
    get(
      `/api/frame?${query(frame === null ? { path } : { path, frame: String(frame) })}`,
      isFramePayload,
    ),
  timeline: (path: string): Promise<TimelinePayload> =>
    get(`/api/timeline?${query({ path })}`, isTimeline),
  /** The results of every inferred frame, or only those that changed since the revision the browser holds. */
  videoFrames: (path: string, since: string | null): Promise<VideoFramesPayload> =>
    get(`/api/video-frames?${query(since === null ? { path } : { path, since })}`, isVideoFrames),
  videoFramesBetween: (path: string, afterFrame: number, untilFrame: number): Promise<VideoFramesPayload> =>
    get(
      `/api/video-frames?${query({ path, after: String(afterFrame), until: String(untilFrame) })}`,
      isVideoFrames,
    ),
  statistics: (): Promise<StatisticsPayload> => get("/api/statistics", isStatistics),

  openPaths: (paths: readonly string[]): Promise<OpenReply> => ask("/api/media/open", isOpenReply, { paths }),
  closeMedia: (paths: readonly string[]): Promise<void> => post("/api/media/close", { paths }),
  undoClasses: (): Promise<void> => post("/api/classes/undo"),
  redoClasses: (): Promise<void> => post("/api/classes/redo"),
  undoMedia: (): Promise<void> => post("/api/media/undo"),
  redoMedia: (): Promise<void> => post("/api/media/redo"),
  show: (
    path: string,
    frame: number | null,
    isPlaying = false,
    isPassedOver = false,
  ): Promise<ShowReply> =>
    request(
      "POST",
      SHOW_URL,
      isShowReply,
      { path, frame, is_playing: isPlaying },
      !isPassedOver,
    ),
  setSampling: (frameStep: number): Promise<void> =>
    put("/api/sampling", { frame_step: frameStep }),
  setInference: (mode: InferenceModeValue, isAuto: boolean): Promise<void> =>
    put("/api/inference", { mode, is_auto: isAuto }),
  retryInference: (): Promise<void> => post("/api/inference/retry", {}),
  preparePlayback: (path: string): Promise<void> => post("/api/media/playback", { path }),
  upload: (files: { file: File; name: string }[], isFirstShown: boolean): Promise<void> => {
    const form = new FormData();
    for (const entry of files) {
      form.append("files", entry.file, entry.name);
    }
    return post(
      `/api/uploads?${query({ is_first_shown: String(isFirstShown) })}`,
      form,
    );
  },
  frameTimes: (path: string, version: string | null): Promise<FrameTimesPayload> =>
    get(`/api/media/frame-times?${query({ path, ...versionQuery(version) })}`, isFrameTimes),
  closedUploads: (): Promise<ClosedUploadsPayload> => get("/api/uploads/closed", isClosedUploads),
  deleteClosedUploads: (): Promise<void> => post("/api/uploads/closed/delete"),
  missingFiles: (): Promise<MissingFilesPayload> => get("/api/results/missing", isMissingFiles),
  deleteMissingFileResults: (serial: number): Promise<void> => post("/api/results/missing/delete", { serial }),
  files: (path?: string): Promise<DirectoryListing> =>
    get(
      `/api/files${path === undefined ? "" : `?${query({ path })}`}`,
      isDirectoryListing,
    ),
  imageUrl: (path: string, version: string | null, maxSide?: number): string =>
    `/api/media/image?${query({ path, ...versionQuery(version), ...maxSideQuery(maxSide) })}`,
  videoUrl: (path: string, version: string | null, playback: PlaybackValue): string =>
    `/api/media/video?${query({ path, ...versionQuery(version), playback })}`,
  frameUrl: (
    path: string,
    frame: number,
    version: string | null,
    maxSide?: number,
  ): string =>
    `/api/media/frame?${query({ path, frame: String(frame), ...versionQuery(version), ...maxSideQuery(maxSide) })}`,

  selectTask: (task: TaskValue): Promise<void> => put("/api/task", { task }),
  selectModel: (selection: ModelSelection): Promise<void> => put("/api/model", selection),
  selectPreset: (family: string, presetName: string): Promise<void> =>
    put("/api/model/preset", { family, preset_name: presetName }),
  selectUsage: (target: SegmentationTargetValue, isTracking: boolean | null): Promise<void> =>
    put("/api/model/usage", { target, is_tracking: isTracking }),
  storedWeights: (): Promise<StoredWeightsPayload> => get("/api/model/weights", isStoredWeights),
  deleteWeights: (weightsPath: string): Promise<void> =>
    post("/api/model/weights/delete", { weights_path: weightsPath }),
  acceptLicense: (dependency: string): Promise<void> =>
    post("/api/licenses/accept", { dependency }),
  weightsAccess: (weightsPath: string): Promise<WeightsAccessPayload> =>
    get(
      `/api/model-hub/access?${query({ weights_path: weightsPath })}`,
      isWeightsAccess,
    ),
  logInWithToken: (token: string): Promise<HubLoginPayload> =>
    ask("/api/model-hub/login/token", isHubLogin, { token }),
  startBrowserLogin: (): Promise<BrowserLoginPayload> =>
    ask("/api/model-hub/login/browser", isBrowserLogin),
  finishBrowserLogin: (userCode: string): Promise<HubLoginPayload> =>
    ask("/api/model-hub/login/browser/wait", isHubLogin, {
      user_code: userCode,
    }),
  cancelBrowserLogin: (userCode: string): Promise<void> =>
    post("/api/model-hub/login/browser/cancel", { user_code: userCode }),
  logOutOfHub: (): Promise<void> => post("/api/model-hub/logout"),
  resumeAfterAccess: (): Promise<void> => post("/api/model-hub/recognition/resume"),
  declineAccess: (): Promise<void> => post("/api/model-hub/recognition/decline"),
  run: (isSkippingApproved = false): Promise<ActionReply> =>
    ask("/api/run", isActionReply, { is_skipping_approved: isSkippingApproved }),
  runAll: (isSkippingApproved = false, startFrame: number | null = null): Promise<ActionReply> =>
    ask("/api/run-all", isActionReply, {
      is_skipping_approved: isSkippingApproved,
      start_frame: startFrame,
    }),
  updateOutdated: (isSkippingApproved = false): Promise<ActionReply> =>
    ask("/api/update-outdated", isActionReply, {
      is_skipping_approved: isSkippingApproved,
    }),
  cancel: (): Promise<void> => post("/api/cancel"),

  selectProfile: (key: string): Promise<void> => post("/api/profiles/select", { key }),
  removeProfiles: (keys: readonly string[]): Promise<void> => post("/api/profiles/remove", { keys }),
  compare: (key: string | null): Promise<void> => put("/api/comparison", { key }),
  setAccepted: (findings: readonly PictureFindings[], isAccepted: boolean): Promise<void> =>
    post("/api/findings/acceptance", { findings, is_accepted: isAccepted }),
  undoAcceptance: (): Promise<void> => post("/api/findings/acceptance/undo"),
  redoAcceptance: (): Promise<void> => post("/api/findings/acceptance/redo"),
  dismissWarning: (serial: number): Promise<void> => post("/api/warning/dismiss", { serial }),
  setThresholds: (thresholds: Thresholds): Promise<void> => put("/api/thresholds", thresholds),
  setSuppression: (suppression: DuplicateSuppression): Promise<void> =>
    put("/api/suppression", suppression),
  setTextTemplates: (templates: readonly string[]): Promise<void> =>
    put("/api/text-templates", { templates }),
  setModelUnloading: (idleMinutes: number | null): Promise<void> =>
    put("/api/model-unloading", { idle_minutes: idleMinutes }),
  setLabelMode: (labelMode: LabelModeValue): Promise<void> =>
    put("/api/label-mode", { label_mode: labelMode }),
  tableCsv: (findings: { path: string; frame: number | null; index: number }[]): Promise<Blob> =>
    requestBlob("POST", "/api/findings/csv", { findings }, false),

  addClassRow: (text: string, classIndex: number | null, position: number): Promise<void> =>
    post("/api/classes/rows", { text, class_index: classIndex, position }),
  renameClass: (classIndex: number, name: string): Promise<void> =>
    put(`/api/classes/${classIndex}/name`, { name }),
  renamePhrase: (classIndex: number, phraseIndex: number, text: string): Promise<void> =>
    put(`/api/classes/${classIndex}/phrases/${phraseIndex}`, { text }),
  removeClassRows: (body: {
    class_names: readonly string[];
    phrases: readonly { class_name: string; phrase: string }[];
    references: readonly { class_name: string; name: string; digest: string }[];
  }): Promise<void> => post("/api/classes/remove", body),
  movePhrase: (
    classIndex: number,
    phraseIndex: number,
    targetClassIndex: number | null,
    position: number,
  ): Promise<void> =>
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
  ): Promise<void> =>
    post("/api/classes/move-reference", {
      class_index: classIndex,
      name,
      digest,
      target_class_index: targetClassIndex,
    }),
  replaceClassesText: (text: string): Promise<void> => put("/api/classes/text", { text }),
  clearClasses: (): Promise<void> => post("/api/classes/clear"),
  loadClassFile: (file: File): Promise<void> =>
    post("/api/classes/file", singleFileForm(file)),
  referenceImageUrl: (name: string, digest: string): string =>
    `/api/references/image?${query({ name, digest })}`,
  uploadReference: (file: File): Promise<ReferenceDraft> =>
    inquire("/api/references/drafts", isReferenceDraft, singleFileForm(file)),
  openReference: (path: string): Promise<ReferenceDraft> =>
    inquire("/api/references/drafts/path", isReferenceDraft, { path }),
  currentReference: (): Promise<ReferenceDraft> =>
    inquire("/api/references/drafts/current", isReferenceDraft),
  draftImageUrl: (draftId: string): string =>
    `/api/references/drafts/${encodeURIComponent(draftId)}/image`,
  addReference: (draftId: string, classIndex: number, boxes: readonly (readonly number[])[]): Promise<void> =>
    post("/api/references", {
      draft_id: draftId,
      class_index: classIndex,
      boxes,
    }),

  classSets: (): Promise<{ entries: ClassSetListEntry[]; }> => get("/api/class-sets", isClassSetList),
  classSetPreview: (name: string): Promise<ClassSetPreview> =>
    get(`/api/class-sets/${encodeURIComponent(name)}`, isClassSetPreview),
  classSetImageUrl: (name: string, digest: string): string =>
    `/api/class-sets/${encodeURIComponent(name)}/image?${query({ digest })}`,
  saveClassSet: (name: string): Promise<void> => post("/api/class-sets/save", { name }),
  loadClassSet: (name: string): Promise<void> => post("/api/class-sets/load", { name }),
  renameClassSet: (name: string, newName: string): Promise<void> =>
    put(`/api/class-sets/${encodeURIComponent(name)}`, { name: newName }),
  deleteClassSet: (name: string): Promise<void> =>
    remove(`/api/class-sets/${encodeURIComponent(name)}`),
  importClassSet: (file: File): Promise<void> =>
    post("/api/class-sets/import", singleFileForm(file)),
  classSetFileUrl: (name: string): string =>
    `/api/class-sets/${encodeURIComponent(name)}/file`,

  addExemplar: (
    picture: PictureKey,
    className: string,
    box: Box,
    isPositive: boolean,
  ): Promise<void> =>
    post("/api/prompts/exemplars", {
      ...picture,
      class_name: className,
      box,
      is_positive: isPositive,
    }),
  removeExemplar: (picture: PictureKey, exemplarId: number): Promise<void> =>
    post("/api/prompts/exemplars/remove", { ...picture, exemplar_id: exemplarId }),
  setMark: (
    picture: PictureKey,
    mark: Omit<MarkEntry, "object_id"> & { object_id: number | null },
  ): Promise<{ object_id: number; }> =>
    request("PUT", "/api/prompts/marks", isSetMarkReply, { ...picture, ...mark }),
  removeMark: (picture: PictureKey, objectId: number): Promise<void> =>
    post("/api/prompts/marks/remove", { ...picture, object_id: objectId }),
  removeObject: (path: string, objectId: number): Promise<void> =>
    post("/api/prompts/marks/remove", {
      path,
      frame: null,
      object_id: objectId,
    }),
  clearPicturePrompts: (picture: PictureKey): Promise<void> =>
    post("/api/prompts/clear", picture),
  removeDrawings: (picture: PictureKey, exemplarIds: readonly number[], objectIds: readonly number[]): Promise<void> =>
    post("/api/prompts/remove", { ...picture, exemplar_ids: exemplarIds, object_ids: objectIds }),
  undoPicturePrompts: (path: string): Promise<void> => post("/api/prompts/undo", { path }),
  redoPicturePrompts: (path: string): Promise<void> => post("/api/prompts/redo", { path }),

  embedding: (): Promise<{ parent_origins: string[]; }> => get("/api/embedding", isEmbeddingPolicy),
  resultDocument: (paths: readonly string[] | null): Promise<ObjectDocument> =>
    inquire("/api/results/document", isObjectDocument, { paths }),

  exportPlan: (media: MediaKindValue): Promise<ExportPlan> =>
    get(`/api/export/plan?media=${media}`, isExportPlan),
  exportPreview: (body: ExportPreviewRequest): Promise<LabelPreview> =>
    inquire("/api/export/preview", isLabelPreview, body),
  exportFolderEntryCount: (path: string): Promise<{ entry_count: number; }> =>
    get(`/api/export/folder?path=${encodeURIComponent(path)}`, isFolderEntryCount),
  exportResults: (body: ExportRequest): Promise<ActionReply> =>
    ask("/api/export", isActionReply, body),
  cancelExport: (): Promise<void> => post("/api/export/cancel"),
  exportDownloadUrl: "/api/export/download",
};

export { errorMessage };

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
