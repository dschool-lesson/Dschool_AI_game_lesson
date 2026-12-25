#!/usr/bin/env python3
"""作品(HTML)を games/ に取り込み、state/map.json に登録する（夜間の定期タスクから使う）。

使い方（リポジトリ内で実行）:
  python3 tools/import-game.py <元のHTML> <artifactのslug> --name "ゲーム名" \
      [--dir tanuki-shogi --author "ニックネーム" --month 2026-12 --desc "ひとこと紹介"]

- --dir / --author / --month は新しい作品のときだけ必要。登録ずみなら前の値をそのまま使う。
- <title> は生徒IDを出さないよう、ゲーム名だけに書きかえる。ほかは元のまま。
- 新しい作品は、開発中フォルダ games/kaihatsuchu/<dir>/<month>/index.html に入る。
- 更新は、いま置いてある場所のまま上書きする（完成フォルダ games/kansei/ に移されていれば、そこを更新）。
  先に tools/sync-folders.py を実行して、移動を map.json に反映しておくこと。
"""
import argparse, html, json, os, re, sys

p = argparse.ArgumentParser()
p.add_argument("src"); p.add_argument("slug"); p.add_argument("--name", required=True)
for o in ("dir", "author", "month", "desc"):
    p.add_argument("--" + o)
a = p.parse_args()

root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
mp = os.path.join(root, "state", "map.json")
with open(mp, encoding="utf-8") as f:
    data = json.load(f)

if re.search(r"\d{3,}|\[|\]", a.name):
    sys.exit("ゲーム名に生徒IDらしい数字やカッコが入っています: " + a.name)
v = data.get(a.slug)
is_new = v is None
if v is None:
    if not (a.dir and a.author and a.month):
        sys.exit("新しい作品には --dir --author --month が必要です")
    if not re.fullmatch(r"[a-z]+(-[a-z]+)*", a.dir) or not re.fullmatch(r"\d{4}-\d{2}", a.month):
        sys.exit("--dir は英小文字とハイフンだけ、--month は YYYY-MM にしてください")
    if re.search(r"\d", a.author):
        sys.exit("--author に数字が入っています（ニックネームだけにする）")
    path = f"games/kaihatsuchu/{a.dir}/{a.month}/index.html"
    if any(x.get("path", "").split("/")[2:3] == [a.dir] for x in data.values()):
        sys.exit("同じ --dir がもう使われています: " + a.dir)
    v = data[a.slug] = {"path": path, "title": a.name, "author": a.author}
v["title"] = a.name
if a.desc:
    v["desc"] = a.desc

with open(a.src, encoding="utf-8") as f:
    src = f.read()
new, n = re.subn(r"<title>.*?</title>", lambda _: f"<title>{html.escape(a.name)}</title>",
                 src, count=1, flags=re.S | re.I)
if n != 1:
    sys.exit("<title> が見つかりません")
out = os.path.join(root, v["path"])
if not is_new and not os.path.isfile(out):
    sys.exit("公開ずみの場所に作品がありません。先に tools/sync-folders.py を実行してください: " + v["path"])
os.makedirs(os.path.dirname(out), exist_ok=True)
with open(out, "w", encoding="utf-8") as f:
    f.write(new)
with open(mp, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)
    f.write("\n")
print("取り込み:", v["path"], a.name)
