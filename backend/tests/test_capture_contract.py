"""Send the extension's actual merge output through FastAPI on synthetic input."""

import json
import shutil
import subprocess

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from evaluation.score import DATA


@pytest.mark.skipif(not shutil.which("node"), reason="Integration needs Node 22.17+")
def test_merge_to_brief():
    source = {
        "page": (
            "Company: Peach Quarry\nRole: Product Intern\nApplied Wed\n"
            "Apply by\n13 Aug\nKey skills required\nFigma\nStudent ID: omitted"
        ),
        "file": "Deadline: 15 Aug\nRequired skills: Figma",
    }
    output = subprocess.run(
        ["node", "--experimental-strip-types", str(DATA / "extract.mjs")],
        input=json.dumps([source]),
        text=True,
        capture_output=True,
        check=True,
        timeout=20,
    )
    capture = json.loads(output.stdout)[0]
    capture.pop("ms")
    assert "omitted" not in output.stdout and "Applied" not in output.stdout
    with TestClient(create_app()) as client:
        response = client.post(
            "/api/v1/briefs",
            json={**capture, "approved": True, "corrections": {"role": "UX Intern"}},
        )
    assert response.status_code == 200
    claims = {c["field"]: c for c in response.json()["claims"]}
    assert claims["role"]["status"] == "corrected"
    assert claims["deadline"]["status"] == "conflicting"
    assert claims["deadline"]["value"] is None
    assert claims["required_skills"]["citations"] == ["page:7", "file:2"]
    checks = response.json()["verification"]
    assert checks["deadline"]["status"] == "conflicting"
    assert checks["role"]["status"] == "unknown"
    assert checks["role"]["value"] is None
    assert checks["required_skills"]["status"] == "reported"
