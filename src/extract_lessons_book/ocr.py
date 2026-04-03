from __future__ import annotations

import json
import shlex
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .utils import read_text


@dataclass
class OCRParseResult:
    markdown: str
    layout_json: dict[str, Any] | None = None


class GlmOcrCLI:
    def __init__(
        self,
        command: str = "glmocr",
        config_path: str | None = None,
        api_key: str | None = None,
        mode: str | None = None,
        enable_layout: bool | None = None,
        ocr_api_mode: str | None = None,
        ocr_api_host: str | None = None,
        ocr_api_port: int | None = None,
        ocr_api_path: str | None = None,
        ocr_api_url: str | None = None,
        ocr_model: str | None = None,
    ) -> None:
        self.command = command
        self.config_path = config_path
        self.api_key = api_key
        self.mode = mode
        self.enable_layout = enable_layout
        self.ocr_api_mode = ocr_api_mode
        self.ocr_api_host = ocr_api_host
        self.ocr_api_port = ocr_api_port
        self.ocr_api_path = ocr_api_path
        self.ocr_api_url = ocr_api_url
        self.ocr_model = ocr_model

    def available(self) -> bool:
        parts = shlex.split(self.command)
        if not parts:
            return False
        return shutil.which(parts[0]) is not None

    def parse_document(self, source_path: Path) -> OCRParseResult:
        if not self.available():
            raise RuntimeError(
                f"GLM-OCR CLI not found for command '{self.command}'. Install glmocr or pass --glmocr-command."
            )

        with tempfile.TemporaryDirectory(prefix="glmocr-") as tmp_dir_name:
            tmp_dir = Path(tmp_dir_name)
            command = shlex.split(self.command) + ["parse", str(source_path), "--output", str(tmp_dir)]
            config_path = self._resolve_config_path(tmp_dir)
            if config_path:
                command.extend(["--config", config_path])
            if self.api_key:
                command.extend(["--api-key", self.api_key])
            resolved_mode = self._resolved_mode()
            if resolved_mode:
                command.extend(["--mode", resolved_mode])

            completed = subprocess.run(command, capture_output=True, text=True, check=False)
            if completed.returncode != 0:
                raise RuntimeError(
                    "GLM-OCR CLI failed.\n"
                    f"Command: {' '.join(command)}\n"
                    f"stdout:\n{completed.stdout}\n"
                    f"stderr:\n{completed.stderr}"
                )

            markdown_path = _pick_first(tmp_dir, (".md", ".markdown", ".txt"))
            json_path = _pick_first(tmp_dir, (".json",))

            markdown = read_text(markdown_path) if markdown_path else ""
            layout_json = None
            if json_path:
                layout_json = json.loads(read_text(json_path))

            if not markdown and layout_json is not None:
                markdown = _flatten_json_text(layout_json)
            if not markdown.strip():
                raise RuntimeError(f"GLM-OCR did not produce readable text for {source_path}")
            return OCRParseResult(markdown=markdown, layout_json=layout_json)

    def _resolved_mode(self) -> str | None:
        if self.mode:
            return self.mode
        if self.ocr_api_mode or self.ocr_api_host or self.ocr_api_url or self.ocr_model:
            return "selfhosted"
        return None

    def _resolve_config_path(self, tmp_dir: Path) -> str | None:
        runtime_payload = self._runtime_config_payload()
        if not self.config_path and not runtime_payload:
            return None
        if self.config_path and not runtime_payload:
            return self.config_path

        base: dict[str, Any] = {}
        if self.config_path:
            try:
                import yaml
            except ImportError as exc:
                raise RuntimeError("PyYAML is required to merge GLM-OCR config overlays.") from exc
            base = yaml.safe_load(Path(self.config_path).read_text(encoding="utf-8")) or {}

        merged = _deep_merge(base, runtime_payload or {})
        runtime_path = tmp_dir / "glmocr-runtime-config.yaml"
        runtime_path.write_text(json.dumps(merged, indent=2), encoding="utf-8")
        return str(runtime_path)

    def _runtime_config_payload(self) -> dict[str, Any] | None:
        pipeline: dict[str, Any] = {}
        resolved_mode = self._resolved_mode()

        if self.enable_layout is not None:
            pipeline["enable_layout"] = self.enable_layout
        if resolved_mode == "selfhosted":
            pipeline.setdefault("maas", {})["enabled"] = False
        elif resolved_mode == "maas":
            pipeline.setdefault("maas", {})["enabled"] = True

        ocr_api: dict[str, Any] = {}
        if self.ocr_api_mode:
            ocr_api["api_mode"] = self.ocr_api_mode
        if self.ocr_api_host:
            ocr_api["api_host"] = self.ocr_api_host
        if self.ocr_api_port is not None:
            ocr_api["api_port"] = self.ocr_api_port
        if self.ocr_api_path:
            ocr_api["api_path"] = self.ocr_api_path
        if self.ocr_api_url:
            ocr_api["api_url"] = self.ocr_api_url
        if self.ocr_model:
            ocr_api["model"] = self.ocr_model
        if ocr_api:
            pipeline["ocr_api"] = ocr_api

        if not pipeline:
            return None
        return {"pipeline": pipeline}


def _pick_first(root: Path, suffixes: tuple[str, ...]) -> Path | None:
    candidates = sorted(
        (path for path in root.rglob("*") if path.is_file() and path.suffix.lower() in suffixes),
        key=lambda path: (len(path.parts), path.name),
    )
    return candidates[0] if candidates else None


def _flatten_json_text(value: Any) -> str:
    parts: list[str] = []
    if isinstance(value, dict):
        for inner in value.values():
            parts.append(_flatten_json_text(inner))
    elif isinstance(value, list):
        for inner in value:
            parts.append(_flatten_json_text(inner))
    elif isinstance(value, str):
        parts.append(value)
    return "\n".join(part for part in parts if part.strip())


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged
