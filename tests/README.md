# tests

## Overview

Pytest suite of `ovir_gui`. It runs without model weights: `FakeRecognizerSession` stands in for the models, and the web API is exercised through FastAPI's `TestClient` on generated media.

## Components

| Component | Description |
| --- | --- |
| [fake_object_tracking_recognizer.py](./fake_object_tracking_recognizer.py) | `FakeObjectTrackingRecognizer`: one marked object on every frame without loading weights. |
| [fake_recognizer_session.py](./fake_recognizer_session.py) | `FakeRecognizerSession`: deterministic detection and classification results without loading weights. |
| [golden_snapshot.py](./golden_snapshot.py) | `GoldenSnapshot`: compares API documents with the files recorded under `golden/` (`OVIR_GUI_UPDATE_GOLDEN=1` records them again). |
| [golden/](./golden) | API documents recorded for `GoldenSnapshot`. |
| [held_recognizer_session.py](./held_recognizer_session.py) | `HeldRecognizerSession`: fake session whose recognitions wait for the test and fail for chosen models. |
| [manual_scheduled_call.py](./manual_scheduled_call.py) | `ManualScheduledCall`: handle of a delayed callback of `ManualTaskScheduler`. |
| [manual_task_scheduler.py](./manual_task_scheduler.py) | `ManualTaskScheduler`: task scheduler whose delayed calls and blocking work run when the test says so. |
| [queued_task_scheduler.py](./queued_task_scheduler.py) | `QueuedTaskScheduler`: manual scheduler keeping what the worker thread dispatches until the test runs it. |
| [test_asyncio_task_scheduler.py](./test_asyncio_task_scheduler.py) | `TestAsyncioTaskScheduler`: settling at shutdown waits for dispatched callbacks and blocking work, up to a timeout. |
| [test_benchmark_catalog.py](./test_benchmark_catalog.py) | `TestBenchmarkCatalog`: the bundled LVIS AP and GFLOPs are read with their split and zero-shot markers, and every listed checkpoint is the weights of a shipped detection preset. |
| [test_cached_weights.py](./test_cached_weights.py) | `TestCachedWeights`: completely cached weights load offline when the hub refuses them, incomplete ones still need access, a hub that never answers is given up, and Ultralytics settings are found. |
| [test_class_promotion.py](./test_class_promotion.py) | `TestClassPromotion`: a prompt becomes a class, or stays where it is when it cannot name one. |
| [test_background_planner.py](./test_background_planner.py) | `TestBackgroundPlanner`: background recognition covers the shown picture or every picture, the shown media first and pending images gathered into one job, frames ahead of a playing video first, and leaves videos to sequential models' users. |
| [test_classification_scorer.py](./test_classification_scorer.py) | `TestClassificationScorer`: prompts equal but for case are one query, template and prompt aggregation picks the best sentence, scores match the classifier, merged prompts report no matched prompt, and a stored result is rescored without its logits. |
| [test_concept_tracking.py](./test_concept_tracking.py) | `TestConceptTracking`: SAM 3 reports prompted and marked objects of a video together and loads the object tracker only for videos holding marks, and one stream follows the frames of a job. |
| [test_deferred_save.py](./test_deferred_save.py) | `TestDeferredSave`: coalesced writes, writes during writes, failures, and a write at quit waiting for a running write without being replaced by an older one. |
| [test_deferred_save_limits.py](./test_deferred_save_limits.py) | `TestDeferredSaveLimits`: a run of changes is written after the maximum wait, a failed write is tried again, and nothing is written at quit when everything is saved. |
| [test_embedding.py](./test_embedding.py) | `TestEmbeddingPolicy`, `TestCommandLineEmbedding`: embedding origins and the fixed access token. |
| [test_export_activity.py](./test_export_activity.py) | `TestExportActivity`: what an export writes is told apart from what the inference worker does meanwhile, its steps reach the views, and a cancelled export reports the files it removed. |
| [test_export_pictures.py](./test_export_pictures.py) | `TestExportPictures`: every format writes pictures sharing a name under names of their own, a repeated export replaces its files and keeps all others, unreadable pictures are reported, and the preview writes no picture files. |
| [test_export_progress.py](./test_export_progress.py) | `TestExportProgress`: an export tells every stage up to its last picture or frame, spaces its reports, and a cancelled one removes the files and folders it created while keeping the earlier ones. |
| [test_ffmpeg.py](./test_ffmpeg.py) | `TestFFmpegStartupCheck`, `TestFFmpegDownloader`, `TestStartupImports`: a downloaded build is used without probing, the download is offered only on Windows in a terminal and not again after a decline, archives are checked and only their `bin` folder and license installed, and torchcodec is not imported before the check. |
| [test_embedding_routes.py](./test_embedding_routes.py) | `TestEmbeddingRoutes`: parent origins, result documents and framing headers of every response. |
| [test_license_routes.py](./test_license_routes.py) | `TestLicenseRoutes`: YOLO-World and YOLOE presets are marked as needing Ultralytics, refused until its license is accepted, accepted only when installed, remembered once accepted, and chosen without importing it. |
| [test_media_list.py](./test_media_list.py) | `TestMediaList`: files are added after they are read off the owning thread, waiters run once every opening finished, files opened for a task no longer shown are dropped, closing the shown file shows the next remaining one, and opening and closing are undone and redone in place for the current task only. |
| [test_media_routes.py](./test_media_routes.py) | `TestMediaRoutes`: open videos are served with range requests, other files are refused, `/api/video-frames` answers for an unrecognized video, a playable copy replaces the served video, and a playing video is followed by automatic inference. |
| [test_server_folders.py](./test_server_folders.py) | `TestServerFolders`, `TestRootFolderRequests`, `TestRootFolderLaunch`: root folders limit listing, opening, reference images and exports with the upload directory still allowed, the listing stops at the root and hides shortcuts outside, exports are proposed inside it, `--root` is read and checked, and a start reachable from other computers warns. |
| [test_hub_offline_switch.py](./test_hub_offline_switch.py) | `TestHubOfflineSwitch`: a model loading offline restores the setting, the account's requests on other threads wait and are then sent online, the user's own setting is read once the loading ends, and the loading model's own requests still fail at once. |
| [test_model_hub.py](./test_model_hub.py) | `TestModelHubAccount`, `TestModelHubRoutes`: weights shared on request ask for a login without a valid token and for approval with one, the request's state is read from the hub's refusal, downloadable repositories are asked once per account, an unreachable hub does not block and is not asked again for a while, tokens are checked before they are stored, a cancelled browser login stops waiting, and Ultralytics weights are not asked about. |
| [test_model_presets.py](./test_model_presets.py) | `TestModelPresets`: every preset of the three model libraries is read, including the promptable, generation and tracking presets, each segmentation mode decides its prompting, segmentation precision overrides reach the library settings, and batch size overrides apply without changing the profile. |
| [test_prompt_builders.py](./test_prompt_builders.py) | `TestPromptBuilders`: prompts sharing a name or a reference box build distinct queries. |
| [test_recognition_models.py](./test_recognition_models.py) | `TestRecognitionModels`: the batch size reaches the segmenter masking the boxes, mask generation offers none, and presence is checked first. |
| [test_step_history.py](./test_step_history.py) | `TestStepHistory`: changes are undone and redone in turn for their owner only, a new change forgets the undone ones, and the oldest are dropped past the limit. |
| [test_statistics_snapshot.py](./test_statistics_snapshot.py) | `TestInstanceMatcher`, `TestStatisticsView`: matching equals the pairwise definition, and statistics are computed outside the event loop on a snapshot. |
| [test_workspace_jobs.py](./test_workspace_jobs.py) | `TestWorkspaceJobs`: the background goes on after foreground jobs and superseded failures, a job resumed after a login uses the current classes, and classes keep their reference images over a restart and their review criteria over a rename. |
| [test_opened_media.py](./test_opened_media.py) | `TestOpenedMedia`: files are found and read apart from the workspace, counting missing, already open and unreadable files. |
| [test_picture_prompt_routes.py](./test_picture_prompt_routes.py) | `TestPicturePromptRoutes`: exemplar boxes and object marks are drawn, shown and remembered, every segmentation model offers both drawings and says which it reads, classes count their drawings, and mark models refuse to run without marks. |
| [test_picture_prompts.py](./test_picture_prompts.py) | `TestPicturePromptBoard`, `TestDrawnSignature`, `TestStreamPosition`, `TestDrawingPersistence`: drawings follow their class, outdate exactly the pictures depending on them and survive a restart. |
| [test_playback_store.py](./test_playback_store.py) | `TestPlaybackStore`: playable copies are keyed by the source path, size and modification time. |
| [test_recognizer_session.py](./test_recognizer_session.py) | `TestRecognizerSession`: a model loaded ahead of its first pictures reports the load with them. |
| [test_result_library.py](./test_result_library.py) | `TestResultLibrary`: a profile stored before its model read object marks is described anew once it receives results. |
| [test_result_read_model_cache.py](./test_result_read_model_cache.py) | `TestResultReadModelCache`: kept counts equal freshly computed ones after random edits, and drawings are found as by a scan. |
| [test_result_statistics.py](./test_result_statistics.py) | `TestThresholdCurve`, `TestConfidenceSummary`, `TestSizeDistribution`, `TestResultStatistics`, `TestProfileComparison`: threshold curves, quantiles, size bands, class relations, picture rankings and the comparison of kept findings. |
| [test_class_sets.py](./test_class_sets.py) | `TestClassSetStore`: class sets keep their prompts, boxes and pixels, one reference image is read alone, hidden and damaged files are handled, and names are checked. |
| [test_damaged_results_startup.py](./test_damaged_results_startup.py) | `TestDamagedResultsStartup`: a damaged results archive is set aside and the application starts. |
| [test_file_names.py](./test_file_names.py) | `TestFileNames`: long and non-ASCII names stay usable as files, and a class list with a byte order mark is read. |
| [test_label_annotation_export.py](./test_label_annotation_export.py) | `TestLabelAnnotationExport`: classifications are written as class-column and label-list CSV, Hugging Face imagefolder, Pascal VOC image sets and Open Images labels, with or without scores. |
| [test_label_fonts.py](./test_label_fonts.py) | `TestLabelFonts`: drawn labels use a font holding their characters. |
| [test_label_modes.py](./test_label_modes.py) | `TestLabelModes`: single-label keeps the best class, multi-label every class reaching its minimum, an unchosen mode follows the model, and version 1 rejections move to the best class. |
| [test_review_filter.py](./test_review_filter.py) | `TestReviewFilter`, `TestReviewStores`: phrase minimums replace class ones, the suppression keeps the best box of each class, and both survive a restart. |
| [test_review_routes.py](./test_review_routes.py) | `TestReviewRoutes`: phrase minimums and the suppression are set through the API and reported in the state. |
| [test_segmenter_exemplars.py](./test_segmenter_exemplars.py) | `TestSegmenterExemplars`: SAM 3 reads the exemplar boxes of each picture, and exemplar-only classes are segmented only where they have a positive box. |
| [test_store_round_trips.py](./test_store_round_trips.py) | `TestStoreRoundTrips`: the session, class minimums, duplicate suppression and results archive read back what they wrote; results of unreachable media survive a save, results of changed media are dropped, and an unreadable archive is set aside. |
| [test_upload_store.py](./test_upload_store.py) | `TestUploadStore`: uploads are streamed to disk, identical content reuses its copy and other content is numbered. |
| [test_weights_access_wait.py](./test_weights_access_wait.py) | `TestWeightsAccessWait`: recognition whose model needs a Hugging Face login stops without an error and asks to log in, the job runs again after the login, and a declined login is not asked again until the user runs. |
| [test_weights_storage.py](./test_weights_storage.py) | `TestWeightsStorage`: downloaded weights are found in the Hugging Face hub cache and Ultralytics directories, sized, listed once in order, and deleted. |
| [test_workspace_flow.py](./test_workspace_flow.py) | `TestWorkspaceFlow`: characterization of the state, result, frame, timeline, statistics, comparison, export and restart payloads against `golden/`, and undoing and redoing a close and a bulk rejection. |
