#!/usr/bin/env python3
"""state/map.json から、トップページ（リポジトリ直下の index.html）を作り直す。

使い方（リポジトリ内で実行）:
  python3 tools/build-index.py            # index.html を作る
  python3 tools/build-index.py --thumbs   # 画像のない作品のサムネイルも作る（Chromeが必要）

map.json の形（path と title は必須、ほかは任意）:
  { "<artifactのslug>": {
      "path":   "games/s01/2026-12/index.html",
      "title":  "[GL-s01] ほしあつめ",
      "author": "ほしのこ",              # 任意: ニックネーム（本名は入れない）
      "desc":   "ながれぼしを集めるゲーム",  # 任意: ひとこと紹介
      "thumb":  "games/s01/2026-12/thumb.png"  # 任意: サムネイル画像
  }, ... }

- 公開されているファイル（path が実在するもの）だけを一覧に載せる。
- サムネイルは thumb の指定 → 作品フォルダの thumb.png/.jpg/.webp の順で探し、
  なければタイトルから自動で表紙をえがく。
- desc がなければ、作品HTMLの <meta name="description"> を使う。
- 一覧は新しい月が先。map.json であとに追加された作品ほど前に並ぶ。
"""
import glob, hashlib, html, json, os, re, shutil, subprocess, sys, tempfile

# ── ページ設定（変更はここだけ）───────────────────────────
# TODO: 申し込み・体験相談の正式なURLに差し替える。
#   今は仮で「2026冬休み単発講座申込みフォーム」（チラシのQRコードの行き先）を使っている。
#   通常の受講申し込み・体験相談の窓口が決まったら、ここを書き換えて build-index.py を実行する。
#   申し込みと体験相談で行き先を分ける場合は、ボタンも2つに分ける。
CONTACT_URL = ("https://docs.google.com/forms/d/e/"
               "1FAIpQLSdlEe5HzKVIwI1Av0XOqPc0uOc0cKUVL1q1XkpUlsgJ7siCSw/viewform")
SITE_URL = "https://dschool-lesson.github.io/Dschool_AI_game_lesson/"
FIRST_VISIBLE = 8   # 「もっと見る」の前に見せる作品数（スマホは FIRST_VISIBLE_SP）
FIRST_VISIBLE_SP = 6
# ─────────────────────────────────────────────────────

root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
with open(os.path.join(root, "state", "map.json"), encoding="utf-8") as f:
    data = json.load(f)

TITLE_RE = re.compile(r"\s*\[GL-([^\]]+)\]\s*(.*)")
META_DESC_RE = re.compile(
    r"<meta[^>]+name=[\"']description[\"'][^>]+content=[\"']([^\"']{1,200})", re.I)
THUMB_EXTS = ("thumb.png", "thumb.jpg", "thumb.jpeg", "thumb.webp")


def find_chrome():
    for c in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
              "/Applications/Chromium.app/Contents/MacOS/Chromium"):
        if os.path.exists(c):
            return c
    for c in ("google-chrome", "chromium", "chromium-browser", "chrome"):
        p = shutil.which(c)
        if p:
            return p
    return None


