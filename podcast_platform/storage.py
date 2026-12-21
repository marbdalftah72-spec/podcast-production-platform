"""JSON persistence: repository, backups, import and export."""
from __future__ import annotations

import csv
import io
import json
import os
import shutil
from datetime import datetime
from pathlib import Path

from .validation import ValidationError


class JsonRepository:
    """A tiny file-backed JSON document store (one file, named collections)."""

    def __init__(self, path):
        self.path = Path(path)

    def exists(self) -> bool:
        return self.path.exists()

    def load_all(self) -> dict:
        if not self.path.exists():
            return {}
        text = self.path.read_text(encoding="utf-8").strip()
        if not text:
            return {}
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValidationError("storage", f"corrupt JSON in {self.path}: {exc}") from exc
        if not isinstance(data, dict):
            raise ValidationError("storage", "stored document must be a JSON object")
        return data

    def save_all(self, state: dict) -> Path:
        if not isinstance(state, dict):
            raise ValidationError("storage", "state must be a dict")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False, sort_keys=True),
                       encoding="utf-8")
        os.replace(tmp, self.path)
        return self.path

    def load_collection(self, name: str) -> list:
        value = self.load_all().get(name, [])
        return value if isinstance(value, list) else []

    def save_collection(self, name: str, items: list) -> Path:
        state = self.load_all()
        state[name] = list(items)
        return self.save_all(state)

    def backup(self, destination=None) -> Path:
        if not self.path.exists():
            raise FileNotFoundError(f"nothing to back up: {self.path}")
        if destination is None:
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            destination = self.path.with_name(f"{self.path.stem}.backup-{stamp}{self.path.suffix}")
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(self.path, destination)
        return destination

    def clear(self) -> None:
        if self.path.exists():
            self.path.unlink()

    def size_bytes(self) -> int:
        return self.path.stat().st_size if self.path.exists() else 0


def export_json(data, path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def import_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def rows_to_csv(rows: list, fieldnames: list | None = None) -> str:
    rows = list(rows)
    if fieldnames is None:
        fieldnames = []
        for row in rows:
            for key in row:
                if key not in fieldnames:
                    fieldnames.append(key)
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({k: (", ".join(map(str, v)) if isinstance(v, list) else v)
                         for k, v in row.items()})
    return buffer.getvalue()


def write_csv(rows: list, path, fieldnames: list | None = None) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(rows_to_csv(rows, fieldnames), encoding="utf-8", newline="")
    return path
