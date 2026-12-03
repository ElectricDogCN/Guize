"""Local process entry point for the independent WebDAV plugin prototype."""

from argparse import ArgumentParser
from base64 import b64decode
import json
import os
from pathlib import Path

from .capabilities import MAX_HEALTH_SAMPLE_BYTES
from .transport import OpenListSource
from .connector import WebDavConnector
from .health import create_health_server


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    args = parser.parse_args()
    settings = json.loads(args.config.read_bytes())
    if set(settings) != {"sourceUrl", "probeLocator", "probeContentBase64", "healthPort"}:
        parser.error("Expected source URL, probe locator and content, and the local health port")
    if type(settings["healthPort"]) is not int or not 1 <= settings["healthPort"] <= 65535:
        parser.error("The health port must be between 1 and 65535")
    sample = b64decode(settings["probeContentBase64"], validate=True)
    if not 0 < len(sample) <= MAX_HEALTH_SAMPLE_BYTES:
        parser.error("Probe content must contain between 1 and 4096 known bytes")
    source = OpenListSource(
        settings["sourceUrl"], timeout=0.15,
        username=os.environ.get("GUIZE_WEBDAV_BASIC_USER"),
        password=os.environ.get("GUIZE_WEBDAV_BASIC_PASSWORD"),
    )
    with create_health_server(WebDavConnector(source), settings["probeLocator"], sample, settings["healthPort"]) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
