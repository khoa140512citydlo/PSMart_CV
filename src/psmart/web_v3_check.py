"""Check an exported V3 report and the web API on validation images only."""

import argparse
from collections import Counter
from hashlib import sha256 as hash_bytes
from itertools import combinations
from pathlib import Path
import tempfile

from .bootstrap import configure, project_path
from .build_policenta_v3 import DEST, NAMES, VERSION, checked
from .build_public_v0 import read_csv, read_json, sha256, write_json
from .web_demo import MODELS, REPORT_CHARTS, REPORT_FILES, create_app


def overlap(boxes):
    """Report an interior point shared by two detections for a manual click test."""
    for left, right in combinations(boxes, 2):
        a, b = left["box"], right["box"]
        x1, y1, x2, y2 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
        if x2 > x1 and y2 > y1:
            return {"ids": [left["id"], right["id"]], "pixel_xy": [(x1 + x2) / 2, (y1 + y2) / 2]}
    return None


def compare_report(root, client, metadata):
    response = client.get("/api/experiments")
    response.raise_for_status()
    data = response.json()
    checked(data["dataset"] == VERSION and data["default_model"] == metadata["default_model"]
            and data["seed"] == 42 and data["latency_images"] == 40, "Unexpected report selection")
    checked([model["id"] for model in data["models"]] == list(MODELS), "Wrong model list")
    for model in data["models"]:
        key = model["id"]
        run = project_path(root, metadata["runs"][key])
        tested = read_json(run / "test/results.json")["models"][key]
        prefix = run.relative_to(root).as_posix() + "/latency_"
        timing_path, = [p for p in metadata["sources"] if p.startswith(prefix) and p.endswith("/results.json")]
        timed = read_json(project_path(root, timing_path))["models"][key]
        checked(model["threshold"] == tested["threshold"] == timed["threshold"], "Wrong threshold")
        checked(all(tested["metrics"][k] == v for k, v in model["metrics"].items()), "Web metrics mismatch")
        for scope in ("model_ms", "end_to_end_ms"):
            for statistic in ("median", "p90"):
                checked(model["latency"][scope][statistic] == timed[scope][statistic], "Web timing mismatch")
    for name in sorted(REPORT_FILES):
        endpoint = "/charts/" + name if name in REPORT_CHARTS else "/" + name.replace("_", "-")
        response = client.get(endpoint)
        response.raise_for_status()
        checked(hash_bytes(response.content).hexdigest() == metadata["files"][name], "Changed report " + name)
    return data


def inspect_validation(root, client, info):
    rows = {r["code"]: r for r in read_csv(root / DEST / "manifest.csv") if r["split"] == "val"}
    checked(len(rows) == 197 and client.get("/api/samples").json()["total"] == len(rows), "Wrong gallery size")
    ignored = next(code for code, row in rows.items() if row["ignore_full_image"] == "1")
    examples = {}
    for code in dict.fromkeys(("P087", "P041", ignored)):
        ref = client.get(f"/api/samples/{code}/reference")
        ref.raise_for_status()
        ref = ref.json()
        row = rows[code]
        checked(ref["dataset"] == VERSION and ref["split"] == "val"
                and len(ref["labels"]) == int(row["classified_voids"])
                and len(ref["ignore_boxes"]) == int(row["ignored_voids"])
                and ref["ignore_full_image"] == (row["ignore_full_image"] == "1"), "Incorrect reference " + code)
        sample = client.get(f"/demo-samples/{code}.jpg")
        sample.raise_for_status()
        checked(hash_bytes(sample.content).hexdigest() == row["sha256"], "Wrong validation image")
        examples[code] = {"labels": len(ref["labels"]), "ignored": len(ref["ignore_boxes"]),
                          "ignore_full_image": ref["ignore_full_image"], "models": {}}
        for model in info["models"]:
            key = model["id"]
            response = client.post("/api/detect", params={"model": key}, content=sample.content,
                                   headers={"content-type": "image/jpeg"})
            response.raise_for_status()
            result = response.json()
            checked(result["dataset"] == VERSION and result["model_id"] == key
                    and result["threshold"] == model["threshold"]
                    and all(result["image"][axis] == ref[axis] for axis in ("width", "height")), "Mismatched response")
            boxes = result["detections"]
            for detection in boxes:
                cid = detection["class_id"]
                checked(0 <= cid < len(NAMES) and detection["alert"] == (cid == 0)
                        and detection["confidence"] >= model["threshold"]
                        and detection["class_code"] + " " + detection["class_name"] == NAMES[cid],
                        "Invalid class or alert")
            counts = Counter(d["class_code"] for d in boxes)
            examples[code]["models"][key] = {
                "detections": len(boxes), "counts": {name.split()[0]: counts[name.split()[0]] for name in NAMES},
                "overlap": overlap(boxes),
            }
    return examples


def check_web(root, report_dir, device):
    from fastapi.testclient import TestClient

    directory = project_path(root / "deliverables", project_path(root, report_dir))
    metadata = read_json(directory / "metadata.json")
    with TestClient(create_app(root, dataset_name=VERSION, report_dir=directory, device=device)) as client:
        info = client.get("/api/model").json()
        checked(info["dataset"] == VERSION and info["model_id"] == metadata["default_model"]
                and all(m["ready"] for m in info["models"]), "V3 models unavailable")
        data = compare_report(root, client, metadata)
        examples = inspect_validation(root, client, info)
    return {"dataset": VERSION, "metadata_sha256": sha256(directory / "metadata.json"),
            "lock_sha256": sha256(root / DEST / "lock.json"), "device": device,
            "report": data, "checked_downloads": sorted(REPORT_FILES), "validation_checks": examples}


def main():
    root = configure()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report-dir", type=Path, default=Path("deliverables/v3"))
    parser.add_argument("--device", choices=("cpu", "0"), default="cpu")
    args = parser.parse_args()
    observations = check_web(root, args.report_dir, args.device)
    base = project_path(root, "outputs/audits")
    base.mkdir(parents=True, exist_ok=True)
    output = Path(tempfile.mkdtemp(prefix="web_v3_api_", dir=base)) / "checks.json"
    write_json(output, observations)
    print(output)


if __name__ == "__main__":
    main()
