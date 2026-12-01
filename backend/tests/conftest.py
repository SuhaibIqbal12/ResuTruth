import os

os.environ["RAZORPAY_ENABLED"] = "false"
import pymupdf
import pytest
import textwrap
from fastapi.testclient import TestClient
from app.main import app
from app.ai.providers import get_ai_provider
from app.auth import get_current_user
from app.billing.service import get_razorpay_provider
from app.errors import ApplicationError


@pytest.fixture
def make_pdf():
    def build(pages: list[list[str]], *, encrypted=False, rotation=0):
        with pymupdf.open() as pdf:
            for lines in pages:
                page = pdf.new_page(width=595, height=842)
                y = 40
                for line in lines:
                    if len(line) > 90:
                        line = textwrap.fill(line, width=85, subsequent_indent="  ")
                    # Use one separate logical text block per test item.
                    page.insert_text((40, y), line, fontsize=10)
                    y += max(26, 13 * len(line.splitlines()) + 15)
                if rotation:
                    page.set_rotation(rotation)
            if encrypted:
                return pdf.tobytes(
                    encryption=pymupdf.PDF_ENCRYPT_AES_256,
                    user_pw="secret",
                    owner_pw="owner",
                )
            return pdf.tobytes()

    return build


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr("app.main.public_billing_config", lambda: {"enabled": False})

    async def no_external_retention():
        return

    monkeypatch.setattr("app.main.retention_loop", no_external_retention)

    # Never contact a live provider, even if the developer has an API key in .env.
    def block_live_billing():
        raise ApplicationError(
            "TEST_BILLING_DISABLED",
            "Live billing calls are disabled in automated tests.",
            503,
        )

    app.app.dependency_overrides[get_razorpay_provider] = block_live_billing
    app.app.dependency_overrides[get_current_user] = lambda: None
    app.app.dependency_overrides[get_ai_provider] = lambda: None
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.app.dependency_overrides.clear()
