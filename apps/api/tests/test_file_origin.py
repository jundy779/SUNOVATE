"""Asal berkas: jejak aplikasi pihak ketiga terlihat oleh pemeriksa, tanpa nama orang."""

from __future__ import annotations

import io
import zipfile

from docx import Document
from openpyxl import Workbook
from pypdf import PdfReader, PdfWriter
from pypdf.annotations import Link
from pypdf.generic import DecodedStreamObject, NameObject
from test_document_extraction import _make_text_pdf

from sunovate_api.hermes.file_origin import analyze_origin
from sunovate_api.testing import login, make_client

TEKS = "SIMULASI isi dokumen pengetahuan untuk pemeriksaan pegawai berwenang."


def _pdf(text: str = TEKS, metadata: dict[str, str] | None = None, url: str | None = None) -> bytes:
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(_make_text_pdf([text]))))
    if metadata:
        writer.add_metadata(metadata)
    if url:
        writer.add_annotation(0, Link(rect=(50, 50, 200, 70), url=url))
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def _docx(application: str | None = None, link: str | None = None) -> bytes:
    document = Document()
    document.add_paragraph(TEKS)
    buffer = io.BytesIO()
    document.save(buffer)
    source = zipfile.ZipFile(io.BytesIO(buffer.getvalue()))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as target:
        for entry in source.infolist():
            data = source.read(entry)
            if entry.filename == "docProps/app.xml" and application is not None:
                data = (
                    b'<?xml version="1.0" encoding="UTF-8"?><Properties xmlns="http://schemas.'
                    b'openxmlformats.org/officeDocument/2006/extended-properties"><Application>'
                    + application.encode()
                    + b"</Application></Properties>"
                )
            if entry.filename == "word/_rels/document.xml.rels" and link is not None:
                data = data.replace(
                    b"</Relationships>",
                    b'<Relationship Id="rIdL" Type="http://schemas.openxmlformats.org/'
                    b'officeDocument/2006/relationships/hyperlink" Target="'
                    + link.encode()
                    + b'" TargetMode="External"/></Relationships>',
                )
            target.writestr(entry.filename, data)
    return out.getvalue()


def test_third_party_tools_watermark_and_vendor_link_are_reported() -> None:
    text = f"{TEKS}\nScanned with CamScanner"
    payload = _pdf(
        text, {"/Producer": "iLovePDF", "/Creator": "CamScanner"}, "https://www.ilovepdf.com"
    )
    origin = analyze_origin(".pdf", payload, text).as_dict()
    assert origin["thirdPartyTools"] == ["iLovePDF", "CamScanner"]
    assert origin["watermarks"] == ["Scanned with CamScanner"]
    assert origin["externalDomains"] == ["ilovepdf.com"]
    assert origin["vendorDomains"] == ["ilovepdf.com"]
    assert origin["madeWithOffice"] is False
    assert origin["needsAttention"] is True


def test_office_file_with_official_reference_link_needs_no_attention() -> None:
    payload = _docx("Microsoft Office Word", "https://jdih.kemenkeu.go.id/peraturan")
    origin = analyze_origin(".docx", payload, TEKS).as_dict()
    assert origin["application"] == "Microsoft Office Word"
    assert origin["madeWithOffice"] is True
    assert origin["status"] == "OFFICE"
    assert origin["externalDomains"] == ["jdih.kemenkeu.go.id"]
    assert origin["vendorDomains"] == []
    assert origin["needsAttention"] is False


def test_docx_saved_by_third_party_editor_is_reported() -> None:
    origin = analyze_origin(".docx", _docx("WPS Office"), TEKS).as_dict()
    assert origin["thirdPartyTools"] == ["WPS Office"]
    assert origin["madeWithOffice"] is False


def test_excel_written_by_a_library_is_not_counted_as_office() -> None:
    # openpyxl menulis "Microsoft Excel Compatible / Openpyxl"; tidak boleh lolos sebagai Office.
    workbook = Workbook()
    workbook.active.append([TEKS])
    buffer = io.BytesIO()
    workbook.save(buffer)
    origin = analyze_origin(".xlsx", buffer.getvalue(), TEKS).as_dict()
    assert origin["status"] == "THIRD_PARTY"
    assert origin["thirdPartyTools"] == ["openpyxl"]
    assert origin["madeWithOffice"] is False
    assert origin["needsAttention"] is True


def test_xlsx_application_is_read() -> None:
    workbook = Workbook()
    workbook.active.append([TEKS])
    buffer = io.BytesIO()
    workbook.save(buffer)
    origin = analyze_origin(".xlsx", buffer.getvalue(), TEKS)
    assert origin.application is not None


def test_watermark_at_end_of_long_line_is_not_cut_off() -> None:
    line = "SIMULASI pedoman penerbitan SUN ritel untuk pemeriksaan pegawai berwenang. " * 2
    origin = analyze_origin(".txt", b"", line + "Scanned with CamScanner")
    assert origin.watermarks[0].startswith("…")
    assert "Scanned with CamScanner" in origin.watermarks[0]


