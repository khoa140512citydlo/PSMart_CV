# Project instructions — PS MART Shelf AI

## Context and priorities

- Course: Computer Vision, AI major. Project title: “Phát triển hệ thống giám sát kệ hàng thông minh dựa trên mô hình phát hiện đối tượng”.
- Delivery target: an academic MVP. Use the completion criteria in the current MASTER_PLAN and task prompts. The 10-day schedule is a planning reference. Finish as soon as the criteria are met, including within 1–2 days if feasible. Do not expand into inventory management, unrestricted SKU recognition, continuous CCTV, or five heavy detector families by default.
- User workflow: select a registered shelf, capture/upload a photo, inspect aligned regions, receive empty-slot evidence and expected product names from a versioned planogram.
- Current dataset phase: Policenta v15 first, FYP v4 as a separate candidate for audit. The final PS MART image count, capture sessions and diversity are unknown. Do not assume a collection target or a local training split.
- Explain work and next actions in clear Vietnamese. Distinguish plans, implemented functionality, measured results, and unresolved issues.

## Storage and environment

- The actual workspace root selected by the user must be on Windows D:. Derive paths from that root. `D:\PSMart_CV` in documentation is only an example.
- All project-controlled packages, datasets, weights, caches, configs, temporary files, outputs, and runtime data must stay inside this root. Do not claim that Windows/VS Code/Codex system data will never use C:.
- Use a dedicated `.venv`. Do not reuse, move, upgrade, or delete virtual environments belonging to earlier labs or other projects.
- Use `<root>\.venv\Scripts\python.exe -m pip`, not bare global pip or pip --user. Verify interpreter and site-packages paths before installation.
- Set project-local cache environment variables BEFORE installation and BEFORE importing libraries. A single previously configured terminal is insufficient for separate Codex, debugger, or notebook processes.
- Implement a reusable per-command launcher and a standard-library Python bootstrap before heavy-library imports. Add path checks at entry points. Configure VS Code interpreter and terminal/debugger environment consistently.
- Cover PIP_CACHE_DIR, TORCH_HOME, HF_HOME/HF_HUB_CACHE/HF_DATASETS_CACHE, YOLO_CONFIG_DIR, MPLCONFIGDIR, TEMP/TMP as relevant. uv settings are optional if uv is actually introduced. Check the behavior of every newly added downloading library.
- Use absolute paths under `models/pretrained` for downloaded weights, and explicit project/run output paths. Ultralytics settings alone do not control every bare model filename download.
- Do not repurpose HOME, USERPROFILE, CODEX_HOME, or global PATH. Do not modify machine-wide shell policies, caches, drivers, or installations as part of routine project setup.
- Inspect available Python and NVIDIA GPU/driver first. Select a compatible official PyTorch build, verify CUDA with the exact project interpreter, then pin tested dependencies and record installation commands/index URLs.
- Start with dataset tools only. Do not install all research frameworks at once.

## Data integrity

- Treat `data/raw` archives, exported annotations, source READMEs/licenses, and original store photos as immutable. Put normalized results in a new processed version.
- Initial source: https://universe.roboflow.com/policenta/empty-shelf-detection/dataset/15 at `data/raw/public/policenta_v15/`. Candidate: https://universe.roboflow.com/fyp-ormnr/supermarket-empty-shelf-detector/dataset/4 at `data/raw/public/fyp_v4/`. Keep the archives and exports separate. Verify each actual archive and its license, and distinguish published counts from observed results.
- Use the labels actually delivered by each export. The current Policenta export declares `0: Void`, while its README describes `Empty-space`. Resolve this discrepancy from label evidence before any mapping.
- Check whether each class matches the target meaning and whether all observable target regions are labeled before mapping to `empty_space`. Quarantine or explicitly reannotate ambiguous or incomplete images, recording each decision. Verify missing or empty labels with a human before accepting negatives.
- Audit image validity, image/label pairing, class IDs, finite normalized boxes, zero-area/out-of-range boxes, exact duplicates and near-duplicate candidates. Check within and across all sources and splits, including images in the same split. Validate candidate groups visually, retain group provenance, and report observed files separately from retained independent groups.
- Preserve the original split if verified clean. If a grouped project split is necessary, record it as a custom split, retain source split fields, and never claim official-benchmark comparability.
- Maintain source provenance, image manifests, grouping IDs, labels' review status, and split versions. Apply training augmentation only after splitting.
- Use `public_v0` for the Policenta pipeline smoke test. Use the verified Policenta-only expansion `policenta_reviewed_v1` for the main comparison. Create combined `public_v1` only after both sources pass audit, label review and duplicate/split checks. Preserve the locked versions and keep all old test images and related groups out of future train/validation.
- Inventory available PS MART images, sessions, videos and diversity before any split or local training. If there are too few independent or diverse groups, prioritize holding the new images out for a separate local check. Only consider `mixed_v1` when local evidence supports grouped train/validation/test splits. Keep same-session/video and near-duplicate images together. Checks on registered shelves do not establish generalization to unseen stores.
- Keep public_test and psmart_test separate. Use train/validation for development. Do not tune repeatedly on final test predictions.
- Do not upload private PS MART photos or dataset copies publicly by default. Preserve source attribution/license records for public data.

