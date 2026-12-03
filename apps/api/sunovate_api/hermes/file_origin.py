"""Asal berkas: aplikasi pembuat, aplikasi pihak ketiga, tanda air, dan tautan ke luar.

Logikanya terbalik dari daftar hitam: semua berkas yang tidak terbukti dibuat Microsoft Office
diberi peringatan (aplikasi pihak ketiga yang dikenal, aplikasi lain, atau pembuat tidak tercatat),
sehingga aplikasi yang tidak ada di daftar pun tetap terlihat. Hasilnya hanya informasi untuk
pemeriksa, bukan dasar penolakan otomatis. Keterangan pembuat
mudah dipalsukan dan dokumen resmi sering tidak dibuat dengan Microsoft Office (misalnya naskah
dinas bertanda tangan elektronik), sehingga yang dilakukan adalah memperlihatkan jejak aplikasi
lain agar pegawai dapat memutuskan.

Hanya nama aplikasi dan domain yang dibaca. Nama penulis, penyunting terakhir, dan isi metadata
lain yang dapat memuat nama orang sengaja tidak dibaca.
"""

from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass, field
from urllib.parse import urlparse

from olefile import OleFileIO
from pypdf import PdfReader

MAX_ITEMS = 10
MAX_LABEL = 80

# Aplikasi pihak ketiga yang sering dipakai untuk memindai, mengonversi, atau menyunting dokumen.
THIRD_PARTY_TOOLS: tuple[tuple[str, str], ...] = (
    ("ilovepdf", "iLovePDF"),
    ("camscanner", "CamScanner"),
    ("intsig", "CamScanner"),
    ("smallpdf", "Smallpdf"),
    ("pdf24", "PDF24"),
    ("sejda", "Sejda"),
    ("adobe scan", "Adobe Scan"),
    ("genius scan", "Genius Scan"),
    ("office lens", "Microsoft Lens"),
    ("microsoft lens", "Microsoft Lens"),
    ("tiny scanner", "Tiny Scanner"),
    ("tinyscanner", "Tiny Scanner"),
    ("scanner pro", "Scanner Pro"),
    ("clear scan", "Clear Scan"),
    ("vflat", "vFlat"),
    ("notebloc", "Notebloc"),
    ("doc scanner", "Doc Scanner"),
    ("wps", "WPS Office"),
    ("kingsoft", "WPS Office"),
    ("foxit", "Foxit"),
    ("nitro", "Nitro PDF"),
    ("pdfescape", "PDFescape"),
    ("soda pdf", "Soda PDF"),
    ("sodapdf", "Soda PDF"),
    ("pdfelement", "PDFelement"),
    ("wondershare", "Wondershare"),
    ("pdfsam", "PDFsam"),
    ("pdffiller", "pdfFiller"),
    ("online2pdf", "Online2PDF"),
    ("convertio", "Convertio"),
    ("zamzar", "Zamzar"),
    ("cloudconvert", "CloudConvert"),
    ("canva", "Canva"),
    ("docusign", "DocuSign"),
    ("google docs", "Google Docs"),
    ("skia/pdf", "Google Chrome atau Google Docs"),
    ("libreoffice", "LibreOffice"),
    ("openoffice", "OpenOffice"),
    ("itext", "iText"),
    ("quartz pdfcontext", "macOS atau iOS (Quartz)"),
    # Aplikasi pemindai lain
    ("scanbot", "Scanbot"),
    ("swiftscan", "SwiftScan"),
    ("turboscan", "TurboScan"),
    ("jotnot", "JotNot"),
    ("scannable", "Evernote Scannable"),
    ("evernote", "Evernote"),
    ("dropbox", "Dropbox"),
    ("naps2", "NAPS2"),
    ("vuescan", "VueScan"),
    ("simple scan", "Simple Scan"),
    ("fast scanner", "Fast Scanner"),
    ("smart doc scanner", "Smart Doc Scanner"),
    ("pdf scanner", "PDF Scanner"),
    ("samsung notes", "Samsung Notes"),
    ("readdle", "Readdle"),
    ("pdf expert", "PDF Expert"),
    ("xodo", "Xodo"),
    ("kdan", "Kdan PDF"),
    # Pengonversi daring lain
    ("lightpdf", "LightPDF"),
    ("hipdf", "HiPDF"),
    ("pdf2go", "PDF2Go"),
    ("freepdfconvert", "FreePDFConvert"),
    ("pdfcandy", "PDF Candy"),
    ("pdf candy", "PDF Candy"),
    ("docfly", "DocFly"),
    ("pdf-xchange", "PDF-XChange"),
    ("primopdf", "PrimoPDF"),
    ("cutepdf", "CutePDF"),
    ("pdfcreator", "PDFCreator"),
    ("bullzip", "Bullzip PDF"),
    ("dopdf", "doPDF"),
    ("novapdf", "novaPDF"),
    # Pustaka pembuat PDF yang dipakai banyak aplikasi pemindai dan pengonversi
    ("pdfium", "PDFium"),
    ("pdfsharp", "PDFsharp"),
    ("podofo", "PoDoFo"),
    ("pdfbox", "Apache PDFBox"),
    ("ghostscript", "Ghostscript"),
    ("pspdfkit", "PSPDFKit"),
    ("nutrient", "Nutrient (PSPDFKit)"),
    ("pdftron", "PDFTron"),
    ("apryse", "Apryse"),
    ("aspose", "Aspose"),
    ("syncfusion", "Syncfusion"),
    ("mupdf", "MuPDF"),
    ("reportlab", "ReportLab"),
    ("tcpdf", "TCPDF"),
    ("fpdf", "FPDF"),
    ("dompdf", "Dompdf"),
    ("wkhtmltopdf", "wkhtmltopdf"),
    ("pypdf", "pypdf"),
    # Pustaka dan layanan pembuat berkas Excel atau Word. Pustaka seperti openpyxl menulis nama
    # aplikasi "Microsoft Excel Compatible / Openpyxl", jadi harus dikenali sebelum pola Office.
    ("openpyxl", "openpyxl"),
    ("xlsxwriter", "XlsxWriter"),
    ("python-docx", "python-docx"),
    ("apache poi", "Apache POI"),
    ("npoi", "NPOI"),
    ("epplus", "EPPlus"),
    ("closedxml", "ClosedXML"),
    ("phpspreadsheet", "PhpSpreadsheet"),
    ("phpexcel", "PHPExcel"),
    ("phpword", "PHPWord"),
    ("sheetjs", "SheetJS"),
    ("onlyoffice", "ONLYOFFICE"),
    ("google sheets", "Google Sheets"),
    ("zoho", "Zoho"),
    ("android", "Android"),
)
_OFFICE = re.compile(
    r"microsoft(?:®)?\s*(?:office\s*)?(?:word|excel|office|powerpoint)", re.IGNORECASE
)
_WATERMARK = re.compile(
    r"(scanned with|dipindai dengan|created with|dibuat dengan|made with|converted (?:by|with)|"
    r"powered by|generated by|evaluation (?:version|copy)|trial version|unregistered|"
    r"watermark|camscanner|ilovepdf|smallpdf|pdf24|adobe scan)",
    re.IGNORECASE,
)
_APP_XML = re.compile(rb"<Application>([^<]{1,200})</Application>")
_EXTERNAL_HYPERLINK = re.compile(
    rb"<Relationship\b(?=[^>]*\bTargetMode=\"External\")(?=[^>]*/hyperlink\")"
    rb"[^>]*\bTarget=\"([^\"]+)\"",
    re.IGNORECASE,
)
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