def test_author_and_other_person_names_are_never_read() -> None:
    payload = _pdf(metadata={"/Author": "Budi Santoso", "/Producer": "Microsoft® Word"})
    origin = analyze_origin(".pdf", payload, TEKS).as_dict()
    assert "Budi" not in repr(origin)
    assert origin["madeWithOffice"] is True


def test_unreadable_metadata_never_breaks_extraction_and_is_flagged_unknown() -> None:
    for extension, payload in ((".pdf", b"bukan pdf"), (".docx", b"bukan zip")):
        origin = analyze_origin(extension, payload, TEKS).as_dict()
        assert origin["application"] is None
        assert origin["status"] == "UNKNOWN"
        assert origin["needsAttention"] is True


def test_plain_text_has_no_creator_and_is_not_flagged() -> None:
    origin = analyze_origin(".txt", b"teks", TEKS).as_dict()
    assert origin["status"] == "NOT_APPLICABLE"
    assert origin["needsAttention"] is False


def test_adobe_scan_and_pdf_libraries_are_named_third_party() -> None:
    for producer, expected in (
        ("Adobe Scan for Android 23.11.0", "Adobe Scan"),
        ("PDFium", "PDFium"),
        ("Scanbot SDK", "Scanbot"),
    ):
        origin = analyze_origin(".pdf", _pdf(metadata={"/Producer": producer}), TEKS).as_dict()
        assert origin["status"] == "THIRD_PARTY", producer
        assert expected in origin["thirdPartyTools"], producer
        assert origin["needsAttention"] is True


def test_any_other_application_outside_the_list_is_still_flagged() -> None:
    for producer in (
        "Adobe Acrobat Pro (64-bit) 24.1",
        "Microsoft: Print To PDF",
        "Aplikasi Baru 1.0",
    ):
        origin = analyze_origin(".pdf", _pdf(metadata={"/Producer": producer}), TEKS).as_dict()
        assert origin["status"] == "OTHER_APPLICATION", producer
        assert origin["application"] == producer
        assert origin["needsAttention"] is True


def test_pdf_without_any_creator_is_flagged_unknown() -> None:
    origin = analyze_origin(".pdf", _make_text_pdf([TEKS]), TEKS).as_dict()
    assert origin["status"] == "UNKNOWN"
    assert origin["needsAttention"] is True


def test_creator_tool_written_only_in_xmp_is_detected_without_author() -> None:
    xmp = (
        b'<?xpacket begin="" id="W5M0MpCehiHzreSzNTczkc9d"?>'
        b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF '
        b'xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
        b'<rdf:Description rdf:about="" xmlns:xmp="http://ns.adobe.com/xap/1.0/" '
        b'xmlns:dc="http://purl.org/dc/elements/1.1/">'
        b"<xmp:CreatorTool>CamScanner</xmp:CreatorTool>"
        b"<dc:creator><rdf:Seq><rdf:li>Budi Santoso</rdf:li></rdf:Seq></dc:creator>"
        b'</rdf:Description></rdf:RDF></x:xmpmeta><?xpacket end="w"?>'
    )
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(_make_text_pdf([TEKS]))))
    stream = DecodedStreamObject()
    stream.set_data(xmp)
    stream.update(
        {NameObject("/Type"): NameObject("/Metadata"), NameObject("/Subtype"): NameObject("/XML")}
    )
    writer._root_object[NameObject("/Metadata")] = writer._add_object(stream)
    buffer = io.BytesIO()
    writer.write(buffer)
    origin = analyze_origin(".pdf", buffer.getvalue(), TEKS).as_dict()
    assert "CamScanner" in origin["thirdPartyTools"]
    assert "Budi" not in repr(origin)


def test_extract_preview_shows_origin_and_audits_tool_names_only() -> None:
    text = f"{TEKS}\nScanned with CamScanner"
    payload = _pdf(text, {"/Producer": "iLovePDF", "/Author": "Budi Santoso"})
    client = make_client()
    headers = login(client, "sim.coordinator")
    response = client.post(
        "/api/v1/knowledge/extract-preview",
        headers=headers,
        data={
            "documentLabel": "SIMULASI - Hasil pindaian",
            "knowledgeType": "OTHER",
            "maxWords": "400",
        },
        files={"sourceFile": ("SIMULASI-pindaian.pdf", payload, "application/pdf")},
    )
    assert response.status_code == 200, response.text
    origin = response.json()["data"]["extraction"]["fileOrigin"]
    assert origin["thirdPartyTools"] == ["iLovePDF", "CamScanner"]
    assert origin["needsAttention"] is True
    assert "Budi" not in response.text

    logs = client.get(
        "/api/v1/audit-logs?action=EXTRACT_PREVIEW", headers=login(client, "sim.auditor")
    ).json()["data"]
    assert logs[0]["detail"]["thirdPartyTools"] == ["iLovePDF", "CamScanner"]
    assert "Budi" not in repr(logs[0])