## Model and evaluation design

- Required detector baseline: Torchvision SSDLite320–MobileNetV3 Large (`ssdlite320_mobilenet_v3_large`). Compare with YOLO11n and YOLO11s, two scales of the same YOLO11 generation. Fine-tune all three from pretrained detection checkpoints on the same locked public dataset and split. Use `policenta_reviewed_v1` for the main comparison unless an approved experiment specifies another locked dataset. Local train data is optional and requires its own gate.
- Evaluate all three using one box evaluator in original image coordinates, after returning each model's predictions to that space. Record native preprocessing and input size (SSDLite 320×320 and the same chosen `imgsz` for both YOLO runs). Differences in native settings are comparisons of complete detector configurations. Choose operating thresholds on validation, then measure on the same held-out images and hardware.
- Optional: YOLOv8s only after the core workflow and evaluation are stable. Faster R-CNN/RT-DETR are deferred beyond the MVP.
- HOG + SVM is an optional registered-slot classifier after local slot crops and verified labels exist. Do not fabricate ROI labels from a public dataset that lacks them.
- Slot crops must retain parent_image_id, group_id, slot_id, and their source-image split. Never randomly resplit crops. Fit scalers/data-dependent transforms on train only; select SVM parameters on validation. Both observed classes must exist in SVM training data.
- Detector mAP is for boxes. If the optional HOG + SVM classifier is implemented, compare it with the detectors at the common slot-alert level using Precision/Recall/F1. Do not equate classification accuracy and detection mAP.
- Distinguish ground-truth not_observable from a model abstention on observable slots. Report coverage. A true gap with an unknown prediction is a missed alert in end-to-end recall; do not drop abstentions to inflate F1.
- Model selection uses validation. Report split/version, initialization, seed, resolution, augmentation, epochs/steps, actual stopping, hardware, precision, and package versions for each run.
- Checkpoints and logs stay in unique output folders. Never fabricate results, copy benchmark numbers as project measurements, or overwrite evidence used in a report.
- For image capture, prioritize end-to-end latency per photo as well as model-only latency. GPU timings require synchronization. Keep timing conditions consistent.

## Application semantics

- A detected empty region plus a registered product assignment supports “this position for product X needs checking/replenishment.” It does not prove SKU X is absent everywhere or inventory is zero.
- Missing detections are not proof of a fully stocked shelf. Show “chưa phát hiện vùng trống” or “chưa đủ thông tin” as appropriate.
- No exact stock quantity, depletion percentage, or true empty-pixel area may be inferred from detector box area alone.
- Phone photos need geometric alignment. Initial implementation may use user-selected shelf corners and a near-frontal capture constraint. Do not reuse raw fixed coordinates across arbitrary photos.
- Keep YOLO train/eval/inference on correctly oriented, unrectified source photos with the model preprocessing. Map all four corners of each returned box through the homography into a reference-plane polygon for slot matching. Use rectified slot crops for HOG/SVM. Record coordinate spaces; never silently swap YOLO inputs or treat bounding polygons as exact empty-pixel masks.
- Planograms need shelf ID, reference image, coordinate convention, expected SKU per region, and version. Reject inactive/unknown references; preserve the version in inspection history.
- Wrong-product placement in an occupied region is outside empty-gap-only detection. Clearly expose that limitation.
- Quality/occlusion handling must be implemented and tested or disclosed as manual checks; do not assume the detector intrinsically knows every occlusion.
- No trained weights available: show a clear model-not-ready state. Do not simulate detections as if they were real.
- Start with responsive web image upload/capture and FastAPI + SQLite. Live getUserMedia camera access needs a secure browser context; test the actual phone flow. A photo file input is the initial fallback.

## Work discipline and deliverables

- Complete each stage's concrete tasks and report the observed outcome; do not ask permission repeatedly for routine authorized project work.
- If dataset access, missing source files, hardware incompatibility, or semantic label ambiguity blocks progress, describe the exact blocker and continue independent useful work.
- Keep meaningful validation focused on data integrity, geometric mapping, incorrect product alerts, and API error handling.
- Keep README, experiment registry, known limitations, and report evidence current. Git-track source/config/docs/manifests; exclude `.venv`, caches, credentials, model binaries, raw photos, large runs, and runtime uploads.
- Do not print API keys or authentication files. Never invent metrics or claim a training run occurred without actual logs.
