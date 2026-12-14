import type {
  ActionReply,
  Box,
  BrowserLoginPayload,
  ClassSetListEntry,
  ClassSetPreview,
  DirectoryListing,
  DuplicateSuppression,
  ExportPlan,
  ExportPreviewRequest,
  ExportRequest,
  FramePayload,
  HubLoginPayload,
  InferenceModeValue,
  LabelModeValue,
  LabelPreview,
  MarkEntry,
  MediaKindValue,
  ModelSelection,
  ObjectDocument,
  PlaybackValue,
  PictureFindings,
  PictureKey,
  ReferenceDraft,
  ResultsPayload,
  SegmentationTargetValue,
  ShowReply,
  StatisticsPayload,
  StoredWeightsPayload,
  TaskValue,
  Thresholds,
  TimelinePayload,
  VideoFramesPayload,
  WeightsAccessPayload,
  WorkspaceState,
} from "./types";

export class ApiError extends Error {}

async function detailOf(response: Response): Promise<string> {
  const payload = (await response.json().catch(() => null)) as {
    detail?: unknown;
  } | null;
  const detail = payload?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return JSON.stringify(detail);
  return `${response.status} ${response.statusText}`;
}

async function send(
  method: string,
  url: string,
  body?: unknown,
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
  return response;
}

async function request<T>(
  method: string,
  url: string,
  body?: unknown,
): Promise<T> {
  const response = await send(method, url, body);
  return (await response.json()) as T;
}

async function requestBlob(
  method: string,
  url: string,
  body?: unknown,
): Promise<Blob> {
  const response = await send(method, url, body);
  return response.blob();
}

function singleFileForm(file: File): FormData {
  const form = new FormData();
  form.append("file", file, file.name);
  return form;
}

const get = <T>(url: string) => request<T>("GET", url);
const post = <T = unknown>(url: string, body?: unknown) =>
  request<T>("POST", url, body ?? {});
const put = <T = unknown>(url: string, body: unknown) =>
  request<T>("PUT", url, body);
const remove = <T = unknown>(url: string) => request<T>("DELETE", url);

const query = (parameters: Record<string, string>) =>
  new URLSearchParams(parameters).toString();
const pathQuery = (paths: string[] | null) =>
  paths === null
    ? ""
    : `?${new URLSearchParams(paths.map((path) => ["path", path])).toString()}`;

