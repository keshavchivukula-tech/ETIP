import io
import unittest
import zipfile

from app.adapters.storage.security_upload import (
    MAX_ZIP_FILES,
    safe_unpack_upload,
    sanitize_filename,
)
from app.core.exceptions import ValidationError


class TestUploadSecurity(unittest.TestCase):
    def test_sanitize_filename_strips_paths(self) -> None:
        self.assertEqual(sanitize_filename("../../evil/My RFP (v1).pdf"), "My_RFP__v1_.pdf")

    def test_valid_pdf_and_txt_accepted(self) -> None:
        pdf_files = safe_unpack_upload("rfp.pdf", b"%PDF-1.7 sample content", max_bytes=1024 * 1024)
        self.assertEqual(len(pdf_files), 1)
        self.assertEqual(pdf_files[0].extension, ".pdf")
        self.assertEqual(len(pdf_files[0].sha256_hash), 64)

        txt_files = safe_unpack_upload(
            "notes.txt", b"Mandatory requirement 1", max_bytes=1024 * 1024
        )
        self.assertEqual(txt_files[0].filename, "notes.txt")

    def test_spoofed_exe_renamed_to_pdf_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            safe_unpack_upload("malware.pdf", b"MZ\x90\x00fake-exe", max_bytes=1024 * 1024)

    def test_oversize_and_empty_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            safe_unpack_upload("empty.txt", b"", max_bytes=1024)
        with self.assertRaises(ValidationError):
            safe_unpack_upload("big.txt", b"A" * 2048, max_bytes=1024)

    def test_safe_zip_unpack_and_zip_slip_blocked(self) -> None:
        good_buf = io.BytesIO()
        with zipfile.ZipFile(good_buf, "w") as zf:
            zf.writestr("section1.txt", b"Tender scope")
            zf.writestr("rfp.pdf", b"%PDF-1.4 ok")
        entries = safe_unpack_upload("bundle.zip", good_buf.getvalue(), max_bytes=1024 * 1024)
        self.assertEqual([e.filename for e in entries], ["section1.txt", "rfp.pdf"])

        slip_buf = io.BytesIO()
        with zipfile.ZipFile(slip_buf, "w") as zf:
            zf.writestr("../../etc/passwd.txt", b"root:x:0:0")
        with self.assertRaises(ValidationError):
            safe_unpack_upload("slip.zip", slip_buf.getvalue(), max_bytes=1024 * 1024)

    def test_zip_file_count_limit_enforced(self) -> None:
        many_buf = io.BytesIO()
        with zipfile.ZipFile(many_buf, "w") as zf:
            for i in range(MAX_ZIP_FILES + 1):
                zf.writestr(f"f{i}.txt", b"ok")
        with self.assertRaises(ValidationError):
            safe_unpack_upload("too_many.zip", many_buf.getvalue(), max_bytes=1024 * 1024)


if __name__ == "__main__":
    unittest.main()
