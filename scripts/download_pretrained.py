"""Download reviewed public checkpoints at pinned revisions and verify SHA-256."""
import argparse
import hashlib
import json
from pathlib import Path
import urllib.request


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="tabicl")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    config = json.loads((root / "configs/pretrained_checkpoints.json").read_text(encoding="utf-8"))[args.model]
    folder = root / "artifacts/pretrained/checkpoints" / args.model
    folder.mkdir(parents=True, exist_ok=True)
    for item in config["files"]:
        target = folder / item["name"]
        if target.is_file() and hashlib.file_digest(target.open("rb"), "sha256").hexdigest() == item["sha256"]:
            print("Verified existing", item["name"], flush=True)
            continue
        url = f"https://huggingface.co/{config['repo']}/resolve/{config['revision']}/{item['name']}"
        temporary = target.with_suffix(target.suffix+".download")
        print("Downloading", item["name"], flush=True)
        digest = hashlib.sha256()
        with urllib.request.urlopen(url, timeout=90) as response, temporary.open("wb") as stream:
            while block := response.read(1024*1024):
                stream.write(block)
                digest.update(block)
        if digest.hexdigest() != item["sha256"] or temporary.stat().st_size != item["bytes"]:
            temporary.unlink()
            raise ValueError("Checkpoint checksum or size mismatch: "+item["name"])
        temporary.replace(target)
        print("Verified downloaded", item["name"], flush=True)
    (folder / "source.json").write_text(json.dumps(config, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
