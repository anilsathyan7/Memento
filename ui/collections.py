"""Read and save named video collections as local JSON files."""

import json
import os
from pathlib import Path
import tempfile

from config import EMBEDDING_MODELS


def load_collection(path):
    """Read and validate a collection file without changing it."""
    with Path(path).open(encoding="utf-8") as stream:
        data = json.load(stream)
    if (not isinstance(data, dict) or data.get("version") != 1
            or not isinstance(data.get("name"), str) or not data["name"].strip()
            or not isinstance(data.get("videos"), list)
            or any(not isinstance(video, str) or not video.strip() or not Path(video).is_absolute()
                   for video in data["videos"])):
        raise ValueError("Invalid collection file")
    if len(set(data["videos"])) != len(data["videos"]):
        raise ValueError("Collection contains duplicate videos")
    model = data.get("embedding_model", "2b")
    if model not in ("2b", "omni", "peav"):
        raise ValueError("Invalid collection embedding model")
    data["embedding_model"] = model
    return data


def save_collection(path, name, videos, *, embedding_model="2b", create=False):
    """Write a collection atomically, refusing to overwrite a new collection."""
    path = Path(path)
    if not isinstance(embedding_model, str) or embedding_model not in EMBEDDING_MODELS:
        raise ValueError("Invalid collection embedding model")
    data = {"version": 1, "name": name, "videos": list(videos), "embedding_model": embedding_model}
    if create:
        with path.open("x", encoding="utf-8") as stream:
            json.dump(data, stream, indent=2, ensure_ascii=False)
        return

    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=f".{path.name}.", delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(data, stream, indent=2, ensure_ascii=False)
        os.replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()
