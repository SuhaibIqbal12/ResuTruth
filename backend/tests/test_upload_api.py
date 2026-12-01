import pytest
from starlette.datastructures import UploadFile
from app.pdf_parser import MAX_FILE_BYTES
from app.uploads import MAX_REQUEST_BYTES


def test_full_upload_options_and_response(client, make_pdf):
    response = client.post(
        "/api/resumes/analyze",
        files={
            "file": (
                "resume.pdf",
                make_pdf(
                    [
                        [
                            "EDUCATION",
                            "Expected graduation: May 2027",
                            "PROJECTS",
                            "API",
                            "- Built 12 APIs.",
                        ]
                    ]
                ),
                "application/pdf",
            )
        },
        data={
            "target_role": "Backend Engineer",
            "experience_level": "Student / Fresher",
            "roast_mode": "Nuclear 💀",
            "job_description": "Python required",
        },
        headers={"Origin": "http://localhost:3001"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "Extraction successful"
    assert body["ai_enabled"] is False
    assert body["options"]["roast_mode"] == "Nuclear 💀"
    assert body["analysis"]["metrics"]["quantified_bullet_count"] == 1
    assert body["character_count"] == len(body["document"]["full_text"])
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["access-control-allow-origin"] == "http://localhost:3001"


def test_invalid_file_error_envelope(client):
    response = client.post(
        "/api/resumes/analyze",
        files={"file": ("fake.pdf", b"not a pdf", "application/pdf")},
    )
    assert response.status_code == 415
    assert response.json()["error"]["code"] == "NOT_A_PDF"


def test_file_size_enforced_server_side(client):
    response = client.post(
        "/api/resumes/analyze",
        files={
            "file": ("resume.pdf", b"%PDF-" + b"a" * MAX_FILE_BYTES, "application/pdf")
        },
    )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "FILE_TOO_LARGE"


def test_raw_body_limit_including_chunked_without_content_length(client):
    def chunks():
        for _ in range(12):
            yield b"a" * (1024 * 1024)

    response = client.post(
        "/api/resumes/analyze",
        content=chunks(),
        headers={"Content-Type": "multipart/form-data; boundary=test"},
    )
    assert response.status_code == 413


def test_content_length_rejected_before_read(client):
    response = client.post(
        "/api/resumes/analyze",
        content=b"",
        headers={
            "Content-Type": "multipart/form-data; boundary=test",
            "Content-Length": str(MAX_REQUEST_BYTES + 1),
        },
    )
    assert response.status_code == 413


def test_missing_file_invalid_form_and_options(client, make_pdf):
    assert client.post("/api/resumes/analyze", json={}).status_code == 415
    response = client.post(
        "/api/resumes/analyze", files={"other": ("x.pdf", b"%PDF-", "application/pdf")}
    )
    assert response.status_code == 422
    response = client.post(
        "/api/resumes/analyze",
        files={"file": ("resume.pdf", make_pdf([["Hello"]]), "application/pdf")},
        data={"roast_mode": "Unsupported"},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_OPTIONS"


def test_temp_upload_closed_on_success_and_validation_error(
    client, make_pdf, monkeypatch
):
    closed = []
    original = UploadFile.close

    async def tracking_close(self):
        await original(self)
        closed.append(self.file.closed)

    monkeypatch.setattr(UploadFile, "close", tracking_close)
    pdf = make_pdf([["Hello"]])
    for mode in ("Brutal", "invalid"):
        client.post(
            "/api/resumes/analyze",
            files={"file": ("resume.pdf", pdf, "application/pdf")},
            data={"roast_mode": mode},
        )
    assert closed == [True, True]


def test_malformed_multipart(client):
    response = client.post(
        "/api/resumes/analyze",
        content=b"junk",
        headers={"Content-Type": "multipart/form-data"},
    )
    assert response.status_code == 400
    assert "error" in response.json()


def test_duplicate_fields_and_multiple_files(client, make_pdf):
    pdf = make_pdf([["Hello"]])
    response = client.post(
        "/api/resumes/analyze",
        files=[
            ("file", ("a.pdf", pdf, "application/pdf")),
            ("file", ("b.pdf", pdf, "application/pdf")),
        ],
    )
    assert response.status_code == 400
    response = client.post(
        "/api/resumes/analyze",
        files=[
            ("file", ("a.pdf", pdf, "application/pdf")),
            ("roast_mode", (None, "Brutal")),
            ("roast_mode", (None, "Constructive")),
        ],
    )
    assert response.status_code == 422


def test_oversize_job_description_rejected(client, make_pdf):
    response = client.post(
        "/api/resumes/analyze",
        files={"file": ("a.pdf", make_pdf([["Hello"]]), "application/pdf")},
        data={"job_description": "a" * 20001},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_OPTIONS"


def test_health_preserved(client):
    assert client.get("/health").json() == {"status": "ok", "service": "ResuTruth"}
