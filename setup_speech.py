"""Download the English recognition model only. Never upload audio."""

from pathlib import Path
import hashlib
import httpx


def install():
    folder = Path(__file__).resolve().parent / ".local-llm" / "speech"
    folder.mkdir(parents=True, exist_ok=True)
    repo = "Systran/faster-whisper-base.en"
    with httpx.Client(follow_redirects=True, timeout=120) as client:
        info = client.get(f"https://huggingface.co/api/models/{repo}?blobs=true")
        info.raise_for_status()
        meta = info.json()
        files = {item["rfilename"]: item for item in meta["siblings"]}
        for name in ("config.json", "model.bin", "tokenizer.json", "vocabulary.txt"):
            dest = folder / name
            record = files[name]
            with client.stream(
                "GET", f"https://huggingface.co/{repo}/resolve/{meta['sha']}/{name}"
            ) as r:
                r.raise_for_status()
                tmp = dest.with_suffix(".part")
                with tmp.open("wb") as f:
                    for chunk in r.iter_bytes(1024 * 1024):
                        f.write(chunk)
            if tmp.stat().st_size != record["size"]:
                raise ValueError("Incomplete download")
            if "lfs" in record:
                with tmp.open("rb") as f:
                    if (
                        hashlib.file_digest(f, "sha256").hexdigest()
                        != record["lfs"]["sha256"]
                    ):
                        raise ValueError("Checksum mismatch")
            tmp.replace(dest)
            print(name, "ready")


if __name__ == "__main__":
    install()
