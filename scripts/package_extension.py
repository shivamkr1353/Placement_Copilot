"""Build a Chrome Web Store ZIP or a localhost release-preview ZIP."""

import argparse
import base64
import binascii
import json
import re
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZIP_DEFLATED, ZipFile


EXTENSION_DIR = Path(__file__).resolve().parents[1] / "extension"
PACKAGE_FILES = (
    "background.js",
    "content.js",
    "sidepanel/sidepanel.html",
    "sidepanel/sidepanel.css",
    "sidepanel/google-sheets.js",
    "sidepanel/sidepanel.js",
    "sidepanel/vendor/marked.min.js",
    "sidepanel/vendor/mermaid.min.js",
    "sidepanel/vendor/purify.min.js",
    "sidepanel/vendor/DOMPurify-LICENSE.txt",
    "public/assets/favicon.svg",
    "public/assets/placement-copilot.svg",
    "public/assets/icon-16.png",
    "public/assets/icon-32.png",
    "public/assets/icon-48.png",
    "public/assets/icon-128.png",
    "public/assets/inter-latin-wght-normal.woff2",
    "public/assets/Inter-LICENSE.txt",
)


def parse_origin(value, local_preview):
    parts = urlsplit(value)
    if parts.username or parts.password or parts.query or parts.fragment or parts.path not in ("", "/"):
        raise ValueError("Supply the backend origin without a path, credentials, query, or fragment.")

    host = parts.hostname or ""
    port = parts.port
    if local_preview:
        if parts.scheme != "http" or host not in ("localhost", "127.0.0.1"):
            raise ValueError("Local preview requires an HTTP localhost or 127.0.0.1 origin.")
    else:
        public_hostname = re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+", host)
        placeholder = host.endswith((".example", ".invalid", ".localhost", ".test")) or any(
            host == domain or host.endswith("." + domain)
            for domain in ("example.com", "example.net", "example.org")
        )
        if parts.scheme != "https" or port not in (None, 443) or not public_hostname or placeholder:
            raise ValueError("Store builds require an HTTPS origin with a public hostname on port 443.")

    suffix = f":{port}" if local_preview and port is not None else ""
    return f"{parts.scheme}://{host}{suffix}", f"{parts.scheme}://{host}/*"


def validate_version(value):
    if not re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){0,3}", value):
        raise ValueError("Use a Chrome version such as 1.4.0.")
    numbers = [int(part) for part in value.split(".")]
    if not any(numbers) or any(number > 65535 for number in numbers):
        raise ValueError("Each version component must be 0–65535 and at least one must be nonzero.")


def read_extension_public_key(path):
    pem = path.read_text(encoding="utf-8-sig").strip()
    lines = pem.splitlines()
    if not lines or lines[0] != "-----BEGIN PUBLIC KEY-----" or lines[-1] != "-----END PUBLIC KEY-----":
        raise ValueError("Supply an SPKI public key PEM. Private keys must never be packaged.")
    encoded = "".join(lines[1:-1]).strip()
    try:
        if not base64.b64decode(encoded, validate=True):
            raise ValueError("The extension public key PEM is empty.")
    except binascii.Error as error:
        raise ValueError("The extension public key PEM is invalid.") from error
    return encoded


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend-url", required=True, help="Base HTTPS URL of the deployed backend")
    parser.add_argument("--version", required=True, help="Chrome extension version")
    parser.add_argument("--output", type=Path, required=True, help="Output ZIP path")
    parser.add_argument("--local-preview", action="store_true", help="Build for localhost testing only")
    parser.add_argument("--extension-public-key", type=Path, help="SPKI public key PEM for a stable Chrome extension ID")
    parser.add_argument("--google-sheets-client-id", help="Google OAuth Chrome Extension client ID")
    args = parser.parse_args()
    try:
        origin, host_permission = parse_origin(args.backend_url, args.local_preview)
        validate_version(args.version)
        public_key = read_extension_public_key(args.extension_public_key) if args.extension_public_key else None
        sheets_client = args.google_sheets_client_id
        if sheets_client and not re.fullmatch(r"[A-Za-z0-9-]+\.apps\.googleusercontent\.com", sheets_client):
            raise ValueError("Use a Google OAuth Chrome Extension client ID.")
        if sheets_client and not public_key:
            raise ValueError("Supply the extension public key registered for this Chrome OAuth client.")
    except (OSError, ValueError) as error:
        parser.error(str(error))

    if args.output.suffix.lower() != ".zip":
        parser.error("The output must have a .zip extension.")

    manifest = json.loads((EXTENSION_DIR / "manifest.json").read_text(encoding="utf-8"))
    manifest["version"] = args.version
    manifest["host_permissions"] = [
        permission for permission in manifest["host_permissions"]
        if permission.endswith(".thapar.edu/*")
    ] + [host_permission]
    if public_key:
        manifest["key"] = public_key
    if sheets_client:
        manifest["permissions"].append("identity")
        manifest["host_permissions"].append("https://sheets.googleapis.com/*")
        manifest["oauth2"] = {
            "client_id": sheets_client,
            "scopes": ["https://www.googleapis.com/auth/drive.file"],
        }
    if args.local_preview:
        manifest["name"] += " (Local Preview)"

    build_config = {"backendUrl": origin, "consentKey": "placement_copilot_data_consent_v1"}
    files = {name: (EXTENSION_DIR / name).read_bytes() for name in PACKAGE_FILES}
    files["manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    files["build-config.js"] = (
        f"globalThis.PLACEMENT_BUILD = Object.freeze({json.dumps(build_config, indent=2)});\n"
    ).encode()

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(args.output, "w", compression=ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    print(f"Built {args.output} for {origin}" + (" (local preview)" if args.local_preview else ""))


if __name__ == "__main__":
    main()