# Status asal: OFFICE, THIRD_PARTY (aplikasi pihak ketiga yang dikenal), OTHER_APPLICATION
# (aplikasi selain Office yang tidak ada di daftar), UNKNOWN (pembuat tidak tercatat atau tidak
# terbaca), NOT_APPLICABLE (teks biasa tidak memiliki keterangan pembuat).
@dataclass(frozen=True, slots=True)
class FileOrigin:
    status: str = "UNKNOWN"
    application: str | None = None
    made_with_office: bool = False
    third_party_tools: tuple[str, ...] = ()
    watermarks: tuple[str, ...] = ()
    external_domains: tuple[str, ...] = ()
    vendor_domains: tuple[str, ...] = field(default=())

    def as_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
            "application": self.application,
            "madeWithOffice": self.made_with_office,
            "thirdPartyTools": list(self.third_party_tools),
            "watermarks": list(self.watermarks),
            "externalDomains": list(self.external_domains),
            "vendorDomains": list(self.vendor_domains),
            "needsAttention": self.status not in {"OFFICE", "NOT_APPLICABLE"}
            or bool(self.watermarks or self.vendor_domains),
        }


def _label(value: object) -> str | None:
    text = _CONTROL.sub(" ", str(value)).strip()
    return text[:MAX_LABEL] if text else None


