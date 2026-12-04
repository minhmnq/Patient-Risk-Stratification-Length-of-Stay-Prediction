"""Build a compact, self-contained bundle with frozen fd45891cfdd2 splits & deployed OOFs for Google Colab Ultra.

Does not modify any frozen base-run files or delivery artifacts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def collect_bundle_files(root: Path, base_run: str = "fd45891cfdd2", deployed_exp: str = "452996191a04") -> list[Path]:
    required = [
        root / "data/raw/diabetic_data.csv",
        root / "data/raw/IDS_mapping.csv",
        root / f"reports/runs/{base_run}/manifest.json",
        root / f"reports/runs/{base_run}/patient_split.csv",
        root / f"reports/runs/{base_run}/classification/fold_assignment.csv",
        root / f"reports/runs/{base_run}/regression/fold_assignment.csv",
        root / "configs/pretrained_checkpoints.json",
        root / "configs/pretrained_promotion.json",
        root / "configs/diagnosis_mapping.csv",
        root / "scripts/colab_ultra_benchmark.py",
    ]
    missing = [p for p in required if not p.is_file()]
    if missing:
        raise FileNotFoundError("Missing required files for Colab bundle:\n" + "\n".join(str(p) for p in missing))

    files: list[Path] = list(required)
    # Include read-only core package sources + GPU profiles helper
    for py_file in sorted((root / "src/patient_risk").glob("*.py")):
        files.append(py_file)
    for extra_py in [
        root / "src/patient_risk/experiments/__init__.py",
        root / "src/patient_risk/experiments/gpu_profiles.py",
    ]:
        if extra_py.is_file():
            files.append(extra_py)
    # Include frozen baseline & RF CV OOF predictions
    for pattern in [
        f"reports/runs/{base_run}/classification/cv_dummy_*.npz",
        f"reports/runs/{base_run}/classification/cv_random_forest_balanced_*.npz",
        f"reports/runs/{base_run}/regression/cv_dummy_*.npz",
        f"artifacts/pretrained/{deployed_exp}/los_catboost_depth5_fold*/oof.npz",
        f"artifacts/pretrained/{deployed_exp}/los_catboost_depth5_fold*/oof.json",
        f"artifacts/pretrained/{deployed_exp}/readmission_catboost_depth7_fold*/oof.npz",
        f"artifacts/pretrained/{deployed_exp}/readmission_catboost_depth7_fold*/oof.json",
    ]:
        matched = sorted(root.glob(pattern))
        if not matched:
            raise FileNotFoundError(f"Expected bundle files matching: {pattern}")
        files.extend(matched)

    # Deduplicate preserving order
    seen: set[Path] = set()
    unique: list[Path] = []
    for p in files:
        if p not in seen:
            seen.add(p)
            unique.append(p)
    return unique


def build_bundle(root: Path, out_zip: Path, base_run: str = "fd45891cfdd2", deployed_exp: str = "452996191a04") -> Path:
    files = collect_bundle_files(root, base_run=base_run, deployed_exp=deployed_exp)
    manifest = {
        "base_run": base_run,
        "deployed_experiment": deployed_exp,
        "sha256": {p.relative_to(root).as_posix(): sha256_file(p) for p in files},
    }
    out_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for p in files:
            zf.write(p, arcname=p.relative_to(root).as_posix())
        zf.writestr("colab_bundle_manifest.json", json.dumps(manifest, indent=2, sort_keys=True))

    zip_hash = sha256_file(out_zip)
    sha_file = out_zip.with_suffix(out_zip.suffix + ".sha256")
    sha_file.write_text(f"{zip_hash}  {out_zip.name}\n", encoding="utf-8")
    print(f"Built {out_zip} ({out_zip.stat().st_size / (1024 * 1024):.2f} MB, {len(files)} files)")
    print(f"SHA-256: {zip_hash}")
    return out_zip


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-run", default="fd45891cfdd2")
    parser.add_argument("--deployed-exp", default="452996191a04")
    parser.add_argument("--output", type=Path, default=ROOT / "dist/colab_ultra_bundle_fd45891cfdd2.zip")
    args = parser.parse_args()
    build_bundle(ROOT, args.output, base_run=args.base_run, deployed_exp=args.deployed_exp)


if __name__ == "__main__":
    main()
