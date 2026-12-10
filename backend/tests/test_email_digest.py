import logging
from unittest.mock import MagicMock

import pytest

from app.extraction.prompt import EXAMPLE_DNA
from app.services import email_digest as ed
from tests.conftest import make_clip

REPORT = {"id": "r1", "name": "Weekly fitness", "frequency": "weekly", "delivery": {"email": ["a@b.com", "c@d.com"]}}


def payload():
    clip = make_clip("c1", platform="tiktok").model_dump(mode="json")
    clip["caption"] = "Great <b>workout</b>"
    return {
        "generated_at": "2026-01-01T00:00:00+00:00",
        "exec_summary": "SUMMARY-TEXT",
        "top_clips": [{"rank": 1, "clip": clip, "virality_score": 0.91, "dna": dict(EXAMPLE_DNA)}],
        "patterns": [{"pattern": "question hook", "count": 3}],
        "pattern_delta": {"new": [{"pattern": "NEWPAT"}], "dropped": [{"pattern": "DROPPAT"}],
                          "rising": [], "falling": []},
        "errors": [],
    }


@pytest.fixture
def smtp_env(monkeypatch):
    for k, v in dict(SMTP_HOST="smtp.test", SMTP_PORT="2525", SMTP_USER="u", SMTP_PASSWORD="p",
                     SMTP_FROM="from@test.com", SMTP_USE_TLS="true").items():
        monkeypatch.setenv(k, v)


def test_template_has_all_sections():
    html = ed.render_digest(REPORT, payload())
    assert "Executive summary" in html and "SUMMARY-TEXT" in html
    assert 'id="top-clips"' in html and 'href="https://example.com/c1"' in html
    assert "tiktok" in html and "0.91" in html and "1,000" in html
    assert "ContentDNA breakdown" in html and "Hook:" in html and "Pacing:" in html and "Format:" in html
    assert EXAMPLE_DNA["hook"]["text_verbatim"].split()[0] in html
    assert 'id="patterns"' in html and "question hook" in html
    assert "Pattern changes vs last report" in html and "NEWPAT" in html and "DROPPAT" in html
    assert 'style="' in html  # inline CSS
    assert "<b>workout</b>" not in html  # autoescaped


def test_template_empty_payload_renders():
    p = {"generated_at": "", "exec_summary": "none", "top_clips": [], "patterns": [],
         "pattern_delta": {"new": [], "dropped": [], "rising": [], "falling": []}}
    html = ed.render_digest(REPORT, p)
    assert "No clips this period" in html and "No patterns identified" in html


def test_send_digest_smtp_mocked(smtp_env, monkeypatch):
    smtp = MagicMock()
    smtp_cls = MagicMock()
    smtp_cls.return_value.__enter__.return_value = smtp
    monkeypatch.setattr(ed.smtplib, "SMTP", smtp_cls)

    assert ed.send_digest(REPORT, payload()) == ("sent", None)
    smtp_cls.assert_called_once_with("smtp.test", 2525, timeout=30)
    smtp.starttls.assert_called_once()
    smtp.login.assert_called_once_with("u", "p")
    msg = smtp.send_message.call_args.args[0]
    assert msg["To"] == "a@b.com, c@d.com" and "from@test.com" in msg["From"]
    assert msg.is_multipart()
    types = [part.get_content_type() for part in msg.iter_parts()]
    assert types == ["text/plain", "text/html"]
    assert "SUMMARY-TEXT" in msg.get_body(("plain",)).get_content()


def test_send_digest_no_tls_no_auth(smtp_env, monkeypatch):
    monkeypatch.setenv("SMTP_USE_TLS", "false")
    monkeypatch.delenv("SMTP_USER")
    smtp = MagicMock()
    monkeypatch.setattr(ed.smtplib, "SMTP", MagicMock(return_value=MagicMock(__enter__=lambda s: smtp, __exit__=lambda *a: False)))
    assert ed.send_digest(REPORT, payload())[0] == "sent"
    smtp.starttls.assert_not_called()
    smtp.login.assert_not_called()


def test_send_digest_unconfigured_skips_with_warning(monkeypatch, caplog):
    monkeypatch.delenv("SMTP_HOST", raising=False)
    smtp_cls = MagicMock()
    monkeypatch.setattr(ed.smtplib, "SMTP", smtp_cls)
    with caplog.at_level(logging.WARNING):
        status, _ = ed.send_digest(REPORT, payload())
    assert status == "skipped" and "SMTP not configured" in caplog.text
    smtp_cls.assert_not_called()


def test_send_digest_failure_is_recorded(smtp_env, monkeypatch):
    monkeypatch.setattr(ed.smtplib, "SMTP", MagicMock(side_effect=OSError("refused")))
    status, err = ed.send_digest(REPORT, payload())
    assert status == "failed" and "refused" in err


def test_send_digest_no_recipients(smtp_env):
    assert ed.send_digest({**REPORT, "delivery": {"email": []}}, payload())[0] == "skipped"


async def test_run_report_records_delivery_status(tmp_path):
    from app.db import Database
    from app.models.report import ScheduledReport
    from app.services import reports as svc
    from tests.test_reports import make_graph

    db = Database(f"sqlite+aiosqlite:///{tmp_path}/d.db")
    await db.init()
    async with db.session() as s:
        s.add(ScheduledReport(id="r1", name="n", keywords='["k"]', accounts="[]", platforms='["tiktok"]',
                              frequency="daily", delivery='{"email": ["a@b.com"]}'))
        await s.commit()
    calls = []

    async def fake_send(report, p):
        calls.append(report["delivery"]["email"])
        return "failed", "boom"

    run = await svc.run_report(db, "r1", send=fake_send, graph=make_graph(), aggregate=lambda d: [])
    assert calls == [["a@b.com"]]
    assert (run.delivery_status, run.delivery_error) == ("failed", "boom")
    await db.close()
