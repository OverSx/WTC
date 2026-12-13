"""Deliver worker results even in a windowed executable without stdout."""
import json
import os
from pathlib import Path


def emit_result(data):
    payload = "RESULT:" + json.dumps(data, ensure_ascii=True)
    result_path = os.environ.get("WTC_WORKER_RESULT")
    if result_path:
        Path(result_path).write_text(payload, encoding="utf-8")
    else:
        print(payload, flush=True)
