"""Small in-memory fixtures. No coursework or user files required."""

from importlib.util import find_spec
from io import BytesIO
import unittest
from zipfile import ZIP_DEFLATED, ZipFile

from documents import parse_document


def docx(body, rels="", preamble=""):
    out = BytesIO()
    xml = f'{preamble}<w:document xmlns:w="urn:word" xmlns:r="urn:rels"><w:body>{body}</w:body></w:document>'
    with ZipFile(out, "w", ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", xml)
        if rels:
            archive.writestr(
                "word/_rels/document.xml.rels", f"<Relationships>{rels}</Relationships>"
            )
    return out.getvalue()


class DocumentTests(unittest.TestCase):
    def test_text(self):
        for ext, encoding in (("TXT", "utf-8-sig"), ("txt", "gb18030"), ("md", "utf-16")):
            with self.subTest(encoding=encoding):
                data = "  甲 \r\n\r\n 乙\r丙  ".encode(encoding)
                self.assertEqual(parse_document("报告." + ext, data), "甲\n乙\n丙")

    def test_limits_and_errors(self):
        self.assertEqual(len(parse_document("x.md", b"a" * 80_000)), 80_000)
        for name, data, message in (
            ("x.txt", b"", "为空"),
            ("x.txt", b"\n  ", "正文"),
            ("x.txt", b"\x00\x00", "二进制"),
            ("x.doc", b"test", "仅支持"),
            ("x.docx", b"not a zip", "解析失败"),
            ("x.pdf", b"broken", "PDF|pypdf"),
            ("x.md", b"a" * 80_001, "80,000"),
            ("x.txt", b"a" * (8 * 1024 * 1024 + 1), "8 MiB"),
        ):
            with self.subTest(name=name, size=len(data)), self.assertRaisesRegex(
                ValueError, message
            ):
                parse_document(name, data)

    def test_word_reading_order_and_deleted_text(self):
        data = docx(
            """
            <w:p><w:r><w:t>参考</w:t></w:r><w:r><w:t>文献</w:t></w:r></w:p>
            <w:tbl><w:tr>
              <w:tc><w:p><w:r><w:t>条数</w:t></w:r></w:p></w:tc>
              <w:tc><w:p><w:r><w:t>至少 5 条</w:t></w:r></w:p></w:tc>
            </w:tr></w:tbl>
            <w:p><w:del><w:r><w:t>删除</w:t></w:r></w:del>
            <w:r><w:t>附录</w:t><w:br/><w:t>内容</w:t></w:r></w:p>"""
        )
        self.assertEqual(parse_document("x.DOCX", data), "参考文献\n条数 | 至少 5 条\n附录\n内容")

    def test_word_hyperlinks_and_fields(self):
        url = "https://github.com/example/course"
        data = docx(
            f"""
            <w:p><w:hyperlink r:id="r3"><w:r><w:t>封面仓库</w:t></w:r></w:hyperlink></w:p>
            <w:p><w:hyperlink r:id="r3"><w:r><w:t>{url}</w:t></w:r></w:hyperlink></w:p>
            <w:p><w:fldSimple w:instr="HYPERLINK &quot;{url}&quot;"><w:r><w:t>仓库</w:t></w:r></w:fldSimple></w:p>
            <w:p><w:r><w:instrText> HYPER</w:instrText></w:r>
                <w:r><w:instrText>LINK "{url}" </w:instrText></w:r><w:r><w:t>附录</w:t></w:r></w:p>
            <w:p><w:hyperlink r:id="r4"><w:r><w:t>本地文件</w:t></w:r></w:hyperlink></w:p>""",
            f'<Relationship Id="r3" Type="urn:r/hyperlink" Target="{url}"/>'
            '<Relationship Id="r4" Type="urn:r/hyperlink" Target="file:///private/example"/>',
        )
        self.assertEqual(
            parse_document("x.docx", data).splitlines(),
            [f"封面仓库 ({url})", url, f"仓库 ({url})", f"附录 ({url})", "本地文件"],
        )

    def test_word_resource_bounds(self):
        with self.assertRaisesRegex(ValueError, "过大"):
            parse_document("x.docx", docx(" " * (4 * 1024 * 1024)))
        with self.assertRaisesRegex(ValueError, "声明"):
            parse_document("x.docx", docx("", preamble='<!DOCTYPE root [<!ENTITY word "test">]>'))

    @unittest.skipUnless(find_spec("pypdf"), "未安装可选依赖 pypdf")
    def test_pdf_text_empty_and_encrypted(self):
        from pypdf import PdfWriter
        from pypdf.generic import NameObject, DictionaryObject, DecodedStreamObject

        writer = PdfWriter()
        page = writer.add_blank_page(width=200, height=200)

        def as_pdf():
            out = BytesIO()
            writer.write(out)
            return out.getvalue()

        with self.assertRaisesRegex(ValueError, "OCR"):
            parse_document("x.pdf", as_pdf())
        font = DictionaryObject(
            {
                NameObject(key): NameObject(value)
                for key, value in [
                    ("/Type", "/Font"),
                    ("/Subtype", "/Type1"),
                    ("/BaseFont", "/Helvetica"),
                ]
            }
        )
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
        )
        stream = DecodedStreamObject()
        stream.set_data(b"BT /F1 12 Tf 12 80 Td (Hello) Tj ET")
        page[NameObject("/Contents")] = stream
        self.assertEqual(parse_document("x.pdf", as_pdf()), "Hello")
        writer.encrypt("demo")
        with self.assertRaisesRegex(ValueError, "加密"):
            parse_document("x.pdf", as_pdf())
