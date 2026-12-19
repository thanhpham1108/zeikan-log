"""Isolated, bounded reader process. No network client or credentials are required."""

import base64
import json
import resource
import sys

from zeikan.extraction import extract


def main():
    resource.setrlimit(resource.RLIMIT_CPU, (130, 140))
    name = sys.stdin.buffer.readline(1200).decode().strip()
    data = sys.stdin.buffer.read(20 * 1024 * 1024 + 1)
    try:
        result = extract(name, data)
        for item in result["attachments"]:
            item["data"] = base64.b64encode(item["data"]).decode("ascii")
        body = json.dumps(result, ensure_ascii=False, allow_nan=False)
        if len(body) > 55 * 1024 * 1024:
            raise ValueError("Dữ liệu vượt giới hạn.")
        sys.stdout.write(body)
    except ValueError as exc:
        sys.stdout.write(json.dumps({"error": str(exc)[:200]}))


if __name__ == "__main__":
    main()
