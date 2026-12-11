import os
import sys
import unittest
from decimal import Decimal
from http.cookies import SimpleCookie
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType
from unittest.mock import Mock, patch

from cryptography.fernet import Fernet
from docx import Document
from fastapi import HTTPException, Request, Response, UploadFile
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
import pymupdf

llm_service = ModuleType("backend.services.llm_service")
llm_service.llm = Mock()

# Use synthetic configuration regardless of developer machine settings.
sys.modules[llm_service.__name__] = llm_service
with patch.dict(os.environ, {
    "HR_AUTH_PROVIDER": "local",
    "RESUME_STORAGE": "local",
    "SESSION_ENCRYPTION_KEY": Fernet.generate_key().decode(),
    "SESSION_COOKIE_NAME": "test_resume_session",
    "SESSION_COOKIE_SECURE": "false",
    "CSRF_TRUSTED_ORIGINS": "http://localhost:5173",
    "FRONTEND_URL": "http://localhost:5173",
}):
    from backend import main
    from backend.dependencies import auth as auth_dependency
    from backend.routers import auth, public
del sys.modules[llm_service.__name__]

from backend.schemas.application_schema import (
    PublicApplicationCreateRequest,
    PublicConfirmUploadRequest,
    PublicUploadUrlRequest,
)
from backend.schemas.resume_schema import ResumeInformation
from backend.services import storage_service


def resume_document():
    document = Document()
    document.add_paragraph("Example Candidate, candidate@example.test, Python developer")
    output = BytesIO()
    document.save(output)
    return output.getvalue()


