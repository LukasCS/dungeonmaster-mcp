"""Reads the recorded agent session in docs/session.md and writes its tool calls with the recorded answers to
docs/session.json, so that the browser page can send the same calls to the server again and compare.

    python tools/extract_session.py
"""
import ast
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
lines = (ROOT / "docs" / "session.md").read_text(encoding="utf-8").splitlines()
calls = []
i = 0
while i < len(lines):
    m = re.match(r"^> \*\*(\w+)\*\*\((.*)\)\s*$", lines[i])
    if m:
        call = ast.parse(f"f({m.group(2)})", mode="eval").body
        args = {k.arg: ast.literal_eval(k.value) for k in call.keywords}
        # the answer: the next quoted code block
        j = i + 1
        while j < len(lines) and lines[j].strip() != "> ```":
            j += 1
        k = j + 1
        answer = []
        while k < len(lines) and lines[k].strip() != "> ```":
            answer.append(lines[k][2:] if lines[k].startswith("> ") else lines[k][1:])
            k += 1
        calls.append({"tool": m.group(1), "args": args, "recorded": "\n".join(answer)})
        i = k
    i += 1
out = ROOT / "docs" / "session.json"
out.write_text(json.dumps({"date": "2026-12-10", "calls": calls}, ensure_ascii=False, indent=1), encoding="utf-8")
print(len(calls), "calls ->", out)