export const api = {
  state: () => get<WorkspaceState>("/api/state"),
  results: () => get<ResultsPayload>("/api/results"),
  frame: (path: string, frame: number | null) =>
    get<FramePayload>(
      `/api/frame?${query(frame === null ? { path } : { path, frame: String(frame) })}`,
    ),
  timeline: (path: string) =>
    get<TimelinePayload>(`/api/timeline?${query({ path })}`),
  videoFrames: (
    path: string,
    range: { afterFrame: number; untilFrame: number } | null = null,
  ) =>
    get<VideoFramesPayload>(
      `/api/video-frames?${query(range === null ? { path } : { path, after: String(range.afterFrame), until: String(range.untilFrame) })}`,
    ),
  statistics: () => get<StatisticsPayload>("/api/statistics"),

  openPaths: (paths: string[]) => post("/api/media/open", { paths }),
  closeMedia: (paths: string[]) => post("/api/media/close", { paths }),
  show: (path: string, frame: number | null, isPlaying = false) =>
    post<ShowReply>("/api/media/show", { path, frame, is_playing: isPlaying }),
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
  files: (path?: string) =>
    get<DirectoryListing>(
      `/api/files${path === undefined ? "" : `?${query({ path })}`}`,
    ),
  imageUrl: (path: string, version: string | null) =>
    `/api/media/image?${query({ path, v: version ?? "" })}`,
  videoUrl: (path: string, version: string | null, playback: PlaybackValue) =>
    `/api/media/video?${query({ path, v: version ?? "", playback })}`,
  frameUrl: (path: string, frame: number, version: string | null) =>
    `/api/media/frame?${query({ path, frame: String(frame), v: version ?? "" })}`,

  selectTask: (task: TaskValue) => put("/api/task", { task }),
  selectModel: (selection: ModelSelection) => put("/api/model", selection),
  selectPreset: (family: string, presetName: string) =>
    put("/api/model/preset", { family, preset_name: presetName }),
  selectUsage: (target: SegmentationTargetValue, isTracking: boolean | null) =>
    put("/api/model/usage", { target, is_tracking: isTracking }),
  storedWeights: () => get<StoredWeightsPayload>("/api/model/weights"),
  deleteWeights: (weightsPath: string) =>
    post("/api/model/weights/delete", { weights_path: weightsPath }),
  acceptLicense: (dependency: string) =>
    post("/api/licenses/accept", { dependency }),
  weightsAccess: (weightsPath: string) =>
    get<WeightsAccessPayload>(
      `/api/model-hub/access?${query({ weights_path: weightsPath })}`,
    ),
  logInWithToken: (token: string) =>
    post<HubLoginPayload>("/api/model-hub/login/token", { token }),
  startBrowserLogin: () =>
    post<BrowserLoginPayload>("/api/model-hub/login/browser"),
  finishBrowserLogin: (userCode: string) =>
    post<HubLoginPayload>("/api/model-hub/login/browser/wait", {
      user_code: userCode,
    }),
  cancelBrowserLogin: (userCode: string) =>
    post("/api/model-hub/login/browser/cancel", { user_code: userCode }),
  logOutOfHub: () => post("/api/model-hub/logout"),
  resumeAfterAccess: () => post("/api/model-hub/recognition/resume"),
  declineAccess: () => post("/api/model-hub/recognition/decline"),
  run: (isSkippingApproved = false) =>
    post<ActionReply>("/api/run", { is_skipping_approved: isSkippingApproved }),
  runAll: (isSkippingApproved = false, startFrame: number | null = null) =>
    post<ActionReply>("/api/run-all", {
      is_skipping_approved: isSkippingApproved,
      start_frame: startFrame,
    }),
  updateOutdated: (isSkippingApproved = false) =>
    post<ActionReply>("/api/update-outdated", {
      is_skipping_approved: isSkippingApproved,
    }),
  cancel: () => post("/api/cancel"),

  selectProfile: (key: string) => post("/api/profiles/select", { key }),
  removeProfiles: (keys: string[]) => post("/api/profiles/remove", { keys }),
  compare: (key: string | null) => put("/api/comparison", { key }),
  setAccepted: (findings: PictureFindings[], isAccepted: boolean) =>
    post("/api/findings/acceptance", { findings, is_accepted: isAccepted }),
  setThresholds: (thresholds: Thresholds) => put("/api/thresholds", thresholds),
  setSuppression: (suppression: DuplicateSuppression) =>
    put("/api/suppression", suppression),
  setTextTemplates: (templates: string[]) =>
    put("/api/text-templates", { templates }),
  setLabelMode: (labelMode: LabelModeValue) =>
    put("/api/label-mode", { label_mode: labelMode }),
  tableCsv: (findings: { path: string; frame: number | null; index: number }[]) =>
    requestBlob("POST", "/api/findings/csv", { findings }),

  addClassRow: (text: string, classIndex: number | null, position: number) =>
    post("/api/classes/rows", { text, class_index: classIndex, position }),
  renameClass: (classIndex: number, name: string) =>
    put(`/api/classes/${classIndex}/name`, { name }),
  renamePhrase: (classIndex: number, phraseIndex: number, text: string) =>
    put(`/api/classes/${classIndex}/phrases/${phraseIndex}`, { text }),
  removeClassRows: (body: {
    class_indices: number[];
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
    post<ReferenceDraft>("/api/references/drafts", singleFileForm(file)),
  openReference: (path: string) =>
    post<ReferenceDraft>("/api/references/drafts/path", { path }),
  currentReference: () =>
    post<ReferenceDraft>("/api/references/drafts/current"),
  draftImageUrl: (draftId: string) =>
    `/api/references/drafts/${encodeURIComponent(draftId)}/image`,
  addReference: (draftId: string, classIndex: number, boxes: number[][]) =>
    post("/api/references", {
      draft_id: draftId,
      class_index: classIndex,
      boxes,
    }),

  classSets: () => get<{ entries: ClassSetListEntry[] }>("/api/class-sets"),
  classSetPreview: (name: string) =>
    get<ClassSetPreview>(`/api/class-sets/${encodeURIComponent(name)}`),
  classSetImageUrl: (name: string, imageName: string, digest: string) =>
    `/api/class-sets/${encodeURIComponent(name)}/image?${query({ image_name: imageName, digest })}`,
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
    put<{ object_id: number }>("/api/prompts/marks", { ...picture, ...mark }),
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
  removeDrawings: (picture: PictureKey, exemplarIndices: number[], objectIds: number[]) =>
    post("/api/prompts/remove", { ...picture, exemplar_indices: exemplarIndices, object_ids: objectIds }),
  undoPicturePrompts: (path: string) => post("/api/prompts/undo", { path }),
  redoPicturePrompts: (path: string) => post("/api/prompts/redo", { path }),

  embedding: () => get<{ parent_origins: string[] }>("/api/embedding"),
  resultDocument: (paths: string[] | null) =>
    get<ObjectDocument>(`/api/results/document${pathQuery(paths)}`),

  exportPlan: (media: MediaKindValue) =>
    get<ExportPlan>(`/api/export/plan?media=${media}`),
  exportPreview: (body: ExportPreviewRequest) =>
    post<LabelPreview>("/api/export/preview", body),
  exportFolderEntryCount: (path: string) =>
    get<{ entry_count: number }>(`/api/export/folder?path=${encodeURIComponent(path)}`),
  exportResults: (body: ExportRequest) =>
    post<ActionReply>("/api/export", body),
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
