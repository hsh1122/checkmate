"""Read uploaded files in memory. Documents never supply paths to open or links to visit."""

from io import BytesIO
from pathlib import Path
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED

MAX_BYTES = 8 * 1024 * 1024
MAX_CHARS = 80_000


class _DocumentError(ValueError):
    """Errors with a message suitable for showing directly to the student."""


def _plain(data):
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("gb18030")


def _xml_part(archive, name, limit):
    # Read only the two XML parts we use. Images and embedded files stay compressed.
    info = archive.getinfo(name)
    if info.file_size > limit or info.compress_type not in (ZIP_STORED, ZIP_DEFLATED):
        raise _DocumentError("Word 内部文件过大或压缩方式不受支持，请精简后另存为 DOCX。")
    with archive.open(info) as part:
        raw = part.read(limit + 1)
    if len(raw) > limit or b"<!DOCTYPE" in raw.replace(b"\0", b""):
        raise _DocumentError("Word 内部 XML 超出限制或含不支持的文档类型声明。")
    return ET.fromstring(raw)


def _docx(data):
    with ZipFile(BytesIO(data)) as archive:
        root = _xml_part(archive, "word/document.xml", 4 * 1024 * 1024)
        rels = "word/_rels/document.xml.rels"
        targets = {}
        if rels in archive.namelist():
            for rel in _xml_part(archive, rels, 512 * 1024):
                if rel.get("Type", "").endswith("/hyperlink"):
                    targets[rel.get("Id")] = rel.get("Target", "")

    body = root.find("{*}body")
    if body is None:
        raise _DocumentError("Word 文件缺少正文，请重新另存为 DOCX。")

    # A field's instruction can be split across runs. Keep the displayed result
    # and add only HTTP(S) targets, never arbitrary field instructions.
    hyperlink = re.compile(r'\bHYPERLINK\s+"?(https?://[^"\s]+)', re.I)
    added_chars = 0

    def render(node, depth=0):
        nonlocal added_chars
        if depth > 96:
            raise _DocumentError("Word 文档嵌套层级过多，请简化格式。")
        tag = node.tag.split("}")[-1]
        if tag in ("del", "moveFrom", "instrText", "delText") or tag.endswith("Pr"):
            return ""
        if tag == "t":
            return node.text or ""
        if tag in ("br", "cr"):
            return "\n"
        if tag == "tab":
            return "\t"

        parts = [render(child, depth + 1) for child in node]
        if tag == "tr":
            return " | ".join(p.strip() for p in parts if p.strip()) + "\n"
        text = "".join(parts)
        urls = []
        if tag == "hyperlink":
            key = next((v for k, v in node.items() if k.endswith("}id")), "")
            urls = [targets.get(key, "")]
        elif tag == "fldSimple":
            urls = hyperlink.findall(next((v for k, v in node.items() if k.endswith("}instr")), ""))
        elif tag == "p":
            urls = hyperlink.findall(
                "".join(i.text or "" for i in node.iterfind(".//{*}instrText"))
            )
        for url in urls:
            if re.match(r"https?://", url, re.I) and url not in text:
                added_chars += len(url)
                if added_chars > MAX_CHARS:
                    raise _DocumentError("超链接总长度超过 80,000 字符。")
                text += " (" + url + ")"
        return text + "\n" if tag == "p" else text

    return render(body)


def _pdf(data):
    try:
        from pypdf import PdfReader
    except ImportError:
        raise _DocumentError("当前环境未安装 pypdf，请安装依赖或改用 DOCX、TXT。")
    if b"%PDF-" not in data[:1024]:
        raise _DocumentError("文件不是有效的 PDF，请检查格式。")
    reader = PdfReader(BytesIO(data))
    if reader.is_encrypted:
        raise _DocumentError("暂不支持加密 PDF，请先解除密码保护。")
    if len(reader.pages) > 200:
        raise _DocumentError("PDF 超过 200 页，请截取所需部分。")
    pages = []
    size = 0
    for page in reader.pages:
        text = page.extract_text() or ""
        size += len(text)
        if size > MAX_CHARS:
            raise _DocumentError("PDF 正文超过 80,000 字符，请分段上传。")
        pages.append(text)
    return "\n".join(pages)


def parse_document(filename: str, data: bytes) -> str:
    """Return text in reading order. Line numbers refer to this cleaned text."""
    if not data:
        raise _DocumentError("文件为空，请选择有内容的文档。")
    if len(data) > MAX_BYTES:
        raise _DocumentError("每份文档最大为 8 MiB，请压缩或分段上传。")
    suffix = Path(filename).suffix.lower()
    parser = {".txt": _plain, ".md": _plain, ".docx": _docx, ".pdf": _pdf}.get(suffix)
    if parser is None:
        raise _DocumentError("仅支持 DOCX、PDF、TXT 和 MD 格式。")
    try:
        raw = parser(data)
    except _DocumentError:
        raise
    except UnicodeDecodeError as exc:
        raise _DocumentError("文本编码无法识别，请另存为 UTF-8 后上传。") from exc
    except Exception as exc:
        # ZIP, XML and PDF readers raise different errors on damaged documents.
        raise _DocumentError("文档解析失败，请检查格式和文件完整性，或另存为 TXT。") from exc
    if "\x00" in raw:
        raise _DocumentError("文档含二进制内容，请转换为可读文本。")
    text = "\n".join(line.strip() for line in raw.splitlines() if line.strip())
    if not text:
        raise _DocumentError("未提取到正文。扫描件或纯图片文档请先进行 OCR 文字识别。")
    if len(text) > MAX_CHARS:
        raise _DocumentError("正文超过 80,000 字符，请分段上传。")
    return text