def _tools_in(text: str) -> list[str]:
    lowered = text.lower()
    return [name for marker, name in THIRD_PARTY_TOOLS if marker in lowered]


def _domain(url: str) -> str | None:
    host = urlparse(url.strip()).hostname
    return host.lower().removeprefix("www.") if host else None


def _unique(items: list[str]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(item for item in items if item))[:MAX_ITEMS]


def _pdf(payload: bytes) -> tuple[list[str], list[str]]:
    reader = PdfReader(io.BytesIO(payload))
    meta = reader.metadata
    apps = [
        label
        for key in ("/Producer", "/Creator")
        if meta is not None and (label := _label(meta.get(key, "")))
    ]
    # XMP: hanya alat pembuat dan producer. dc:creator berisi nama penulis, sengaja tidak dibaca.
    xmp = reader.xmp_metadata
    if xmp is not None:
        for value in (xmp.xmp_creator_tool, xmp.pdf_producer):
            if value and (label := _label(value)):
                apps.append(label)
    urls: list[str] = []
    for page in reader.pages:
        for annot in page.get("/Annots") or []:
            action = annot.get_object().get("/A")
            uri = action.get_object().get("/URI") if action is not None else None
            if uri is not None:
                urls.append(str(uri))
    return apps, urls


def _ooxml(payload: bytes) -> tuple[list[str], list[str]]:
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        names = {entry.filename for entry in archive.infolist()}
        apps: list[str] = []
        if "docProps/app.xml" in names:
            found = _APP_XML.search(archive.read("docProps/app.xml"))
            if found and (label := _label(found.group(1).decode("utf-8", "replace"))):
                apps.append(label)
        urls = [
            target.decode("utf-8", "replace")
            for name in names
            if name.endswith(".rels")
            for target in _EXTERNAL_HYPERLINK.findall(archive.read(name))
        ]
    return apps, urls


def _xls(payload: bytes) -> tuple[list[str], list[str]]:
    with OleFileIO(io.BytesIO(payload)) as container:
        raw = container.get_metadata().creating_application
    value = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else raw
    label = _label(value) if value else None
    return ([label] if label else []), []


def _snippet(line: str, start: int) -> str:
    """Potongan baris yang berpusat pada kata tanda air, agar kata itu tidak terpotong."""
    clean = _CONTROL.sub(" ", line).strip()
    offset = len(line) - len(line.lstrip())
    begin = max(0, start - offset - 30)
    piece = clean[begin : begin + MAX_LABEL]
    return ("…" if begin > 0 else "") + piece + ("…" if begin + MAX_LABEL < len(clean) else "")


def analyze_origin(extension: str, payload: bytes, text: str) -> FileOrigin:
    """Kumpulkan jejak asal berkas. Kegagalan membaca metadata tidak menggagalkan ekstraksi."""
    if extension in {".txt", ".md"}:
        return FileOrigin(
            status="NOT_APPLICABLE",
            watermarks=_unique(
                [
                    _snippet(line, m.start())
                    for line in text.splitlines()
                    if (m := _WATERMARK.search(line))
                ]
            ),
        )
    apps: list[str] = []
    urls: list[str] = []
    try:
        if extension == ".pdf":
            apps, urls = _pdf(payload)
        elif extension in {".docx", ".xlsx"}:
            apps, urls = _ooxml(payload)
        elif extension == ".xls":
            apps, urls = _xls(payload)
    except Exception:  # noqa: BLE001 - metadata hanya informasi; isi sudah lolos pemeriksaan
        apps, urls = [], []

    application = " / ".join(_unique(apps)) or None
    domains = _unique([d for url in urls if (d := _domain(url))])
    vendor = _unique([d for d in domains if _tools_in(d)])
    watermarks = _unique(
        [_snippet(line, m.start()) for line in text.splitlines() if (m := _WATERMARK.search(line))]
    )
    tools = _unique(_tools_in(application or "") + [t for d in vendor for t in _tools_in(d)])
    tools = _unique([*tools, *[t for w in watermarks for t in _tools_in(w)]])
    office = bool(application and _OFFICE.search(application)) and not tools
    if office:
        status = "OFFICE"
    elif tools:
        status = "THIRD_PARTY"
    elif application:
        status = "OTHER_APPLICATION"
    else:
        status = "UNKNOWN"
    return FileOrigin(
        status=status,
        application=application,
        made_with_office=office,
        third_party_tools=tools,
        watermarks=watermarks,
        external_domains=domains,
        vendor_domains=vendor,
    )
