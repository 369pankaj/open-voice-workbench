"""Install the pinned SYSPIN Bengali model exports and their license files."""

import hashlib
from pathlib import Path
import tempfile
from urllib.request import urlopen

from .audio import bengali_model_root


LICENSE_HASH = "5ada5849338d2589983dac3b911fdf8c95c04bd56d0502cc7368dc3726fbd41b"
MODELS = {
    "male": ("8e898d53ded194dfa90d357de0b8c8e3c47d4905", {
        "model.onnx": "c7b3f44b0290f344c759176fb06536f2f2ca85e8ba045e76ac1ca65a2629e893",
        "tokens.txt": "9232d0fa88786b8eff95903f2e64c5084ec703531fbe4a1b2b2671c0a4c72116",
        "ATTRIBUTION": "33f74b7a5a49dee1e2151d1635f07c844915274732fc7b48d044725d3902a221",
        "LICENSE": LICENSE_HASH,
    }),
    "female": ("c344ee1197e62d6be373cb9e14634a94931bdf12", {
        "model.onnx": "28a94e3b2c692bc65b579ebbbf443d475e84c25e2b2784cef7caf21ecb90056e",
        "tokens.txt": "28afdd5249a968bf4b6baef1d2259b90a3a118a8e7b8f2fa79466cba9f419027",
        "ATTRIBUTION": "f68a5cfe82757f372594e0fb8ffc18cd1dff89e62b2bd9598b464812bc7da4c8",
        "LICENSE": LICENSE_HASH,
    }),
}


def valid_file(path, expected):
    if not path.is_file():
        return False
    with path.open("rb") as file:
        digest = hashlib.sha256()
        while block := file.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest() == expected


def install():
    root = bengali_model_root()
    ready = {}
    for speaker, (revision, files) in MODELS.items():
        folder = root / speaker
        folder.mkdir(parents=True, exist_ok=True)
        origin = f"https://huggingface.co/codebucketsolutions/bolo-syspin-bengali-{speaker}/resolve/{revision}"
        for name, expected in files.items():
            target = folder / name
            if valid_file(target, expected):
                continue
            with tempfile.TemporaryDirectory(dir=folder) as staging:
                path = Path(staging) / name
                with urlopen(f"{origin}/{name}?download=true", timeout=60) as response, path.open("wb") as out:
                    digest = hashlib.sha256()
                    while block := response.read(1024 * 1024):
                        out.write(block)
                        digest.update(block)
                if digest.hexdigest() != expected:
                    raise ValueError(f"Unexpected digest for the {speaker} Bengali {name}.")
                path.replace(target)
        ready[speaker] = str(folder)
    return {"bengali_models": ready}
