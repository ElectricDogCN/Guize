#!/usr/bin/env python3
"""Check a single byte range against the locally running M1 prototype."""

import argparse
from http.client import HTTPConnection, HTTPException
import re


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--asset-id", type=int, default=1)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535 or args.asset_id < 1:
        parser.error("provide a valid loopback port and positive asset ID")

    connection = HTTPConnection("127.0.0.1", args.port, timeout=5)
    try:
        connection.request(
            "GET", f"/assets/{args.asset_id}/content", headers={"Range": "bytes=0-15"}
        )
        response = connection.getresponse()
        content_range = response.getheader("Content-Range", "")
        size = len(response.read(17))
    except (HTTPException, OSError) as error:
        parser.exit(1, f"M1 Range request failed: {error}\n")
    finally:
        connection.close()

    interval = re.fullmatch(r"bytes 0-15/([0-9]+)", content_range)
    if response.status != 206 or size != 16 or not interval or int(interval[1]) < 16:
        parser.exit(1, "Expected HTTP 206, a valid bytes 0-15 Content-Range and 16 bytes\n")
    print(f"M1 Range PASS: HTTP 206, {content_range}, {size} bytes")


if __name__ == "__main__":
    main()
