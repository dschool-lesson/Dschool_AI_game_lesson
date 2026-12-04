#!/usr/bin/env python3
"""state/map.json から、トップページ（リポジトリ直下の index.html）を作り直す。

map.json の形:
  { "<artifactのslug>": {"path": "games/s01/2026-12/index.html",
                         "title": "[GL-s01] ほしあつめ"}, ... }
公開されているファイル（path が実在するもの）だけを一覧に載せる。
"""
import html, json, os, re, sys
from collections import defaultdict

root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
with open(os.path.join(root, "state", "map.json"), encoding="utf-8") as f:
    data = json.load(f)

by_student = defaultdict(list)
for slug, v in data.items():
    path = v.get("path", "")
    if not path or not os.path.isfile(os.path.join(root, path)):
        continue
    m = re.match(r"\s*\[GL-([^\]]+)\]\s*(.*)", v.get("title", ""))
    sid = m.group(1) if m else path.split("/")[1]
    name = (m.group(2) if m else v.get("title", "")).strip() or "（なまえなし）"
    url = path[: -len("index.html")] if path.endswith("index.html") else path
    month = path.split("/")[2] if path.count("/") >= 3 else ""
    by_student[sid].append((month, name, url))

sections = []
for sid in sorted(by_student):
    items = "".join(
        f'<li><a href="{html.escape(u)}">{html.escape(n)}</a>'
        f'<span>{html.escape(mo)}</span></li>'
        for mo, n, u in sorted(by_student[sid], reverse=True)
    )
    sections.append(f"<section><h2>{html.escape(sid)}</h2><ul>{items}</ul></section>")

page = f"""<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>みんなのゲーム</title>
<style>
body{{font-family:system-ui,sans-serif;max-width:720px;margin:0 auto;padding:24px;background:#fffdf6;color:#222}}
h1{{font-size:1.6rem}} h2{{font-size:1.1rem;margin:24px 0 8px;border-bottom:2px solid #f2c94c}}
ul{{list-style:none;padding:0;margin:0}} li{{display:flex;justify-content:space-between;padding:10px 4px;border-bottom:1px solid #eee}}
a{{color:#1a5fb4;font-weight:600;text-decoration:none}} span{{color:#888;font-size:.85rem}}
</style></head><body>
<h1>みんなのゲーム</h1>
{''.join(sections) or '<p>まだ作品がありません。</p>'}
</body></html>
"""
with open(os.path.join(root, "index.html"), "w", encoding="utf-8") as f:
    f.write(page)
print(f"index.html を作成: {sum(len(v) for v in by_student.values())}作品")
