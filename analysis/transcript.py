# SPDX-License-Identifier: Apache-2.0
"""Print one seat's whole conversation from a run folder, in order, for reading.

    python analysis/transcript.py RUN_DIR EPISODE SEAT [--no-thinking]

Reads RUN_DIR/requests.jsonl: for each request, the messages added since the previous request, then the
reply (thinking, text, tool calls).
"""

from __future__ import annotations

import json
import sys


def blocks(content) -> str:
    if isinstance(content, str):
        return content
    out = []
    for b in content:
        t = b.get("type")
        if t == "text":
            out.append(b["text"])
        elif t == "tool_use":
            out.append(f"[CALL {b['name']} {json.dumps(b.get('input'), ensure_ascii=False)}]")
        elif t == "tool_result":
            c = b.get("content")
            c = c if isinstance(c, str) else " ".join(x.get("text", "") for x in (c or []))
            out.append(f"[RESULT{' (error)' if b.get('is_error') else ''}] {c}")
        elif t == "thinking":
            out.append(f"[THINKING] {b.get('thinking', '')}")
        elif t == "redacted_thinking":
            out.append("[THINKING redacted]")
    return "\n".join(out)


def main() -> None:
    run, episode, seat = sys.argv[1:4]
    show_thinking = "--no-thinking" not in sys.argv
    system_done = False
    for line in open(f"{run}/requests.jsonl", encoding="utf-8"):
        d = json.loads(line)
        if d["episode"] != episode or d["seat"] != seat:
            continue
        r = d["request"]
        if not system_done:
            print(f"##### SYSTEM PROMPT\n{r['system']}\n")
            system_done = True
        print(f"----- request {d['request_n']} (attempt {d['attempt']})")
        for m in r["messages_added"]:
            print(f"<{m['role']}>\n{blocks(m['content'])}")
        reply = d.get("reply")
        if reply:
            content = [b for b in reply.get("content", []) if show_thinking or b.get("type") != "thinking"]
            print(f"<assistant stop={reply.get('stop_reason')} usage={reply.get('usage')}>\n{blocks(content)}")
        else:
            print("<no reply: failed attempt>")
        print()


if __name__ == "__main__":
    main()
