#!/usr/bin/env bash
# check-games.sh — 公開前チェック（夜間の定期タスクから実行）
#
# 使い方（リポジトリ内で実行）:
#   bash tools/check-games.sh
#       games/ の中で変更・追加された HTML を検査し、NGワードや外部読み込みが
#       あるものを元に戻す（新規なら削除）。結果を表示する。
#   bash tools/check-games.sh --hold <ファイル> "<理由>"
#       指定したファイルを同じ方法で元に戻す（AIレビューで保留にするとき用）。
#
# 保留の理由は画面に表示するだけで、リポジトリには残さない（公開されないように）。

set -u
cd "$(git rev-parse --show-toplevel)" || exit 1

NG="tools/ng-words.txt"

hold() {  # $1=ファイル $2=理由
  if git ls-files --error-unmatch -- "$1" >/dev/null 2>&1; then
    git checkout -q HEAD -- "$1"   # 公開済みの版に戻す
  else
    rm -f -- "$1"                  # 新規作品は公開しない
    rmdir -p -- "$(dirname "$1")" 2>/dev/null || true
  fi
  echo "HOLD $1 : $2"
}

if [ "${1:-}" = "--hold" ]; then
  [ $# -eq 3 ] || { echo "使い方: --hold <ファイル> \"<理由>\""; exit 2; }
  hold "$2" "$3"
  exit 0
fi

Q="[\"']"
EXT_RE="(src|href|action)[[:space:]]*=[[:space:]]*${Q}?[[:space:]]*(https?:)?//"
EXT_RE="$EXT_RE|url\\([[:space:]]*${Q}?[[:space:]]*(https?:)?//"
EXT_RE="$EXT_RE|@font-face|fonts\\.(googleapis|gstatic)|@import|from[[:space:]]+${Q}https?:"
EXT_RE="$EXT_RE|fetch[[:space:]]*\\(|XMLHttpRequest|WebSocket|sendBeacon"

ng_hit() {
  [ -f "$NG" ] || return 0
  tr -d '\r' < "$NG" | grep -v -e '^[[:space:]]*$' -e '^#' \
    | grep -o -i -F -f - "$1" 2>/dev/null | head -1
}

ok=0; held=0
while IFS= read -r -d '' f; do
  case "$f" in *.html) ;; *) continue ;; esac
  [ -f "$f" ] || continue
  reason=""
  w="$(ng_hit "$f")"
  [ -n "$w" ] && reason="NGワード「$w」"
  if [ -z "$reason" ]; then
    e="$(grep -n -o -i -E "$EXT_RE" "$f" 2>/dev/null | head -1)"
    [ -n "$e" ] && reason="外部ファイル・外部通信の疑い（$e）"
  fi
  if [ -n "$reason" ]; then hold "$f" "$reason"; held=$((held+1))
  else echo "OK   $f"; ok=$((ok+1)); fi
done < <(git ls-files -z -m -o --exclude-standard -- games)

echo "検査結果: OK ${ok}件 / 保留 ${held}件"
