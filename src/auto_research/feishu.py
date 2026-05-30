from __future__ import annotations

import json
import urllib.request
from pathlib import Path


def send_feishu_webhook(webhook_url: str, report_path: str | Path) -> None:
    path = Path(report_path)
    text = path.read_text(encoding="utf-8")
    digest = "\n".join(text.splitlines()[:40])
    payload = {
        "msg_type": "interactive",
        "card": {
            "config": {"wide_screen_mode": True},
            "header": {
                "title": {"tag": "plain_text", "content": "广告出价与 ROAS 预估情报周报"},
                "template": "blue",
            },
            "elements": [
                {
                    "tag": "div",
                    "text": {"tag": "lark_md", "content": digest[:3500]},
                },
                {
                    "tag": "note",
                    "elements": [
                        {
                            "tag": "plain_text",
                            "content": f"完整周报已生成：{path}",
                        }
                    ],
                },
            ],
        },
    }
    req = urllib.request.Request(
        webhook_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        if resp.status >= 300:
            raise RuntimeError(f"Feishu webhook failed with status {resp.status}")
