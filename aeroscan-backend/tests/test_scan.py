"""Offline API regressions. The fixture reserves mrz_data without recording raw lines."""
import asyncio
import io
import json
import os
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import httpx
from google.genai.errors import ClientError
from PIL import Image

with patch("dotenv.load_dotenv"):
    from app.main import app

from app.documents.registry import resolve
from app.evidence import Evidence, Status
from app.graph import workflow
from app.graph.state import ScanInput
from app.schemas.api_models import ScanResponse
from app.schemas.response_adapter import to_response
from app.graph.nodes.supervisor_node import assess_risk
from app.services import ocr_service
from app.services.ela_services import ELAAnalysisError, analyze_tampering
from app.services.face_service import FaceMatchResult, FaceServiceError, compare_faces

FIXTURE = json.loads(Path(__file__).with_name("complete_scan.json").read_text())
PRINTED = {**FIXTURE["response"]["viz_data"], "nationality": None, "personal_number": None}
BIOMETRICS = "app.graph.nodes.biometrics_node."
FORENSICS = "app.graph.nodes.forensics_node."
FILES = {
    "file": ("synthetic.png", b"document stub", "image/png"),
    "selfie": ("selfie.jpg", b"selfie stub", "image/jpeg"),
}


def passport(dob="000101"):
    def check(data):
        alphabet = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        return str(sum((0 if c == "<" else alphabet.index(c)) * (7, 3, 1)[i % 3]
                       for i, c in enumerate(data)) % 10)

    number, expiry = "TEST00001", "351231"
    doc, birth, end = (value + check(value) for value in (number, dob, expiry))
    optional = "<" * 15
    return {
        "viz_first_name": "EXAMPLE", "viz_last_name": "SYNTHETIC",
        "viz_document_number": number, "viz_dob": dob, "viz_expiry": expiry, "viz_sex": "X",
        "mrz_line1": "P<ZZZSYNTHETIC<<EXAMPLE".ljust(44, "<"),
        "mrz_line2": doc + "ZZZ" + birth + "X" + end + optional + check(doc + birth + end + optional),
    }


class ScanTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.enterContext(patch.dict(os.environ, {"LANGSMITH_TRACING": "false", "LANGCHAIN_TRACING_V2": "false"}))
        self.client = await self.enterAsyncContext(httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ))
        self.data = passport()
        client = self.enterContext(patch("app.services.ocr_service._get_client"))
        self.ocr = AsyncMock(return_value=SimpleNamespace(parsed=self.data))
        client.return_value.aio.models.generate_content = self.ocr
        self.face = self.enterContext(patch(BIOMETRICS + "compare_faces"))
        self.face.return_value = FaceMatchResult(90, True, 0.8, [10, 20, 30, 40])
        self.bbox = self.enterContext(patch(BIOMETRICS + "detect_primary_face_bbox"))
        self.bbox.return_value = [1, 2, 3, 4]
        self.ela = self.enterContext(patch(FORENSICS + "analyze_tampering"))
        self.ela.return_value = {"tampering_score": 10, "heatmap_base64": "mock", "tampering_flags": []}

    async def scan(self):
        response = await self.client.post(FIXTURE["route"], files=FILES, data=FIXTURE["request"])
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertIsNone(result["mrz_data"])
        self.assertFalse({"image_bytes", "selfie_image_bytes"} & result.keys())
        self.assertNotIn("private details", response.text)
        trace = result["node_trace"]
        self.assertEqual(trace[0], "extraction_node")
        self.assertCountEqual(trace[1:-1], ["validation_node", "forensics_node"])
        self.assertEqual(trace[-1], "supervisor_node")
        return result

    def assert_incomplete(self, result):
        self.assertIsNone(result["risk_score"])
        self.assertIsNone(result["risk_level"])
        self.assertEqual(result["final_decision"], "MANUAL_REVIEW")
        self.assertTrue(result["risk_brief"])

    async def test_complete_baseline(self):
        result = await self.scan()
        self.ocr.assert_awaited_once()
        config = self.ocr.await_args.kwargs["config"]
        self.assertTrue(config.automatic_function_calling.disable)
        self.assertEqual(result.pop("field_cross_check_results"), {
            "document_number": True, "dob": True, "expiry": True, "sex": True
        })
        # The order of concurrent contributions is immaterial.
        result["node_trace"] = FIXTURE["response"]["node_trace"]
        review = result.pop("passport_validation")
        self.assertEqual(review["comparison_status"], "INCONCLUSIVE")  # Printed nationality absent.
        self.assertEqual(result, {**FIXTURE["response"], "viz_data": PRINTED})
        self.ela.assert_awaited_once_with(FILES["file"][1], face_bbox=[10, 20, 30, 40])

    async def test_blank_printed_fields(self):
        self.data.update(viz_document_number="", viz_dob="  ", viz_expiry=None)
        del self.data["viz_sex"]
        result = await self.scan()
        self.assert_incomplete(result)
        self.assertEqual(list(result["field_cross_check_results"].values()), [None] * 4)
        self.assertIsNone(result["field_cross_check_passed"])
        self.assertEqual(result["cross_check_mismatches"], [])
        self.assertTrue(result["mrz_checksum_valid"])

    async def test_mismatch_with_missing_field(self):
        self.data.update(viz_document_number="other", viz_dob=" ")
        result = await self.scan()
        self.assert_incomplete(result)
        self.assertIs(result["field_cross_check_passed"], False)
        self.assertEqual(result["cross_check_mismatches"], ["MISMATCH: document_number"])
        self.assertEqual(result["field_cross_check_results"], {
            "document_number": False, "dob": None, "expiry": True, "sex": True
        })

    async def test_normalization_names_and_missing_mrz_sex(self):
        self.data.update(viz_document_number="test- 00001", viz_last_name="OTHER")
        self.assertTrue((await self.scan())["field_cross_check_passed"])
        line = self.data["mrz_line2"]
        self.data["mrz_line2"] = line[:20] + "<" + line[21:]
        result = await self.scan()
        self.assert_incomplete(result)
        self.assertIsNone(result["field_cross_check_results"]["sex"])

    async def test_ocr_formatting_is_ignored_for_decoding_and_checksums(self):
        first, second = self.data["mrz_line1"], self.data["mrz_line2"]
        self.data["mrz_line1"] = " " + first.lower() + "\r\n"
        self.data["mrz_line2"] = second[:10].lower() + " \t" + second[10:]
        result = await self.scan()
        self.assertEqual(result["mrz_decoded"], FIXTURE["response"]["mrz_decoded"])
        self.assertTrue(result["mrz_checksum_valid"])
        self.assertTrue(result["field_cross_check_passed"])
        self.assertEqual(result["errors"], [])

    async def test_unknown_birth_date_uses_fillers_only_for_checksums(self):
        self.data.update(passport(dob="0001<<"), viz_dob="000101")
        result = await self.scan()
        self.assert_incomplete(result)
        self.assertTrue(result["mrz_checksum_valid"])
        self.assertIsNone(result["field_cross_check_results"]["dob"])
        self.assertTrue(result["field_cross_check_results"]["document_number"])
        self.assertEqual(result["cross_check_mismatches"], [])

    async def test_structure_errors_report_location_without_document_values(self):
        for key, position, replacement, message in [
            ("mrz_line1", -1, "", "43 characters on MRZ line 1"),
            ("mrz_line2", 9, "O", "MRZ line 2 has an unexpected character in the document number check digit"),
            ("mrz_line2", 14, " ", "43 characters on MRZ line 2"),
            ("mrz_line2", 30, "<<", "45 characters on MRZ line 2"),
        ]:
            with self.subTest(position=position):
                self.data.update(passport())
                chars = list(self.data[key])
                chars[position] = replacement
                self.data[key] = "".join(chars)
                result = await self.scan()
                self.assert_incomplete(result)
                self.assertIsNone(result["mrz_checksum_valid"])
                self.assertIn(message, result["errors"][0])
                self.assertNotIn(self.data["viz_document_number"], result["errors"][0])
                self.assertNotIn(self.data["viz_last_name"], result["errors"][0])

    async def test_missing_or_malformed_mrz_skips_checksums(self):
        for key, index, replacement in [
            ("mrz_line1", 0, None), ("mrz_line2", 1, ""), ("mrz_line1", 0, "V"),
            ("mrz_line1", 6, "?"), ("mrz_line2", 9, "A"), ("mrz_line2", 14, "Q"),
            ("mrz_line2", 20, "!"), ("mrz_line2", 43, "<")
        ]:
            with self.subTest(key=key, index=index):
                self.data.update(passport())
                line = self.data[key]
                self.data[key] = None if replacement is None else line[:index] + replacement + line[index+1:]
                with patch("app.documents.passport.handler.validate_mrz_checksums") as checksum:
                    result = await self.scan()
                    checksum.assert_not_called()
                self.assert_incomplete(result)
                self.assertEqual(result["viz_data"], PRINTED)
                for field in ("mrz_checksum_valid", "mrz_checksum_results", "field_cross_check_passed"):
                    self.assertIsNone(result[field])
                self.assertIn("MRZ_UNAVAILABLE" if replacement is None else "MRZ_MALFORMED", result["flags"])

    async def test_incorrect_digit_is_measured_failure(self):
        line = self.data["mrz_line2"]
        self.data["mrz_line2"] = line[:-1] + str((int(line[-1]) + 1) % 10)
        result = await self.scan()
        self.assertIs(result["mrz_checksum_valid"], False)
        self.assertIs(result["mrz_checksum_results"]["composite"], False)
        self.assertEqual(result["flags"], ["MRZ_COMPOSITE_CHECKSUM_INVALID"])
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["risk_score"], 23)
        self.assertEqual(result["risk_level"], "MEDIUM")

    async def test_rejected_key_reports_configuration_error_and_preserves_forensics(self):
        self.ocr.side_effect = ClientError(400, {
            "error": {"message": "private details", "details": [{"reason": "API_KEY_INVALID"}]}
        })
        with self.assertLogs("app", level="WARNING") as logs:
            result = await self.scan()
        self.assert_incomplete(result)
        self.assertNotIn("private details", str(logs.output))
        self.assertEqual(len(result["errors"]), 1)
        self.assertIn("Gemini API key", result["errors"][0])
        self.assertIn("EXTRACTION_FAILED", result["flags"])
        self.assertIn("MRZ_UNAVAILABLE", result["flags"])
        self.assertIsNone(result["viz_data"])
        self.assertTrue(result["face_match_verified"])
        self.assertEqual(result["tampering_score"], 10)

    async def test_unrelated_provider_error_does_not_blame_key(self):
        self.ocr.side_effect = ClientError(400, {"error": {"message": "private details"}})
        with self.assertLogs("app", level="WARNING"):
            result = await self.scan()
        self.assertEqual(result["errors"], ["Document extraction unavailable."])

    async def test_ocr_deadline_cancels_pending_call(self):
        cancelled = asyncio.Event()

        async def slow_response(**kwargs):
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.set()

        self.ocr.side_effect = slow_response
        with patch.object(ocr_service, "REQUEST_TIMEOUT_SECONDS", 0.05), self.assertLogs("app"):
            result = await self.scan()
        self.assertTrue(cancelled.is_set())
        self.ocr.assert_awaited_once()
        self.assert_incomplete(result)
        self.assertIn("timed out", result["errors"][0])
        self.assertTrue(result["face_match_verified"])
        self.assertEqual(result["tampering_score"], 10)

    async def test_service_outages_individually_and_combined(self):
        for failed in ({"ocr"}, {"face"}, {"ela"}, {"ocr", "face", "ela"}):
            with self.subTest(failed=failed):
                self.ocr.side_effect = TimeoutError("private details") if "ocr" in failed else None
                self.face.side_effect = FaceServiceError("private details") if "face" in failed else None
                self.ela.side_effect = ELAAnalysisError("private details") if "ela" in failed else None
                with self.assertLogs("app", level="WARNING") as logs:
                    result = await self.scan()
                self.assertNotIn("private details", str(logs.output))
                self.assertNotIn("synthetic.png", str(logs.output))
                self.assert_incomplete(result)
                self.assertIs(result["mrz_checksum_valid"], None if "ocr" in failed else True)
                self.assertIs(result["face_match_verified"], None if "face" in failed else True)
                self.assertEqual(result["face_match_score"], None if "face" in failed else 90)
                self.assertEqual(result["face_match_similarity"], None if "face" in failed else 0.8)
                self.assertNotIn("FACE_MATCH_FAILED", result["flags"])
                self.assertEqual(result["tampering_score"], None if "ela" in failed else 10)
                self.assertEqual(result["ela_heatmap_base64"], None if "ela" in failed else "mock")
                if "face" in failed:
                    self.ela.assert_awaited_with(FILES["file"][1], face_bbox=[1, 2, 3, 4])
                if "ocr" in failed:
                    self.assertIn("timed out", " ".join(result["errors"]))

    async def test_both_branch_orders_and_state_isolation(self):
        validate, examine = workflow.validation_node, workflow.biometrics_node
        for first in ("validation", "biometrics"):
            finished = asyncio.Event()
            order = []

            async def validation(state):
                if first != "validation":
                    await asyncio.wait_for(finished.wait(), 5)
                update = validate(state)
                order.append("validation")
                finished.set()
                return update

            async def biometrics(state):
                if first != "biometrics":
                    await asyncio.wait_for(finished.wait(), 5)
                update = await examine(state)
                order.append("biometrics")
                finished.set()
                return update

            with patch.object(workflow, "validation_node", validation), patch.object(workflow, "biometrics_node", biometrics):
                graph = workflow.build_scan_graph()
            with patch("app.api.scan_router.scan_graph", graph):
                self.data["viz_expiry"] = "991231"
                self.face.return_value = FaceMatchResult(50, False, 0, [1, 2, 3, 4])
                result = await self.scan()
                self.assertEqual(order[0], first)
                self.assertCountEqual(result["flags"], ["MISMATCH: expiry", "FACE_MATCH_FAILED"])
                self.assertEqual(result["risk_score"], 73)
                self.assertEqual(result["tampering_score"], 10)
                self.data.update(passport())
                self.face.return_value = FaceMatchResult(90, True, 0.8, [1, 2, 3, 4])
                self.assertEqual((await self.scan())["flags"], [])

    async def test_unusable_images_and_model_failure(self):
        # Real decoders with synthetic pixels. No model downloads or inference.
        image = io.BytesIO()
        Image.new("RGB", (8, 8)).save(image, format="PNG")
        with self.assertRaises(ELAAnalysisError):
            await analyze_tampering(image.getvalue())
        with self.assertRaises(FaceServiceError):
            await compare_faces(b"unreadable", image.getvalue())
        with patch("app.services.face_service._Models.get") as models:
            detector, recognizer = Mock(), Mock()
            models.return_value = (detector, recognizer)
            detector.get_inputs.return_value = [SimpleNamespace(name="image")]
            detector.get_outputs.return_value = [SimpleNamespace(name="detections")]
            detector.run.side_effect = RuntimeError("private details")
            with self.assertRaises(FaceServiceError):
                await compare_faces(image.getvalue(), image.getvalue())
            recognizer.run.assert_not_called()

    async def test_synthetic_image_produces_heatmap(self):
        image = io.BytesIO()
        Image.new("RGB", (64, 64), color="white").save(image, format="PNG")
        result = await analyze_tampering(image.getvalue(), face_bbox=[16, 16, 32, 32])
        self.assertTrue(result["heatmap_base64"].startswith("data:image/png;base64,"))
        self.assertEqual(result["tampering_score"], 0)
        self.assertEqual(result["tampering_flags"], [])

    async def test_missing_portrait_preserves_general_forensics(self):
        self.face.side_effect = FaceServiceError("private details")
        self.bbox.side_effect = FaceServiceError("private details")
        self.ela.return_value["tampering_flags"] = ["PHOTO_SPLICE_CHECK_SKIPPED"]
        with self.assertLogs("app", level="WARNING"):
            result = await self.scan()
        self.assert_incomplete(result)
        self.ela.assert_awaited_once_with(FILES["file"][1], face_bbox=None)
        self.assertIsNone(result["face_match_bbox"])
        self.assertIsNone(result["face_match_verified"])
        self.assertEqual(result["ela_heatmap_base64"], "mock")
        self.assertIn("PHOTO_SPLICE_CHECK_SKIPPED", result["flags"])

    async def test_health_and_upload_rejections(self):
        self.assertEqual((await self.client.get("/health")).json(), {"status": "ok"})
        with patch("app.api.scan_router.scan_graph.ainvoke") as invoke:
            for part in FILES:
                for invalid, expected in [
                    (None, 422), (("empty.png", b"", "image/png"), 400),
                    (("file.txt", b"text", "text/plain"), 415),
                    (("large.jpg", b"x" * (10 * 1024 * 1024 + 1), "image/jpg"), 413),
                ]:
                    files = FILES.copy()
                    if invalid is None:
                        del files[part]
                    else:
                        files[part] = invalid
                    response = await self.client.post(FIXTURE["route"], files=files)
                    self.assertEqual(response.status_code, expected)
            invoke.assert_not_called()

    async def test_unexpected_error_stays_http_500(self):
        self.face.side_effect = RuntimeError("private details")
        with self.assertLogs("app", level="ERROR") as logs:
            response = await self.client.post(FIXTURE["route"], files=FILES)
        self.assertEqual(response.status_code, 500)
        self.assertNotIn("private details", response.text + str(logs.output))

    def test_complete_policy(self):
        for checksum, match, face, tampering, flags, score, tier, decision in [
            (True, True, True, 66.64, [], 19.99, "LOW", "APPROVE"),
            (True, False, True, 0, [], 20, "MEDIUM", "MANUAL_REVIEW"),
            (False, True, True, 99.97, [], 49.99, "MEDIUM", "MANUAL_REVIEW"),
            (True, True, False, 0, [], 50, "HIGH", "MANUAL_REVIEW"),
            (True, True, False, 83.3, [], 74.99, "HIGH", "MANUAL_REVIEW"),
            (False, False, True, 0, ["PHOTO_ELA_MISMATCH"], 80, "CRITICAL", "REJECT"),
            (True, True, False, 83.34, [], 75, "CRITICAL", "REJECT"),
            (False, False, False, 100, ["SUSPICIOUS_PHOTO_SEAM"], 100, "CRITICAL", "REJECT"),
        ]:
            result = assess_risk(
                mrz_checksum_valid=checksum, field_cross_check_passed=match, face_match_verified=face,
                face_match_score=90 if face else 50, tampering_score=tampering, flags=flags,
            )
            self.assertEqual((result["risk_score"], result["risk_level"], result["final_decision"]),
                             (score, tier, decision))


    async def test_dispatch_and_metadata_echo(self):
        handler = resolve(None)
        self.assertIs(handler, resolve(" PaSSport "))
        with patch.object(handler, "extract", wraps=handler.extract) as extract, \
             patch.object(handler, "validate", wraps=handler.validate) as validate:
            for hint in (None, "passport", " PaSSport "):
                data = {} if hint is None else {"document_type": hint}
                response = await self.client.post(FIXTURE["route"], files=FILES, data=data)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["document_type"], hint)
                self.assertEqual(response.json()["risk_score"], 3)
            self.assertEqual(extract.await_count, 3)
            self.assertEqual(validate.call_count, 3)

    async def test_unsupported_type_never_invokes_graph(self):
        with patch("app.api.scan_router.scan_graph.ainvoke") as invoke:
            for hint in ("private details", " ", ""):
                response = await self.client.post(
                    FIXTURE["route"], files=FILES, data={"document_type": hint},
                )
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json(), {"detail": "Unsupported document type."})
            invoke.assert_not_called()
        for service in (self.ocr, self.face, self.bbox, self.ela):
            service.assert_not_awaited()

    def initial(self, image=b"document stub", selfie=b"selfie stub"):
        return {"input": ScanInput("synthetic.png", image, selfie, "passport", None, None)}

    async def test_concurrent_graph_results_and_adapter(self):
        async def compare(image, selfie):
            await asyncio.sleep(0)
            if image == b"other":
                return FaceMatchResult(50, False, 0, [1, 2, 3, 4])
            return self.face.return_value

        self.face.side_effect = compare
        states = await asyncio.gather(*(
            workflow.scan_graph.ainvoke(self.initial(image)) for image in (b"other", b"document stub")
        ))
        self.assertEqual(states[0]["flags"], ["FACE_MATCH_FAILED"])
        self.assertEqual(states[0]["forensics"].anomalies, ())
        self.assertEqual(states[1]["flags"], [])
        self.assertIsNot(states[0]["validation"].fields, states[1]["validation"].fields)
        self.bbox.assert_not_awaited()
        for state in states:
            trace = state["node_trace"]
            self.assertCountEqual(trace, [
                "extraction_node", "validation_node", "biometrics_node", "forensics_node", "supervisor_node",
            ])
            self.assertLess(trace.index("biometrics_node"), trace.index("forensics_node"))
            self.assertEqual(trace[-1], "supervisor_node")
            public = to_response(state)
            self.assertEqual(len(public.model_dump()), 25)
            for private in ("document stub", "selfie stub", "payload", "embedding", "biometrics",
                            self.data["mrz_line1"], self.data["mrz_line2"]):
                self.assertNotIn(private, public.model_dump_json())

    async def test_join_after_expected_failures(self):
        self.ocr.side_effect = TimeoutError()
        self.face.side_effect = FaceServiceError()
        self.ela.side_effect = ELAAnalysisError()
        supervisor = Mock(wraps=workflow.supervisor_node)
        with patch.object(workflow, "supervisor_node", supervisor):
            graph = workflow.build_scan_graph()
        with self.assertLogs("app", level="WARNING"):
            state = await graph.ainvoke(self.initial())
        supervisor.assert_called_once()
        joined = supervisor.call_args.args[0]
        self.assertEqual(joined["document"].status, "error")
        self.assertEqual(joined["validation"].checksum.status, Status.NOT_RUN)
        self.assertEqual(joined["biometrics"].match.status, Status.ERROR)
        self.assertEqual(joined["forensics"].ela.status, Status.ERROR)
        self.assertIsNone(joined["forensics"].ela.measurement)
        self.assertCountEqual(state["flags"], [
            "EXTRACTION_FAILED", "MRZ_UNAVAILABLE", "FACE_MATCH_ERROR", "ELA_ANALYSIS_ERROR",
        ])
        self.assert_incomplete(state["assessment"])
        self.bbox.assert_awaited_once_with(b"document stub")
        self.ela.assert_awaited_once_with(b"document stub", face_bbox=[1, 2, 3, 4])

    async def test_evidence_mapping_and_skipped_face(self):
        for status in Status:
            check = Evidence("test", "validation", status, "fixture", "SYNTHETIC")
            self.assertIs(check.outcome, {Status.PASS: True, Status.FAIL: False}.get(status))
        self.data.update(viz_dob=None, viz_sex="F")
        self.ela.return_value["tampering_flags"] = ["PHOTO_ELA_MISMATCH"]
        state = await workflow.scan_graph.ainvoke(self.initial(selfie=b""))
        self.face.assert_not_awaited()
        self.bbox.assert_awaited_once()
        self.assertEqual(state["biometrics"].match.status, Status.NOT_RUN)
        checks = state["validation"]
        self.assertEqual(checks.fields["dob"].status, Status.INCONCLUSIVE)
        self.assertEqual(checks.fields["sex"].status, Status.FAIL)
        self.assertEqual(checks.comparison.status, Status.FAIL)
        self.assertEqual(checks.checksum.status, Status.PASS)
        image = state["forensics"]
        self.assertEqual(image.ela.measurement, 10)
        self.assertEqual(image.anomalies[0].code, "PHOTO_ELA_MISMATCH")
        self.assertEqual(image.anomalies[0].status, Status.FAIL)
        self.assert_incomplete(state["assessment"])

    def test_frontend_response_keys(self):
        import re

        types = Path(__file__).resolve().parents[2] / "aeroscan-frontend/lib/types.ts"
        interface = types.read_text(encoding="utf8").split("interface ScanApiResponse {")[1].split("}")[0]
        keys = re.findall(r"^  (\w+)\??:", interface, flags=re.MULTILINE)
        self.assertEqual(len(keys), 25)
        self.assertCountEqual(keys, ScanResponse.model_fields)


    async def test_expanded_review_does_not_change_legacy_score(self):
        self.data.update(viz_last_name="Other", viz_first_name="Exámple", viz_nationality="INDIAN",
                         viz_expiry_full="1935-12-31", viz_dob_full="2000-01-01", viz_issue_date="1999-02-01")
        second = self.data["mrz_line2"]
        self.data["mrz_line2"] = second[:10] + "IND" + second[13:]
        result = await self.scan()
        review = result["passport_validation"]
        self.assertEqual(result["viz_data"]["first_name"], "Exámple")
        self.assertEqual(result["mrz_decoded"]["given_names"], "EXAMPLE")
        self.assertEqual(review["fields"]["last_name"]["status"], "MISMATCHED")
        self.assertEqual(review["fields"]["first_name"]["status"], "MATCHED")
        self.assertEqual(review["fields"]["nationality"]["status"], "MATCHED")
        self.assertEqual(review["comparison_status"], "MISMATCHED")
        self.assertEqual(review["fields"]["personal_number"]["status"], "NOT_APPLICABLE")
        self.assertEqual(review["expiration"], "EXPIRED")
        self.assertEqual(review["date_checks"]["issue_after_birth"]["status"], "FAIL")
        self.assertEqual(review["date_checks"]["expiry_after_issue"]["status"], "FAIL")
        self.assertTrue(result["field_cross_check_passed"])
        self.assertEqual(result["risk_score"], 3)
        self.assertNotIn("Other", str(review))
        self.assertNotIn("Exámple", str(review))

    async def test_missing_mrz_preserves_expiration_and_extraction(self):
        self.data.update(mrz_line1=None, viz_expiry_full="1935-12-31", viz_nationality="INDIAN")
        result = await self.scan()
        review = result["passport_validation"]
        self.assert_incomplete(result)
        self.assertEqual(result["viz_data"]["nationality"], "INDIAN")
        self.assertEqual(review["comparison_status"], "NOT_RUN")
        self.assertEqual(review["mrz_structure"]["status"], "INCONCLUSIVE")
        self.assertEqual(review["expiration"], "EXPIRED")
        self.assertEqual({f["status"] for f in review["fields"].values()}, {"NOT_RUN"})

    async def test_ocr_schema_and_unavailable_observations(self):
        self.data.clear()
        result = await self.scan()
        schema = self.ocr.await_args.kwargs["config"].response_schema
        for key in ("viz_nationality", "viz_personal_number", "viz_dob_full", "viz_expiry_full", "viz_issue_date"):
            self.assertIn(key, schema.model_fields)
        self.assertTrue(all(value is None for value in result["viz_data"].values()))
        self.assertEqual(result["passport_validation"]["expiration"], "INCONCLUSIVE")
        self.assert_incomplete(result)
