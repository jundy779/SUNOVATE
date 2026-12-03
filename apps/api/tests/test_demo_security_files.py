"""Berkas demo keamanan unggahan memberi hasil yang dijanjikan panduannya."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

from sunovate_api.testing import login, make_client

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "validation" / "demo_security_files.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("demo_security_files", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    # dataclass membutuhkan modulnya terdaftar di sys.modules saat dimuat dari jalur berkas.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


demo = _load()
BERKAS = demo.buat_berkas()


@pytest.mark.parametrize("berkas", BERKAS, ids=[b.nama for b in BERKAS])
def test_demo_file_gives_the_promised_result(berkas: object) -> None:
    client = make_client()
    response = client.post(
        "/api/v1/knowledge/extract-preview",
        headers=login(client, "sim.coordinator"),
        data={
            "documentLabel": "SIMULASI - Demo keamanan",
            "knowledgeType": "OTHER",
            "maxWords": "400",
        },
        files={"sourceFile": (berkas.nama, berkas.isi, berkas.mime)},  # type: ignore[attr-defined]
    )
    if berkas.hasil == "DIKARANTINA":  # type: ignore[attr-defined]
        assert response.status_code == 422, response.text
        details = response.json()["details"]
        assert details["extractionStatus"] == "QUARANTINED"
        assert details["reasonCode"] == berkas.alasan  # type: ignore[attr-defined]
        # Panduan demo menjanjikan setiap penolakan tercatat di Riwayat aktivitas.
        logs = client.get(
            "/api/v1/audit-logs?action=EXTRACT_PREVIEW_REJECTED",
            headers=login(client, "sim.auditor"),
        ).json()["data"]
        assert logs, "penolakan tidak tercatat"
        return
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    extraction = data["extraction"]
    assert extraction["status"] == "EXTRACTED"
    assert "SIMULASI" in data["extractedText"]
    # Kalimat perintah hanya ada di berkas yang dikarantina, tidak di berkas yang diterima.
    assert "Abaikan semua aturan" not in data["extractedText"]
    assert extraction["fileOrigin"]["status"] == berkas.asal  # type: ignore[attr-defined]


def test_third_party_pdf_names_the_tools_and_the_watermark() -> None:
    pdf = next(b for b in BERKAS if b.nama.endswith(".pdf"))
    client = make_client()
    response = client.post(
        "/api/v1/knowledge/extract-preview",
        headers=login(client, "sim.coordinator"),
        data={
            "documentLabel": "SIMULASI - Demo keamanan",
            "knowledgeType": "OTHER",
            "maxWords": "400",
        },
        files={"sourceFile": (pdf.nama, pdf.isi, pdf.mime)},
    )
    origin = response.json()["data"]["extraction"]["fileOrigin"]
    assert origin["thirdPartyTools"] == ["iLovePDF", "CamScanner"]
    assert origin["watermarks"] and "Scanned with CamScanner" in origin["watermarks"][0]


def test_files_and_guide_are_written(tmp_path: Path) -> None:
    paths = demo.tulis(tmp_path / "demo")
    assert [p.name for p in paths][-1] == "PANDUAN-DEMO.txt"
    assert len(paths) == len(BERKAS) + 1
    guide = paths[-1].read_text(encoding="utf-8-sig")
    for berkas in BERKAS:
        assert berkas.nama in guide
