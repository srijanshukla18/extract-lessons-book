from pathlib import Path

from extract_lessons_book.ocr import GlmOcrCLI


def test_ollama_runtime_config_generation(tmp_path: Path):
    cli = GlmOcrCLI(
        command="glmocr",
        mode="selfhosted",
        enable_layout=True,
        ocr_api_mode="ollama_generate",
        ocr_api_host="localhost",
        ocr_api_port=11434,
        ocr_api_path="/api/generate",
        ocr_model="glm-ocr",
    )

    config_path = cli._resolve_config_path(tmp_path)
    assert config_path is not None
    payload = Path(config_path).read_text(encoding="utf-8")
    assert '"enabled": false' in payload
    assert '"enable_layout": true' in payload
    assert '"api_mode": "ollama_generate"' in payload
    assert '"model": "glm-ocr"' in payload
