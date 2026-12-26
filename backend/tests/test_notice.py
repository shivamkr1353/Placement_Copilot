"""Synthetic inputs only. These are development checks, not pilot observations."""

import pytest

from app.notice import NoticeError, clean_notice

JOB = {"source": "page", "company": "Example Labs", "role": "Data Intern"}


def test_preserves_partial_dates_pay_ranges_and_eligibility():
    data = {
        **JOB,
        "company": "  Example\u00a0  Labs ",
        "posted_date": "17 Aug",
        "deadline": " Wed, 19 Aug · 9:00 am ",
        "stipend": "₹23,000 – ₹25,000 / month",
        "compensation": "₹7.6–9.5 LPA CTC only on conversion",
        "eligibility": "CGPA > 6.0\r\n  Batch 2027\n\n No active backlogs",
        "description": "  Build\t tools.\u200b  ",
    }
    result = clean_notice(data)
    notice = result.notice
    assert result.warnings == ()
    assert notice.company == JOB["company"]
    assert notice.posted_date == "17 Aug"
    assert notice.deadline == "Wed, 19 Aug · 9:00 am"
    assert notice.stipend == data["stipend"]
    assert notice.compensation == data["compensation"]
    assert notice.eligibility == "CGPA > 6.0\nBatch 2027\nNo active backlogs"
    assert notice.description == "Build tools."
    assert data["company"].startswith("  ")
    assert clean_notice(notice.model_dump()).notice == notice


@pytest.mark.parametrize("source", ["page", "file", "paste"])
def test_unknowns_are_not_inferred(source):
    result = clean_notice(
        {**JOB, "source": source, "location": "  ", "stipend": "N/A", "deadline": "TBD"}
    )
    assert result.notice.source == source
    assert result.notice.deadline is None
    assert result.notice.location is None
    assert result.notice.stipend is None
    assert result.notice.compensation is None


def test_removes_personal_sections_without_losing_hiring_stages():
    result = clean_notice(
        {
            **JOB,
            "account_id": "private-account",
            "application_status": "private-result",
            "hiring_process": "Shortlist\nShortlisted\nOnline test\nInterviews\nOffer",
            "description": "Applied Tue, 18 Aug\nBuild APIs.\nOffer details depend on performance.",
        }
    )
    assert result.notice.hiring_process == "Shortlist\nOnline test\nInterviews"
    assert (
        result.notice.description == "Build APIs.\nOffer details depend on performance."
    )
    assert "private" not in result.model_dump_json()
    assert result.warnings


@pytest.mark.parametrize(
    "sensitive",
    [
        "private@example.invalid",
        "private\u200b@example.invalid",
        "+91 98765 43210",
        "Contact (987) 654-3210",
        "Phone: 1234567890",
        "Token: private",
        "Application Status: private",
        "Registration No: private",
        "Student ID: private-123",
        "Roll No. 12345678",
        "Applicant name: Private Example",
        "Cookie: session=private; value=private",
        "Authorization: Bearer private",
        "https://files.invalid/job?signature=private",
        "api_key=private",
    ],
)
def test_sensitive_material_never_reaches_output_or_logs(sensitive, caplog):
    result = clean_notice({**JOB, "description": f"Build APIs.\n{sensitive}\nUse SQL."})
    output = result.model_dump_json() + caplog.text
    assert "Build APIs." in output and "Use SQL." in output
    assert "private" not in output.lower()
    assert "98765" not in output and "12345678" not in output
    assert "files.invalid" not in output
    assert "redacted" in result.warnings


def test_unusable_optional_fields_leave_a_reviewable_partial_notice():
    result = clean_notice(
        {
            **JOB,
            "deadline": ["private"],
            "description": "x" * 50001,
            "stipend": "₹0/month",
        }
    )
    assert result.notice.deadline is None
    assert result.notice.description is None
    assert result.notice.stipend == "₹0/month"
    assert set(result.warnings) == {"invalid:deadline", "invalid:description"}
    assert "private" not in result.model_dump_json()


@pytest.mark.parametrize(
    "data",
    [
        None,
        [JOB, JOB],
        {**JOB, "source": "grid"},
        {**JOB, "company": "unknown"},
        {**JOB, "role": "private@example.invalid"},
        {**JOB, "role": ["private"]},
        {**JOB, "role": "QA\nDeveloper"},
        {**JOB, "role": "x" * 501},
    ],
)
def test_invalid_identity_fails_safely_and_next_request_works(data, caplog):
    with pytest.raises(NoticeError) as caught:
        clean_notice(data)
    assert caught.value.code == "invalid_notice"
    assert "private" not in str(caught.value) + caplog.text
    assert clean_notice(JOB).notice.role == JOB["role"]


def test_keep_job_terms_but_remove_inline_personal_outcomes():
    result = clean_notice(
        {
            **JOB,
            "role": "Applied Machine Learning Engineer",
            "hiring_process": "Online Test | Shortlisted\nHR Interview • Offer",
            "description": "Selected candidates will receive an offer.",
            "deadline": "2026-12-29 17:00 IST",
            "compensation": "INR 6,00,000–10,00,000 per year",
        }
    )
    assert result.notice.role == "Applied Machine Learning Engineer"
    assert result.notice.hiring_process == "Online Test\nHR Interview"
    assert result.notice.description == "Selected candidates will receive an offer."
    assert result.notice.deadline == "2026-12-29 17:00 IST"
    assert result.notice.compensation == "INR 6,00,000–10,00,000 per year"


def test_inline_redaction_marks_the_gap_and_drops_unknown_keys():
    result = clean_notice(
        {
            **JOB,
            "description": "Ask private@example.invalid about SQL.",
            "private@example.invalid": "private",
            "location": "https://example.invalid/?signature=private",
        }
    )
    assert result.notice.description == "Ask [redacted] about SQL."
    assert result.notice.location is None
    assert result.warnings == ("ignored_fields", "redacted")
    assert "private" not in result.model_dump_json()


def test_pay_range_is_not_mistaken_for_a_phone_number():
    result = clean_notice(
        {
            **JOB,
            "stipend": "₹60000-90000 per month",
            "compensation": "INR 65000-75000/month\nContact 67890-12345",
            "description": "Call 60000-90000",
        }
    )
    assert result.notice.stipend == "₹60000-90000 per month"
    assert result.notice.compensation == "INR 65000-75000/month\nContact [redacted]"
    assert result.notice.description == "Call [redacted]"


def test_invalid_unicode_and_repeated_cleaning_cannot_reveal_private_values():
    result = clean_notice(
        {**JOB, "description": "SQL\x00\ud800\nEmail: private@example.invalid"}
    )
    assert result.notice.description == "SQL"
    assert "private" not in clean_notice(result.notice.model_dump()).model_dump_json()


def test_job_requirements_survive_security_terms_and_a_link_on_the_same_line():
    notice = clean_notice(
        {
            **JOB,
            "eligibility": "Work authorization required",
            "description": "SQL required. See https://files.invalid/?token=private",
            "required_skills": "Cookie management and API key rotation",
        }
    ).notice
    assert notice.eligibility == "Work authorization required"
    assert notice.description == "SQL required. See [redacted]"
    assert notice.required_skills == "Cookie management and API key rotation"
