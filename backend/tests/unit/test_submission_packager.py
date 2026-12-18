import hashlib
import io
import json
import unittest
import zipfile

from app.core.exceptions import PolicyViolationError
from app.modules.submission.packager import (
    DEFAULT_SUBMISSION_CHECKLIST,
    build_submission_zip,
    validate_submission_readiness,
)


class TestSubmissionPackager(unittest.TestCase):
    def test_blocks_unapproved_tender_or_incomplete_checklist(self) -> None:
        complete_list = [dict(item, completed=True) for item in DEFAULT_SUBMISSION_CHECKLIST]
        with self.assertRaises(PolicyViolationError):
            validate_submission_readiness(tender_status="IN_APPROVAL", checklist=complete_list)

        with self.assertRaises(PolicyViolationError):
            validate_submission_readiness(
                tender_status="APPROVED", checklist=DEFAULT_SUBMISSION_CHECKLIST
            )

    def test_builds_deterministic_zip_with_sha256_manifest(self) -> None:
        complete_list = [dict(item, completed=True) for item in DEFAULT_SUBMISSION_CHECKLIST]
        validate_submission_readiness(tender_status="APPROVED", checklist=complete_list)

        zip_bytes, manifest = build_submission_zip(
            tender_code="RFP-2026-001",
            tender_title="Cloud Modernization",
            client_name="Acme Corp",
            version_no=1,
            files={"proposal.docx": b"fake-docx-bytes", "matrix.xlsx": b"fake-xlsx-bytes"},
            approvals_summary=[{"stage": "MANAGEMENT_FINAL", "status": "APPROVED"}],
        )
        self.assertTrue(manifest["auto_submit_disabled"])
        self.assertEqual(len(manifest["artifacts"]), 2)

        with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
            names = set(zf.namelist())
            self.assertEqual(names, {"proposal.docx", "matrix.xlsx", "manifest.json"})
            parsed_manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
            self.assertEqual(
                parsed_manifest["artifacts"][0]["sha256"],
                hashlib.sha256(b"fake-xlsx-bytes").hexdigest(),
            )


if __name__ == "__main__":
    unittest.main()
