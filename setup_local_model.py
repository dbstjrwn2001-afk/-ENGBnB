import httpx, hashlib, zipfile
from pathlib import Path

root = Path(__file__).parent / ".local-llm"
root.mkdir(exist_ok=True)
with httpx.Client(timeout=100, follow_redirects=True) as c:

    def download(url, name, sha):
        p = root / name
        if (
            not p.exists()
            or hashlib.file_digest(p.open("rb"), "sha256").hexdigest() != sha
        ):
            with c.stream("GET", url) as r:
                r.raise_for_status()
                with p.open("wb") as out:
                    for b in r.iter_bytes(1048576):
                        out.write(b)
        if hashlib.file_digest(p.open("rb"), "sha256").hexdigest() != sha:
            raise ValueError("Model or server download checksum mismatch")
        print(name, "verified", flush=True)
        return p

    release = c.get(
        "https://api.github.com/repos/ggml-org/llama.cpp/releases/tags/b13544"
    ).json()
    asset = next(a for a in release["assets"] if "win-cpu-x64" in a["name"])
    z = download(
        asset["browser_download_url"], "server.zip", asset["digest"].split(":")[1]
    )
    zipfile.ZipFile(z).extractall(root / "bin")
    url = "https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/main/Qwen3-4B-Instruct-2507-Q4_K_M.gguf"
    sha = c.head(url, follow_redirects=False).headers["x-linked-etag"].strip('"')
    download(url, "instruct.gguf", sha)