class LocalWorkflowsTest(unittest.TestCase):
    def setUp(self):
        directory = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(storage_service, "LOCAL_UPLOAD_ROOT", directory))
        self.enterContext(patch.object(storage_service, "LOCAL_APPLICATION_STORAGE_ROOT", directory / "applications"))
        self.enterContext(patch.dict(os.environ, {
            "LOCAL_HR_PASSWORD": "test-password",
            "UPLOAD_TOKEN_SECRET": "test-upload-secret",
            "S3_RESUME_BUCKET": "must-never-be-accessed",
            "RESUME_STORAGE": "local",
        }))
        self.enterContext(patch.object(storage_service, "_get_s3_client", side_effect=AssertionError("AWS access")))
        self.assertFalse(storage_service.is_s3_enabled())

    def assert_http_status(self, status_code, handler, *args, **kwargs):
        with self.assertRaises(HTTPException) as error:
            handler(*args, **kwargs)
        self.assertEqual(error.exception.status_code, status_code)

    def test_candidate_details_serialize_legacy_non_finite_experience(self):
        db = self.enterContext(patch("backend.repositories.resume_repository.get_db_connection"))
        cursor = db.return_value.cursor.return_value
        row = [
            1, 2, "JOB-1", "resume.pdf", None, "Example Candidate", None, None,
            Decimal("NaN"), [], [{"score": float("nan")}], [], "COMPLETED", "PENDING", None, None,
            None, None, "Developer", "", [], [], Decimal("Infinity"),
        ]
        cursor.fetchone.return_value = row
        details = main.get_application(1)
        self.assertIsNone(details["experience_years"])
        self.assertIsNone(details["job_minimum_experience"])
        self.assertEqual(details["education"], [{"score": None}])
        JSONResponse(jsonable_encoder(details))

        row[8] = Decimal("2.5")
        row[22] = Decimal("1.0")
        details = main.get_application(1)
        self.assertEqual(details["experience_years"], 2.5)
        self.assertEqual(details["job_minimum_experience"], 1.0)

    def test_candidate_search_serializes_missing_experience_and_skips_invalid_distances(self):
        search_db = self.enterContext(patch("backend.services.candidate_search.get_db_connection"))
        search_db.return_value.cursor.return_value.fetchone.return_value = (
            "Developer", "Python developer", ["Python"], [], Decimal("NaN"),
        )
        vector_db = self.enterContext(patch("backend.services.semantic_search.get_db_connection"))
        cursor = vector_db.return_value.cursor.return_value
        row = [
            1, 2, "Example Candidate", None, None, Decimal("NaN"), ["Python"],
            [], [{"scores": [float("nan"), Decimal("Infinity"), 0.5]}],
            "PENDING", 0, "Python developer", 0.1,
        ]
        cursor.fetchall.return_value = [row, [*row[:10], 1, "Invalid vector", float("nan")]]
        self.enterContext(patch("backend.services.semantic_search.generate_embeddings", side_effect=embeddings))
        self.enterContext(patch("backend.services.semantic_search.register_vector"))

        result = main.search_candidates(main.CandidateSearchRequest(job_id="JOB-1"))
        self.assertEqual(result["total_candidates_found"], 1)
        self.assertEqual(result["total_chunks_matched"], 1)
        candidate = result["candidates"][0]
        self.assertIsNone(candidate["candidate_experience_years"])
        self.assertIsNone(candidate["final_score"])
        self.assertEqual(candidate["semantic_score"], 90.0)
        self.assertEqual(candidate["projects"], [{"scores": [None, None, 0.5]}])
        JSONResponse(jsonable_encoder(result))

    def test_local_hr_session_enforces_authentication_and_csrf(self):
        request = api_request(origin="http://localhost:8000")
        save_session = self.enterContext(patch.object(auth, "create_session"))
        self.assert_http_status(403, auth.local_login, api_request(), "test-password")
        self.assert_http_status(401, auth.local_login, request, "wrong-password")
        self.assert_http_status(404, auth.auth_callback, code="test", state="test")
        self.assert_http_status(401, auth_dependency.get_current_user, None)

        response = auth.local_login(request, "test-password")
        self.assertEqual(response.status_code, 303)
        self.assertIn("HttpOnly", response.headers["set-cookie"])
        saved = save_session.call_args.kwargs
        session = {
            "user_sub": saved["user_sub"],
            "token_data_encrypted": saved["encrypted_token_data"],
        }
        cookie = SimpleCookie(response.headers["set-cookie"])
        session_id = cookie[auth.SESSION_COOKIE_NAME].value
        self.enterContext(patch.object(auth_dependency, "get_session", return_value=session))
        self.enterContext(patch.object(auth_dependency, "update_last_seen"))
        self.enterContext(patch.object(auth, "get_session", return_value=session))
        delete = self.enterContext(patch.object(auth, "delete_session"))
        user = auth_dependency.get_current_user(session_id)
        self.assertEqual(user["session_id_hash"], saved["session_id_hash"])

        frontend_origin = "http://localhost:5173"
        self.assert_http_status(403, auth_dependency.verify_csrf_token, api_request(origin=frontend_origin), user)
        csrf = auth.get_csrf_token(user)["csrf_token"]
        authorized_user = auth_dependency.verify_csrf_token(api_request(origin=frontend_origin, csrf=csrf), user)
        auth.logout(Response(), authorized_user)
        delete.assert_called_once_with(saved["session_id_hash"])

    def test_hr_bulk_upload_preserves_file_for_download(self):
        docx = resume_document()
        with pymupdf.open() as document:
            document.new_page().insert_text((72, 72), "Second Candidate, Python developer")
            pdf = document.tobytes()
        failed = self.enterContext(patch.object(main, "mark_application_failed"))
        db = self.enterContext(patch.object(main, "get_db_connection"))
        db.return_value.cursor.return_value.fetchone.return_value = ("JOB-1",)
        self.enterContext(patch.object(main, "create_candidate_and_application", side_effect=[
            {"application_id": 1, "candidate_id": 2}, {"application_id": 2, "candidate_id": 3},
        ]))
        extract = self.enterContext(patch.object(main, "extract_resume_information", side_effect=[
            ResumeInformation(candidate_name="Example Candidate", email="candidate@example.test"),
            ResumeInformation(candidate_name="Second Candidate", email="second@example.test"),
        ]))
        self.enterContext(patch("backend.services.resume_processor.generate_embeddings", side_effect=embeddings))
        save = self.enterContext(patch.object(main, "save_application_and_chunks", autospec=True, return_value={"chunks_saved": 1}))

        files = [
            UploadFile(BytesIO(b"invalid"), filename="invalid.txt"),
            UploadFile(BytesIO(docx), filename="resume.docx"),
            UploadFile(BytesIO(pdf), filename="resume.pdf"),
        ]
        result = main.upload_resumes("JOB-1", files)
        self.assertEqual((result["successful"], result["failed"]), (2, 1))
        self.assertEqual(extract.call_count, 2)
        failed.assert_not_called()
        for index, (args, payload) in enumerate(zip(save.call_args_list, (docx, pdf)), start=1):
            chunk = args.kwargs["chunks"][0]
            self.assertEqual(chunk["application_id"], index)
            self.assertEqual(len(chunk["embedding"]), 384)
            with patch.object(main, "get_application_by_id", return_value={
                "s3_key": args.kwargs["object_key"], "resume_filename": "resume",
            }):
                download = main.download_application_resume(index)
                self.assertEqual(Path(download.path).read_bytes(), payload)

    def test_public_upload_is_bound_to_ticket_and_cannot_overwrite(self):
        state = {"job_id": "JOB-1", "processing_status": "PENDING_UPLOAD"}
        self.enterContext(patch.object(public, "create_candidate_and_application", return_value={
            "application_id": 1, **state,
        }))
        self.enterContext(patch.object(public, "get_application_upload_state", return_value=state))
        self.enterContext(patch.object(public, "extract_resume_information", return_value=ResumeInformation()))
        self.enterContext(patch("backend.services.resume_processor.generate_embeddings", side_effect=embeddings))

        def claim(**kwargs):
            self.assertTrue(kwargs["start_processing"])
            state["processing_status"] = "PROCESSING"
            return state

        def complete(**kwargs):
            self.assertEqual(kwargs["chunks"][0]["application_id"], 1)
            state["processing_status"] = "COMPLETED"
            return state

        self.enterContext(patch.object(public, "mark_application_uploaded", autospec=True, side_effect=claim))
        self.enterContext(patch.object(public, "save_application_and_chunks", side_effect=complete))
        created = public.create_public_application(PublicApplicationCreateRequest(
            job_id="JOB-1", candidate_name="Example Candidate", email="candidate@example.test",
        ))
        self.assertNotIn("email", created)
        parameters = PublicUploadUrlRequest(upload_token=created["upload_token"], filename="resume.docx")
        self.assert_http_status(403, public.request_public_upload_url, 2, parameters, api_request())
        ticket = public.request_public_upload_url(1, parameters, api_request())

        def upload(content):
            coroutine = public.upload_resume_to_local_fallback(
                1, api_request(body=content), ticket["upload_ticket"],
            )
            # The in-memory ASGI receive function returns immediately.
            try:
                coroutine.send(None)
            except StopIteration as result:
                return result.value
            finally:
                coroutine.close()
            self.fail("The in-memory upload unexpectedly waited for I/O")

        self.assert_http_status(413, upload, b"x" * (5 * 1024 * 1024 + 1))
        self.assertEqual(upload(resume_document())["status"], "uploaded")
        self.assert_http_status(409, upload, b"overwrite")
        confirm = PublicConfirmUploadRequest(
            **parameters.model_dump(exclude={"content_type"}),
            upload_ticket=ticket["upload_ticket"], object_key=ticket["object_key"],
        )
        self.assert_http_status(
            400, public.confirm_public_upload, 1, confirm.model_copy(update={"filename": "different.docx"}),
        )
        self.assertEqual(public.confirm_public_upload(1, confirm)["processing_status"], "COMPLETED")
        self.assert_http_status(409, public.confirm_public_upload, 1, confirm)


def api_request(origin=None, csrf=None, body=b""):
    headers = [(b"host", b"localhost:8000")]
    if origin:
        headers.append((b"origin", origin.encode()))
    if csrf:
        headers.append((b"x-csrf-token", csrf.encode()))

    async def receive():
        return {"type": "http.request", "body": body}

    return Request({
        "type": "http", "scheme": "http", "path": "/", "headers": headers,
        "server": ("localhost", 8000), "client": ("127.0.0.1", 5000),
    }, receive)


def embeddings(texts):
    import numpy as np
    return np.full((len(texts), 384), 1 / 384**0.5)


if __name__ == "__main__":
    unittest.main()