def make_thumb(chrome, html_path, out_path):
    """作品を開いて最初の画面を 800x500 で撮る。失敗しても止まらない。"""
    with tempfile.TemporaryDirectory() as prof:
        try:
            subprocess.run(
                [chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                 "--mute-audio", "--no-first-run", "--no-default-browser-check",
                 f"--user-data-dir={prof}", "--window-size=800,500",
                 "--virtual-time-budget=3000", f"--screenshot={out_path}",
                 "file://" + html_path],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
        except Exception:
            pass
    return os.path.isfile(out_path)


EMOJI_WORDS = [
    ("ほし|星|スター", "⭐"), ("うちゅう|宇宙|ロケット", "🚀"), ("ねこ|猫|ニャ", "🐱"),
    ("いぬ|犬|ワン", "🐶"), ("さかな|魚|うみ|海", "🐟"), ("おばけ|ゆうれい", "👻"),
    ("ロボ", "🤖"), ("ドラゴン|りゅう|竜", "🐉"), ("くるま|車|レース", "🏎️"),
    ("サッカー|ボール", "⚽"), ("めいろ|迷路", "🧩"), ("パズル", "🧩"),
    ("まほう|魔法", "🪄"), ("たから|宝", "💎"), ("にんじゃ|忍者", "🥷"),
    ("きょうりゅう|恐竜", "🦖"), ("おかし|ケーキ|スイーツ", "🍰"), ("フルーツ|りんご|くだもの", "🍎"),
    ("ゆき|雪", "⛄"), ("もり|森|き", "🌳"), ("とり|鳥", "🐦"), ("むし|虫", "🐞"),
]
EMOJI_POOL = ["🎮", "👾", "🕹️", "⭐", "🚀", "💎", "🌈", "⚡", "🎯", "🍀", "🔥", "🌟"]
PALETTES = [  # 夜のネオン ＋ Dスクールの3色
    ("#2b6bff", "#2ee6ff"), ("#7c3aed", "#f472b6"), ("#0ea5a4", "#c5dc4f"),
    ("#f97316", "#facc15"), ("#e11d48", "#f4b0bb"), ("#2563eb", "#8fd3c7"),
    ("#16a34a", "#a3e635"), ("#9333ea", "#38bdf8"),
]


def cover_svg(name):
    """タイトルから毎回同じ表紙をえがく（ピクセル風の背景＋絵文字）。"""
    h = hashlib.sha256(name.encode("utf-8")).digest()
    c1, c2 = PALETTES[h[0] % len(PALETTES)]
    emoji = next((e for pat, e in EMOJI_WORDS if re.search(pat, name)),
                 EMOJI_POOL[h[1] % len(EMOJI_POOL)])
    gid = "g" + h.hex()[:8]
    px = "".join(
        f'<rect x="{(h[i] % 20) * 8}" y="{(h[i + 1] % 9) * 8}" width="8" height="8" '
        f'fill="#fff" opacity="{0.12 + (h[i + 2] % 4) * 0.08:.2f}"/>'
        for i in range(2, 30, 3))
    ground = "".join(
        f'<rect x="{x}" y="{84 - (h[(x // 16) % 32] % 3) * 8}" width="16" '
        f'height="{24 + (h[(x // 16) % 32] % 3) * 8}" fill="#000" opacity=".22"/>'
        for x in range(0, 160, 16))
    return (
        f'<svg viewBox="0 0 160 100" preserveAspectRatio="xMidYMid slice" aria-hidden="true">'
        f'<defs><linearGradient id="{gid}" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/>'
        f'</linearGradient></defs><rect width="160" height="100" fill="url(#{gid})"/>'
        f'{px}{ground}<text x="80" y="58" font-size="40" text-anchor="middle" '
        f'dominant-baseline="middle">{emoji}</text></svg>')


chrome = find_chrome() if "--thumbs" in sys.argv else None
games = []
for order, (slug, v) in enumerate(data.items()):
    path = v.get("path", "")
    full = os.path.join(root, path)
    if not path or not os.path.isfile(full):
        continue
    m = TITLE_RE.match(v.get("title", ""))
    parts = path.split("/")
    sid = m.group(1) if m else (parts[1] if len(parts) > 1 else "")
    name = (m.group(2) if m else v.get("title", "")).strip() or "（なまえなし）"
    month = parts[2] if len(parts) >= 4 else ""
    gdir = os.path.dirname(path)
    url = gdir + "/" if path.endswith("index.html") else path

    thumb = v.get("thumb", "")
    if not (thumb and os.path.isfile(os.path.join(root, thumb))):
        thumb = next((f"{gdir}/{t}" for t in THUMB_EXTS
                      if os.path.isfile(os.path.join(root, gdir, t))), "")
    if not thumb and chrome and make_thumb(chrome, full, os.path.join(root, gdir, "thumb.png")):
        thumb = f"{gdir}/thumb.png"

    desc = (v.get("desc") or "").strip()
    if not desc:
        with open(full, encoding="utf-8", errors="ignore") as g:
            md = META_DESC_RE.search(g.read(200_000))
        desc = html.unescape(md.group(1)).strip() if md else ""

    games.append(dict(order=order, sid=sid, name=name, month=month, url=url,
                      thumb=thumb, desc=desc, author=(v.get("author") or "").strip()))

games.sort(key=lambda g: (g["month"], g["order"]), reverse=True)
latest = games[0]["month"] if games else ""


def month_label(mo):
    m = re.match(r"(\d{4})-(\d{2})", mo)
    return f"{m.group(1)}年{int(m.group(2))}月" if m else mo


cards = []
for i, g in enumerate(games):
    e = html.escape
    art = cover_svg(g["name"])
    if g["thumb"]:
        art += f'<img src="{e(g["thumb"])}" alt="" loading="lazy" onerror="this.remove()">'
    who = f'つくった人：{e(g["author"])}' if g["author"] else f'生徒 {e(g["sid"])}'
    new = '<span class="new">NEW</span>' if g["month"] == latest else ""
    desc = f'<p class="desc">{e(g["desc"])}</p>' if g["desc"] else ""
    extra = " more" if i >= FIRST_VISIBLE else (" more-sp" if i >= FIRST_VISIBLE_SP else "")
    cards.append(
        f'<a class="card{extra}" href="{e(g["url"])}">'
        f'<div class="thumb">{art}{new}<span class="play">▶ あそぶ</span></div>'
        f'<div class="info"><h3>{e(g["name"])}</h3>{desc}'
        f'<p class="meta"><span>{who}</span><span>{e(month_label(g["month"]))}</span></p>'
        f'</div></a>')

if games:
    gallery = f'<div class="grid">{"".join(cards)}</div>'
    if len(games) > FIRST_VISIBLE_SP:
        pc_only = "" if len(games) > FIRST_VISIBLE else " sp-only"
        gallery += (f'<button class="btn ghost more-btn{pc_only}" type="button" '
                    f'onclick="document.body.classList.add(\'show-all\');this.remove()">'
                    f'もっと見る（全{len(games)}本）</button>')
    count_badge = f'<div class="count"><b>{len(games)}</b><span>本のゲームが<br>公開中！</span></div>'
else:
    gallery = ('<div class="grid">' + '<div class="card soon"><div class="thumb">'
               '<span>COMING SOON</span></div><div class="info"><h3>？？？</h3>'
               '<p class="meta"><span>第1号の作品、まもなく公開！</span></p></div></div>' * 4
               + '</div>')
    count_badge = ""

PAGE = r"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AIゲーム開発レッスン｜Dスクール</title>
<meta name="description" content="プログラミングの知識がなくても大丈夫。AIといっしょに、子どもが自分だけのオリジナルウェブゲームをつくって世界に公開する、小中学生向けのDスクールのレッスンです。">
<meta property="og:type" content="website">
<meta property="og:title" content="AIゲーム開発レッスン｜Dスクール">
<meta property="og:description" content="AIといっしょに、自分だけのゲームをつくろう！小中学生向け・プログラミング未経験OK。生徒の作品も遊べます。">
<meta property="og:url" content="%%SITE%%">
<meta property="og:image" content="%%SITE%%assets/og.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="assets/dschool-characters.webp">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=M+PLUS+Rounded+1c:wght@500;800;900&display=swap" rel="stylesheet">
<style>
:root{--bg:#050a2a;--bg2:#0b1550;--cyan:#2ee6ff;--blue:#2b6bff;--yel:#ffd60a;--pink:#f4b0bb;--lime:#c5dc4f;--teal:#8fd3c7;--txt:#eaf2ff;--mut:#a9b8e6}
*{box-sizing:border-box}
html{scroll-behavior:smooth;overflow-x:clip}
body{margin:0;font-family:"M PLUS Rounded 1c",system-ui,-apple-system,"Hiragino Maru Gothic ProN",sans-serif;font-weight:500;color:var(--txt);line-height:1.7;
  background:radial-gradient(1200px 600px at 80% -10%,#1d3bd1 0,transparent 60%),radial-gradient(900px 500px at -10% 30%,#3a1d9e 0,transparent 55%),var(--bg);
  background-attachment:fixed}
body:before{content:"";position:fixed;inset:0;pointer-events:none;z-index:-1;opacity:.35;
  background-image:linear-gradient(rgba(46,230,255,.07) 1px,transparent 1px),linear-gradient(90deg,rgba(46,230,255,.07) 1px,transparent 1px);background-size:32px 32px}
a{color:inherit}
.wrap{max-width:1120px;margin:0 auto;padding:0 20px}
/* header */
header{position:sticky;top:0;z-index:10;backdrop-filter:blur(10px);background:rgba(5,10,42,.72);border-bottom:1px solid rgba(46,230,255,.15)}
header .wrap{display:flex;align-items:center;gap:14px;height:64px}
.logo{display:flex;align-items:center;background:#fff;border-radius:12px;padding:4px 10px;height:42px}
.logo img{height:32px;display:block}
.lesson-name{font-weight:900;font-size:1rem;letter-spacing:.04em;white-space:nowrap}
.lesson-name small{display:block;font-size:.62rem;color:var(--cyan);letter-spacing:.2em;line-height:1}
header .btn{margin-left:auto;padding:9px 18px;font-size:.88rem}
/* buttons */
.btn{white-space:nowrap;display:inline-flex;align-items:center;justify-content:center;gap:8px;border:0;cursor:pointer;font:inherit;font-weight:900;text-decoration:none;border-radius:999px;padding:14px 28px;transition:transform .15s,box-shadow .15s}
.btn.main{color:#1a1300;background:linear-gradient(180deg,#ffe45c,var(--yel));box-shadow:0 6px 0 #c79a00,0 10px 30px rgba(255,214,10,.35)}
.btn.main:hover{transform:translateY(-2px);box-shadow:0 8px 0 #c79a00,0 14px 36px rgba(255,214,10,.45)}
.btn.ghost{color:var(--txt);background:rgba(255,255,255,.06);border:2px solid rgba(46,230,255,.6)}
.btn.ghost:hover{background:rgba(46,230,255,.14)}
/* hero */
.hero{padding:56px 0 64px}
.hero .wrap{display:grid;grid-template-columns:1.05fr .95fr;gap:40px;align-items:center}
.catch{display:inline-block;font-weight:900;color:var(--yel);font-size:1.05rem;transform:rotate(-3deg);margin-bottom:10px}
.catch b{color:#fff;background:var(--blue);padding:0 8px;border-radius:6px;margin-right:2px}
h1{margin:0;font-weight:900;line-height:1.15;font-size:clamp(1.7rem,min(9vw,5.4vw + 1rem),4rem);letter-spacing:.01em}
h1 .ai{font-size:1.25em;background:linear-gradient(180deg,#fff 10%,var(--cyan) 90%);-webkit-background-clip:text;background-clip:text;color:transparent;filter:drop-shadow(0 0 18px rgba(46,230,255,.55))}
h1 .lsn{display:inline-block;color:var(--yel);text-shadow:0 0 24px rgba(255,214,10,.45)}
.lead{color:var(--mut);font-size:1.05rem;margin:18px 0 20px}
.lead strong{color:#fff;background:linear-gradient(transparent 62%,rgba(255,214,10,.45) 0)}
.tags{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:26px;padding:0;list-style:none}
.tags li{font-size:.85rem;font-weight:800;padding:6px 14px;border-radius:999px;background:rgba(43,107,255,.18);border:1px solid rgba(46,230,255,.35)}
.tags li.gold{background:linear-gradient(90deg,#2a2100,#3b2f00);border-color:var(--yel);color:var(--yel)}
.cta-row{display:flex;flex-wrap:wrap;gap:14px}
/* hero visual */
.visual{position:relative}
.tablet{position:relative;border-radius:22px;padding:12px;background:linear-gradient(145deg,#2a3570,#10183f);box-shadow:0 0 0 2px rgba(46,230,255,.35),0 30px 80px rgba(0,0,0,.55),0 0 60px rgba(46,230,255,.25);animation:float 6s ease-in-out infinite}
.tablet svg{display:block;width:100%;border-radius:12px;image-rendering:pixelated}
.chars{position:absolute;z-index:2;width:36%;left:-10%;bottom:-24%;filter:drop-shadow(0 10px 20px rgba(0,0,0,.4));animation:bob 3s ease-in-out infinite}
.count{position:absolute;z-index:3;right:-10px;top:-26px;display:flex;align-items:center;gap:8px;background:var(--yel);color:#1a1300;border-radius:16px;padding:8px 14px;font-weight:900;line-height:1.15;transform:rotate(4deg);box-shadow:0 8px 24px rgba(0,0,0,.35)}
.count b{font-size:2rem}.count span{font-size:.75rem}
@keyframes float{50%{transform:translateY(-10px)}}
@keyframes bob{50%{transform:translateY(-6px) rotate(-2deg)}}
.blink{animation:blink 1.4s steps(2) infinite}@keyframes blink{50%{opacity:.2}}
.jump{animation:jump 1.6s ease-in-out infinite}@keyframes jump{0%,100%{transform:translateY(0)}45%{transform:translateY(-26px)}}
/* sections */
section{padding:44px 0}
.sec-head{display:flex;align-items:end;justify-content:space-between;gap:16px;margin-bottom:22px}
h2{margin:0;font-size:clamp(1.5rem,3vw,2rem);font-weight:900;line-height:1.3}
h2 small{display:block;font-size:.75rem;color:var(--cyan);letter-spacing:.28em}
.sec-head p{margin:0;color:var(--mut);font-size:.92rem}
/* features */
.feats{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}
.feat{background:linear-gradient(180deg,rgba(43,107,255,.16),rgba(43,107,255,.05));border:1px solid rgba(46,230,255,.25);border-radius:18px;padding:20px 18px;text-align:center}
.feat .ic{font-size:2.1rem;line-height:1;display:inline-grid;place-items:center;width:64px;height:64px;border-radius:16px;background:rgba(46,230,255,.12);box-shadow:inset 0 0 0 2px rgba(46,230,255,.35),0 0 24px rgba(46,230,255,.2);margin-bottom:12px}
.feat h3{margin:0 0 6px;font-size:1.02rem;font-weight:900;color:#fff}
.feat p{margin:0;font-size:.85rem;color:var(--mut);line-height:1.6}
.feat:nth-child(3) h3{color:var(--yel)}
/* gallery */
.gallery{background:linear-gradient(180deg,transparent,rgba(11,21,80,.6) 15%,rgba(11,21,80,.6) 85%,transparent)}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:18px}
.card{display:block;text-decoration:none;border-radius:18px;overflow:hidden;background:#0d1747;border:1px solid rgba(255,255,255,.08);transition:transform .2s,box-shadow .2s,border-color .2s}
a.card:hover{transform:translateY(-6px);border-color:var(--cyan);box-shadow:0 16px 40px rgba(0,0,0,.45),0 0 30px rgba(46,230,255,.3)}
.card.more{display:none}body.show-all .card.more{display:block}
.thumb{position:relative;aspect-ratio:16/10;overflow:hidden;background:#111c55}
.thumb img,.thumb svg{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:block;transition:transform .35s}
a.card:hover .thumb img,a.card:hover .thumb svg{transform:scale(1.06)}
.thumb .new{position:absolute;top:10px;left:10px;background:var(--yel);color:#1a1300;font-weight:900;font-size:.7rem;padding:2px 10px;border-radius:999px;letter-spacing:.08em}
.thumb .play{position:absolute;inset:auto 10px 10px auto;background:rgba(5,10,42,.8);border:1px solid var(--cyan);color:#fff;font-weight:900;font-size:.78rem;padding:4px 12px;border-radius:999px;opacity:0;transform:translateY(6px);transition:.2s}
a.card:hover .play{opacity:1;transform:none}
.info{padding:12px 14px 14px}
.info h3{margin:0;font-size:1rem;font-weight:900;color:#fff;line-height:1.4;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.desc{margin:4px 0 0;font-size:.8rem;color:var(--mut);line-height:1.5;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.meta{display:flex;justify-content:space-between;gap:8px;margin:8px 0 0;font-size:.74rem;color:#7f8fc4}
.soon .thumb{display:grid;place-items:center;background:repeating-linear-gradient(45deg,#101a52 0 14px,#0d1747 14px 28px)}
.soon .thumb span{font-weight:900;letter-spacing:.2em;color:var(--cyan);font-size:.85rem;animation:blink 1.6s steps(2) infinite}
.more-btn{display:flex;margin:24px auto 0}.sp-only{display:none}
/* trust */
.trust{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}
.trust div{display:flex;gap:12px;align-items:flex-start;padding:16px 18px;border-radius:16px;background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.08)}
.trust i{font-style:normal;font-size:1.5rem;line-height:1.2}
.trust b{display:block;color:#fff;font-size:.95rem}
.trust span{font-size:.82rem;color:var(--mut);line-height:1.55;display:block}
/* cta */
.cta{position:relative;overflow:hidden;text-align:center;border-radius:28px;padding:44px 24px;background:linear-gradient(135deg,#1f47ff,#6a2bd9 60%,#b8327a);box-shadow:0 20px 60px rgba(43,107,255,.35)}
.cta:before{content:"";position:absolute;inset:0;opacity:.18;background-image:linear-gradient(#fff 2px,transparent 2px),linear-gradient(90deg,#fff 2px,transparent 2px);background-size:28px 28px;mask-image:radial-gradient(circle at 50% 120%,#000,transparent 70%);-webkit-mask-image:radial-gradient(circle at 50% 120%,#000,transparent 70%)}
.cta>*{position:relative}
.cta h2{font-size:clamp(1.35rem,3vw,1.9rem)}
.cta p{color:#e7e9ff;margin:10px 0 24px}
.cta .btn{font-size:1.1rem;padding:18px 36px}
.cta .chars-s{width:120px;display:block;margin:0 auto 10px}
footer{padding:28px 0 36px;text-align:center;color:#6f7fb4;font-size:.8rem}
footer img{height:26px;background:#fff;border-radius:8px;padding:3px 8px;vertical-align:middle;margin-bottom:8px}
/* responsive */
@media (max-width:960px){.feats,.grid{grid-template-columns:repeat(2,1fr)}.trust{grid-template-columns:1fr}}
@media (max-width:820px){.hero{padding-top:32px}.hero .wrap{grid-template-columns:1fr;gap:56px}.visual{max-width:520px;margin:0 auto;width:92%}}
@media (max-width:560px){header .wrap{gap:10px}.lesson-name{font-size:.78rem}.lesson-name small{font-size:.55rem}.logo{padding:3px 8px;height:36px}.logo img{height:26px}
  header .btn{padding:8px 14px;font-size:.78rem}.pc{display:none}
  .catch{font-size:.86rem}.lead{font-size:.95rem}
  .feats{gap:10px}.feat{padding:14px 10px}.feat .ic{width:48px;height:48px;font-size:1.6rem;margin-bottom:8px}.feat h3{font-size:.9rem;margin:0}.feat p{display:none}
  .grid{gap:12px}.info{padding:10px}.info h3{font-size:.9rem}.desc{-webkit-line-clamp:1}.meta{flex-direction:column;gap:0}
  .card.more-sp{display:none}body.show-all .card.more-sp{display:block}.sp-only{display:flex}
  .trust div{padding:12px 14px}section{padding:32px 0}.cta{padding:32px 18px}
  .sec-head{flex-direction:column;align-items:flex-start;gap:6px}.cta-row .btn{flex:1 1 100%}}
@media (max-width:400px){.wrap{padding:0 14px}.lesson-name small{display:none}.lesson-name{font-size:.72rem;white-space:normal;line-height:1.3}.logo img{height:22px}.logo{height:32px;padding:3px 6px}
  header .btn{padding:7px 10px;font-size:.72rem}.tags li{font-size:.74rem;padding:5px 10px}.catch{font-size:.8rem}}
@media (prefers-reduced-motion:reduce){*,*:before{animation:none!important;transition:none!important}}
</style>
</head>
<body>
<header><div class="wrap">
  <a class="logo" href="./" aria-label="Dスクール"><img src="assets/dschool-logo.webp" alt="D.School 新しい自分発見"></a>
  <div class="lesson-name"><small>AI GAME LESSON</small>AIゲーム開発レッスン</div>
  <a class="btn main" href="#contact"><span class="pc">申し込み・</span>体験相談</a>
</div></header>

<main>
<div class="hero"><div class="wrap">
  <div>
    <div class="catch"><b>AI</b>といっしょに、自分だけのゲームをつくろう！</div>
    <h1><span class="ai">AI</span>を使った<br>ウェブゲーム作成<br><span class="lsn">レッスン</span></h1>
    <p class="lead">プログラミングの知識がなくても大丈夫。<br>子どもの「こんなゲームを作りたい！」を、AIといっしょに<strong>本当に遊べるオリジナルゲーム</strong>に。完成した作品はWebで公開して、家族や友だちに遊んでもらえます。</p>
    <ul class="tags"><li>🎒 小中学生対象</li><li>🔰 プログラミング未経験OK</li><li class="gold">🎓 東大卒・現役システムエンジニア監修</li></ul>
    <div class="cta-row">
      <a class="btn main" href="#contact">お申し込み・体験のご相談 →</a>
      <a class="btn ghost" href="#games">🎮 生徒の作品で遊ぶ</a>
    </div>
  </div>
  <div class="visual">
    %%COUNT%%
    <div class="tablet">
      <svg viewBox="0 0 160 100" aria-label="ゲーム画面のイメージ" role="img">
        <defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1b2a8a"/><stop offset="1" stop-color="#3b7bff"/></linearGradient></defs>
        <rect width="160" height="100" fill="url(#sky)"/>
        <g fill="#fff" opacity=".85"><rect x="14" y="12" width="2" height="2" class="blink"/><rect x="40" y="22" width="2" height="2"/><rect x="72" y="8" width="2" height="2" class="blink"/><rect x="120" y="18" width="2" height="2"/><rect x="146" y="30" width="2" height="2" class="blink"/></g>
        <circle cx="132" cy="16" r="7" fill="#ffe45c"/><circle cx="135" cy="14" r="6" fill="#1b2a8a" opacity=".55"/>
        <g fill="#fff" opacity=".9"><rect x="18" y="30" width="20" height="5" rx="2"/><rect x="24" y="27" width="10" height="5" rx="2"/><rect x="96" y="36" width="22" height="5" rx="2"/><rect x="102" y="33" width="10" height="5" rx="2"/></g>
        <g><rect x="0" y="82" width="160" height="18" fill="#5b3a1e"/><rect x="0" y="80" width="160" height="4" fill="#7bd94a"/>
          <rect x="88" y="58" width="32" height="6" fill="#5b3a1e"/><rect x="88" y="56" width="32" height="3" fill="#7bd94a"/>
          <rect x="130" y="44" width="24" height="6" fill="#5b3a1e"/><rect x="130" y="42" width="24" height="3" fill="#7bd94a"/></g>
        <g class="blink"><path d="M104 46l2 4 4 .6-3 3 .8 4-3.8-2-3.8 2 .8-4-3-3 4-.6z" fill="#ffd60a"/></g>
        <path d="M142 30l2 4 4 .6-3 3 .8 4-3.8-2-3.8 2 .8-4-3-3 4-.6z" fill="#ffd60a"/>
        <path d="M70 70l2 4 4 .6-3 3 .8 4-3.8-2-3.8 2 .8-4-3-3 4-.6z" fill="#ffd60a" opacity=".9"/>
        <g class="jump" style="transform-box:fill-box"><path d="M34 80c-6 0-8-4-8-10 0-8 4-12 10-12s9 3 9 9c0 9-4 13-11 13z" fill="#c5dc4f"/><circle cx="33" cy="66" r="1.4" fill="#222"/><circle cx="40" cy="66" r="1.4" fill="#222"/><path d="M31 80l-2 4M38 80l2 4" stroke="#222" stroke-width="1.2"/></g>
        <path d="M58 80c-5 0-7-3-7-8 0-6 3-9 9-9 5 0 8 3 8 8 0 6-4 9-10 9z" fill="#f4b0bb" opacity=".95"/><circle cx="60" cy="70" r="1.3" fill="#222"/>
        <g font-family="monospace" font-size="6" font-weight="bold" fill="#fff"><text x="6" y="9">♥♥♥</text><text x="118" y="9" fill="#ffd60a">★ × 12</text></g>
        <rect x="0" y="0" width="160" height="100" fill="none" stroke="#2ee6ff" stroke-opacity=".5"/>
      </svg>
    </div>
    <img class="chars" src="assets/dschool-characters.webp" alt="">
  </div>
</div></div>

<section><div class="wrap">
  <div class="sec-head"><h2><small>FEATURES</small>このレッスンでできること</h2></div>
  <div class="feats">
    <div class="feat"><div class="ic">💡</div><h3>AIでアイデアを<br>カタチに</h3><p>頭の中の「作りたい！」を言葉にして、AIといっしょに形にします。</p></div>
    <div class="feat"><div class="ic">🧑‍💻</div><h3>コードの基礎も<br>やさしく学べる</h3><p>作りながら、プログラムのしくみに自然とふれられます。</p></div>
    <div class="feat"><div class="ic">🎮</div><h3>オリジナルの<br>ウェブゲームを制作</h3><p>キャラも、ルールも、世界観も。ぜんぶ自分で考えた作品です。</p></div>
    <div class="feat"><div class="ic">🌏</div><h3>Webで公開して<br>みんなに遊んでもらおう</h3><p>このページに作品が並びます。スマホやタブレットからすぐ遊べます。</p></div>
  </div>
</div></section>

<section class="gallery" id="games"><div class="wrap">
  <div class="sec-head"><h2><small>GALLERY</small>生徒がつくったゲーム</h2><p>クリックするとすぐに遊べます。スマホ・タブレットでもOK！</p></div>
  %%GALLERY%%
</div></section>

<section><div class="wrap">
  <div class="sec-head"><h2><small>FOR PARENTS</small>保護者の方へ　<span style="display:inline-block">安心のポイント</span></h2></div>
  <div class="trust">
    <div><i>🛡️</i><p><b>個人情報は公開しません</b><span>作品に出るのはニックネームだけ。本名・学校名・顔写真は載せません。</span></p></div>
    <div><i>✨</i><p><b>オリジナル作品だけを公開</b><span>既存のキャラクターや作品のまねはしません。自分で考える力が育ちます。</span></p></div>
    <div><i>🔒</i><p><b>安全なゲームのしくみ</b><span>作品は外部と通信しないつくり。公開前に講師とツールでチェックします。</span></p></div>
  </div>
</div></section>

<section id="contact"><div class="wrap">
  <div class="cta">
    <img class="chars-s" src="assets/dschool-characters.webp" alt="">
    <h2>レッスン受講のお申し込み・<br>体験のご相談はこちら</h2>
    <p>「うちの子にもできるかな？」というご相談も大歓迎です。<br>日程や料金などもお気軽にお問い合わせください。</p>
    <a class="btn main" href="%%CONTACT%%" target="_blank" rel="noopener">申し込み・相談フォームへ →</a>
  </div>
</div></section>
</main>

<footer><div class="wrap">
  <img src="assets/dschool-logo.webp" alt="D.School"><br>
  Dスクール AIゲーム開発レッスン　｜　© D.School
</div></footer>
</body>
</html>
"""

page = (PAGE.replace("%%GALLERY%%", gallery).replace("%%COUNT%%", count_badge)
        .replace("%%CONTACT%%", html.escape(CONTACT_URL)).replace("%%SITE%%", SITE_URL))
with open(os.path.join(root, "index.html"), "w", encoding="utf-8") as f:
    f.write(page)
print(f"index.html を作成: {len(games)}作品")
