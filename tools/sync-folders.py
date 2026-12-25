#!/usr/bin/env python3
"""作品フォルダの引っこし（開発中 → 完成 など）を state/map.json に反映する。

  games/kaihatsuchu/  … 開発中フォルダ（新しい作品はここに入る）
  games/kansei/       … 完成フォルダ（講師が、できあがった作品をここへ移す）

使い方（リポジトリ内で実行）:
  python3 tools/sync-folders.py                  # 移された作品を見つけて map.json を直す
  python3 tools/sync-folders.py --done <作品の短い名前>   # 完成フォルダへ移す
  python3 tools/sync-folders.py --dev  <作品の短い名前>   # 開発中フォルダへ戻す

- 作品は「短い名前」のフォルダ（例: tanuki-shogi）で見分けるので、この名前は変えないこと。
- 両方のフォルダに同じ作品があるときは、完成フォルダを正として、開発中のほうを消す。
"""
import glob, json, os, shutil, sys

DEV, DONE = "games/kaihatsuchu", "games/kansei"
root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(root)
with open("state/map.json", encoding="utf-8") as f:
    data = json.load(f)


def find(name):
    for base in (DONE, DEV):
        hit = sorted(glob.glob(f"{base}/{name}/**/index.html", recursive=True))
        if hit:
            return base, hit[-1]
    return None, None


move_to = {"--done": DONE, "--dev": DEV}.get(sys.argv[1]) if len(sys.argv) == 3 else None
if len(sys.argv) > 1 and not move_to:
    sys.exit(__doc__)
if move_to:
    name = sys.argv[2]
    base, hit = find(name)
    if not hit:
        sys.exit("作品が見つかりません: " + name)
    if base != move_to:
        shutil.move(f"{base}/{name}", f"{move_to}/{name}")

missing = 0
for v in data.values():
    name = v["path"].split("/")[2]
    base, hit = find(name)
    if not hit:
        print("見つからない:", v["title"], v["path"]); missing += 1
        continue
    if base == DONE and os.path.isdir(f"{DEV}/{name}"):
        shutil.rmtree(f"{DEV}/{name}")
    if hit != v["path"]:
        print("移動:", v["title"], v["path"], "→", hit)
        v["path"] = hit
with open("state/map.json", "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)
    f.write("\n")
print(f"確認: {len(data)}作品 / 見つからない {missing}件")
