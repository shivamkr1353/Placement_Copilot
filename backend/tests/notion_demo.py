"""Pipe synthetic panel requests through the real API with no network listener."""

import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_notion import (
    ORIGIN,
    A,
    C,
    Settings,
    TestClient,
    Workspace,
    create_app,
    http,
    parts,
)


def rehearse():
    remote = Workspace()
    remote.timeout = True
    initial_block_ids = set()
    with TemporaryDirectory(prefix="copilot-notion-demo-") as folder:
        app = create_app(
            Settings(
                _env_file=None,
                extension_id="a" * 32,
                notion_client_id="fake",
                notion_client_secret="demo-only",
                notion_journal=str(Path(folder) / "receipts.sqlite3"),
                environment="test",
            )
        )
        app.state.notion_transport = http.MockTransport(remote)
        with TestClient(app, headers={"Origin": ORIGIN}) as client:
            print(json.dumps({"ready": True}), flush=True)
            for line in sys.stdin:
                row = json.loads(line)
                if row["path"] == "counts":
                    print(
                        json.dumps(
                            {
                                "applications": len(remote.pages[A]),
                                "companies": len(remote.pages[C]),
                                "writes": len(remote.writes),
                            }
                        ),
                        flush=True,
                    )
                    continue
                if row["path"] == "inspect":
                    assert len(remote.pages[A]) == len(remote.pages[C]) == 1
                    props = remote.pages[A][0]["properties"]
                    assert props["role"]["rich_text"] == parts(
                        "Platform Engineering and Field Engineering"
                    )
                    if not row["final"]:
                        initial_block_ids = {block["id"] for block in remote.blocks}
                        assert initial_block_ids
                        assert props["deadline"]["rich_text"] == []
                        props["notes"] = {
                            "id": "notes",
                            "type": "rich_text",
                            "rich_text": parts("Keep this synthetic note"),
                        }
                    else:
                        assert props["deadline"]["rich_text"] == parts("29 Dec, 9 am")
                        assert props["notes"]["rich_text"] == parts(
                            "Keep this synthetic note"
                        )
                        assert {
                            block["id"] for block in remote.blocks
                        } == initial_block_ids
                    print(json.dumps({"writes": len(remote.writes)}), flush=True)
                    continue
                response = client.post(
                    row["path"],
                    json=row["body"],
                    headers={"X-Copilot-Session": row["session"]},
                )
                print(
                    json.dumps(
                        {"status": response.status_code, "json": response.json()}
                    ),
                    flush=True,
                )


if __name__ == "__main__":
    rehearse()
