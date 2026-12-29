"""Model access. Uses the Claude Code command line in headless mode, so no API key is stored here."""
from __future__ import annotations

import base64
import json
import os
import subprocess
import time
from dataclasses import dataclass

MODEL = os.environ.get("LEAF_MODEL", "claude-haiku-4-5")


@dataclass(frozen=True)
class Reply:
    text: str
    usd: float
    seconds: float


def image_block(jpeg: bytes) -> dict:
    return {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": base64.b64encode(jpeg).decode()}}


def ask(system: str, content: list[dict], model: str = MODEL, retries: int = 3) -> Reply:
    """content is a list of text strings' and images' blocks, in the order the model should see them."""
    line = json.dumps({"type": "user", "message": {"role": "user", "content": content}}) + "\n"
    cmd = ["claude", "-p", "--model", model, "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
           "--system-prompt", system, "--tools", "", "--strict-mcp-config", "--no-session-persistence"]
    for k in range(retries):
        start = time.time()
        try:
            r = subprocess.run(cmd, input=line, capture_output=True, text=True, timeout=120, cwd="/tmp",
                               env={**os.environ, "MAX_THINKING_TOKENS": "0"})
            for out in reversed(r.stdout.splitlines()):
                j = json.loads(out)
                if j.get("type") == "result" and not j.get("is_error"):
                    return Reply(j["result"], j["total_cost_usd"], time.time() - start)
        except (subprocess.TimeoutExpired, json.JSONDecodeError, KeyError):
            pass
        time.sleep(4 * (k + 1))
    raise RuntimeError("model call failed")
