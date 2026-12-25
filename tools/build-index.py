#!/usr/bin/env python3
"""state/map.json から、公開ページを作り直す。

  index.html         … トップページ（主役は生徒の作品ギャラリー）
  lesson/index.html  … レッスン紹介ページ（申し込み・体験相談の窓口もここ）
  lp/a・lp/b・lp/c    … 保護者向けレッスン紹介LPの候補3案（比較検討中。lp/index.html が見比べ用の入口）

見た目は tools/templates/*.html と assets/site.css（LPは assets/lp-a.css などの案ごとのCSS）にある。
文章を直すときはそちらを編集する。料金・日時などLPに出す情報は、下の LESSON_INFO にまとめてある。

使い方（リポジトリ内で実行）:
  python3 tools/build-index.py            # ページを作る
  python3 tools/build-index.py --thumbs   # 画像のない作品のサムネイルも作る（Chromeが必要）

map.json の形（path と title は必須、ほかは任意）:
  { "<artifactのslug>": {
      "path":   "games/kaihatsuchu/hoshi-atsume/2026-12/index.html",
      "title":  "[GL-s01] ほしあつめ",
      "author": "ほしのこ",              # 任意: ニックネーム（本名は入れない）
      "desc":   "ながれぼしを集めるゲーム",  # 任意: ひとこと紹介
      "thumb":  "games/kaihatsuchu/hoshi-atsume/2026-12/thumb.png",  # 任意: サムネイル画像
      "pickup": true                     # 任意: トップの「ピックアップ」に大きく出す
  }, ... }

- 公開されているファイル（path が実在するもの）だけを一覧に載せる。
- サムネイルは thumb の指定 → 作品フォルダの thumb.png/.jpg/.webp の順で探し、
  なければタイトルから自動で表紙をえがく。
- desc がなければ、作品HTMLの <meta name="description"> を使う。
- 一覧は新しい月が先。map.json であとに追加された作品ほど前に並ぶ。
- ピックアップは pickup: true の作品（複数なら一番新しいもの）。なければ最新作。
- 「NEW」と「◯月の新作」は、いちばん新しい月の作品に付く。ただし実行した日から見て
  今月・先月の作品がなければ付けない（NEW_MONTHS で変更できる）。
- ページのデザイン・文章は templates 側にあるので、作品を追加して何度実行しても
  変わるのは作品一覧・ピックアップ・数字の部分だけ。
- --thumbs で作ったサムネイルは作り直さない。作品を大きく直して撮り直したいときは
  その作品フォルダの thumb.png を消してから --thumbs で実行する。

TODO（将来構想）:
- レッスン紹介ページに「レッスンの様子」の写真・動画を流すセクションを作る。
  差し込み位置は tools/templates/lesson.html の %%SCENES%%（「できること」のすぐ下）。
  素材は assets/scenes/ に置き、ここで読み込んで並べる想定（今は空のまま出している）。
  生徒が写る場合は、顔がわからないもの・保護者の掲載許可があるものだけを使う（RULES.md の個人情報ルール）。
- 申し込み・体験相談の正式なURLに差し替える（下の CONTACT_URL を参照）。
"""
import datetime, glob, hashlib, html, json, os, re, shutil, subprocess, sys, tempfile

# ── ページ設定（変更はここだけ）───────────────────────────
# TODO: 申し込み・体験相談の正式なURLに差し替える。
#   今は仮で「2026冬休み単発講座申込みフォーム」（チラシのQRコードの行き先）を使っている。
#   通常の受講申し込み・体験相談の窓口が決まったら、ここを書き換えて build-index.py を実行する。
#   申し込みと体験相談で行き先を分ける場合は、ボタンも2つに分ける。
CONTACT_URL = ("https://docs.google.com/forms/d/e/"
               "1FAIpQLSdlEe5HzKVIwI1Av0XOqPc0uOc0cKUVL1q1XkpUlsgJ7siCSw/viewform")
SITE_URL = "https://dschool-lesson.github.io/Dschool_AI_game_lesson/"
FIRST_VISIBLE = 12  # トップで「もっと見る」の前に見せる作品数（スマホは FIRST_VISIBLE_SP）
FIRST_VISIBLE_SP = 8
LESSON_PREVIEW = 4  # レッスン紹介ページに出す最新作の数
NEW_MONTHS = 2  # 「NEW」「◯月の新作」を出す期間（今月＋先月）。それより古い作品だけなら出さない

# ── 保護者向けLP（lp/a・lp/b・lp/c）に出す情報 ─────────────────
# TODO: 【仮】と付いているものは、まだ決まっていない仮の内容。決まったらここだけ書き換えて
#   build-index.py を実行すると、3案すべてのLPに反映される。
LESSON_INFO = {
    "PRICE": "【仮】月額 ○,○○○円（税込）",
    "SCHEDULE": "【仮】毎週○曜日 ○○:○○〜○○:○○（月○回）",
    "PLACE": "【仮】Dスクール ○○教室（○○駅 徒歩○分）",
    "CAPACITY": "【仮】1クラス ○名まで",
    "ITEMS": "【仮】なし（タブレットは教室で用意します）",
    "TRIAL": "【仮】体験レッスン 約○○分・無料",
    "TEACHER_NAME": "【仮】講師名",
    "TEACHER_MSG": ("【仮】ここに講師からのメッセージが入ります。なぜこのレッスンを始めたのか、"
                    "子どもたちに何を持ち帰ってほしいのかを、3〜4行で。"),
}
# TODO: LINE公式アカウントの友だち追加URL。空のあいだはLPのボタンが「準備中」表示になる。
LINE_URL = ""
# 写真は assets/photos/ に置くと自動で差し替わる（なければ【仮】の枠を出す）:
#   lesson.jpg … レッスン風景 ／ teacher.jpg … 講師の写真（.jpg .jpeg .png .webp のどれか）
#   生徒が写る場合は、顔がわからないもの・保護者の掲載許可があるものだけを使う。
LP_PAGES = ("a", "b", "c")
LP_PREVIEW = 3  # LPに出す作品の数（生徒の作品が足りない間は、講師の見本で補う）
# 講師がつくった見本のゲーム。生徒の作品ではないので map.json には入れず、「見本」と明記して出す。
SAMPLE = {"path": "sample/hoshi-catch/index.html", "name": "ほしキャッチ",
          "desc": "そらからふってくる ほしを、かごでキャッチ！くろいくもは よけよう。"}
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
    sid = m.group(1) if m else (parts[2] if len(parts) > 2 else "")
    name = (m.group(2) if m else v.get("title", "")).strip() or "（なまえなし）"
    month = next((x for x in parts if re.fullmatch(r"\d{4}-\d{2}", x)), "")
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
                      thumb=thumb, desc=desc, author=(v.get("author") or "").strip(),
                      pickup=bool(v.get("pickup"))))

games.sort(key=lambda g: (g["month"], g["order"]), reverse=True)
latest = games[0]["month"] if games else ""
# 新作の作品が途切れても古い作品に NEW が付き続けないよう、作った日（日本時間）から見て
# NEW_MONTHS か月以内の月だけを「新作」として扱う
_today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))
_y, _m = _today.year, _today.month - (NEW_MONTHS - 1)
while _m < 1:
    _y, _m = _y - 1, _m + 12
fresh = latest if latest >= f"{_y:04d}-{_m:02d}" else ""
e = html.escape


def month_label(mo):
    m = re.match(r"(\d{4})-(\d{2})", mo)
    return f"{m.group(1)}年{int(m.group(2))}月" if m else mo


def art(g, P):
    a = cover_svg(g["name"])
    if g["thumb"]:
        a += f'<img src="{e(P + g["thumb"])}" alt="" loading="lazy" onerror="this.remove()">'
    return a


def who(g):
    return f'つくった人：{e(g["author"])}' if g["author"] else f'生徒 {e(g["sid"])}'


def card(g, P, extra=""):
    new = '<span class="new">NEW</span>' if fresh and g["month"] == fresh else ""
    desc = f'<p class="desc">{e(g["desc"])}</p>' if g["desc"] else ""
    return (f'<a class="card{extra}" href="{e(P + g["url"])}" data-month="{e(g["month"])}">'
            f'<div class="thumb">{art(g, P)}{new}<span class="play">▶ あそぶ</span></div>'
            f'<div class="info"><h3>{e(g["name"])}</h3>{desc}'
            f'<p class="meta"><span>{who(g)}</span><span>{e(month_label(g["month"]))}</span></p>'
            f'</div></a>')


SOON = ('<div class="grid">' + '<div class="card soon"><div class="thumb">'
        '<span>COMING SOON</span></div><div class="info"><h3>？？？</h3>'
        '<p class="meta"><span>第1号の作品、まもなく公開！</span></p></div></div>' * 4 + '</div>')


def grid(items, P, first=None, first_sp=None):
    if not items:
        return SOON
    out = []
    for i, g in enumerate(items):
        extra = ""
        if first is not None:
            extra = " more" if i >= first else (" more-sp" if i >= first_sp else "")
        out.append(card(g, P, extra))
    h = f'<div class="grid">{"".join(out)}</div>'
    if first is not None and len(items) > first_sp:
        pc_only = "" if len(items) > first else " sp-only"
        h += (f'<button class="btn ghost more-btn{pc_only}" type="button" '
              f'onclick="document.body.classList.add(\'show-all\');this.remove()">'
              f'もっと見る（全{len(items)}本）</button>')
    return h


def sample_ok():
    return os.path.isfile(os.path.join(root, SAMPLE["path"]))


def sample_art(P):
    a = cover_svg(SAMPLE["name"])
    gdir = os.path.dirname(SAMPLE["path"])
    t = next((f"{gdir}/{t}" for t in THUMB_EXTS if os.path.isfile(os.path.join(root, gdir, t))), "")
    if t:
        a += f'<img src="{e(P + t)}" alt="" loading="lazy" onerror="this.remove()">'
    return a


def spotlight(P):
    if not games and sample_ok():
        return (f'<a class="spot" href="{e(P + os.path.dirname(SAMPLE["path"]))}/">'
                f'<div class="thumb">{sample_art(P)}</div><div class="spot-info">'
                f'<p class="spot-label">SAMPLE</p><h2>{e(SAMPLE["name"])}</h2>'
                f'<p class="desc">生徒の作品 第1号は、いま制作中です。それまで、講師がつくった見本で遊んでみてください。</p>'
                f'<p class="meta"><span>講師がつくった見本</span></p>'
                f'<span class="btn main">▶ あそんでみる</span></div></a>')
    if not games:
        return (f'<div class="spot empty"><div class="thumb"><img class="spot-chars" '
                f'src="{P}assets/dschool-characters.webp" alt=""></div><div class="spot-info">'
                f'<p class="spot-label">COMING SOON</p><h2>第1号の作品、<br>まもなく公開！</h2>'
                f'<p class="desc">いま、生徒たちがAIといっしょに制作中です。おたのしみに！</p></div></div>')
    g = next((x for x in games if x["pickup"]), games[0])
    label = "NEW ARRIVAL" if not g["pickup"] and fresh and g["month"] == fresh else "PICK UP"
    desc = f'<p class="desc">{e(g["desc"])}</p>' if g["desc"] else ""
    return (f'<a class="spot" href="{e(P + g["url"])}"><div class="thumb">{art(g, P)}</div>'
            f'<div class="spot-info"><p class="spot-label">{label}</p><h2>{e(g["name"])}</h2>{desc}'
            f'<p class="meta"><span>{who(g)}</span><span>{e(month_label(g["month"]))}</span></p>'
            f'<span class="btn main">▶ あそんでみる</span></div></a>')


def stats():
    if not games:
        return '<ul class="stats"><li>🚀 第1号の作品、制作中！</li></ul>'
    # 共同作品は「・」で区切って1人ずつ数える
    creators = len({n for g in games for n in (g["author"] or g["sid"]).split("・") if n})
    new = ""
    if fresh:
        n_new = sum(1 for g in games if g["month"] == fresh)
        new = f'<li><b>{n_new}</b>本 {e(month_label(fresh))}の新作</li>'
    return (f'<ul class="stats"><li><b>{len(games)}</b>本 公開中</li>'
            f'<li><b>{creators}</b>人の<br class="sp">クリエイター</li>{new}</ul>')


def month_filter():
    months = sorted({g["month"] for g in games if g["month"]}, reverse=True)
    if len(months) < 2:
        return ""
    chips = "".join(f'<button class="chip" type="button" data-m="{e(m)}">{e(month_label(m))}</button>'
                    for m in months)
    return ('<div class="chips"><button class="chip on" type="button" data-m="">すべて</button>'
            f'{chips}</div><script>document.querySelectorAll(".chip").forEach(b=>b.onclick=()=>{{'
            'document.querySelectorAll(".chip").forEach(x=>x.classList.toggle("on",x===b));'
            'const m=b.dataset.m;document.body.classList.toggle("filtering",!!m);'
            'document.querySelectorAll("#games .card").forEach(c=>c.hidden=!!m&&c.dataset.month!==m)})'
            '</script>')


def render(template, out, P, fills):
    with open(os.path.join(root, "tools", "templates", template), encoding="utf-8") as f:
        page = f.read()
    fills = dict(fills, P=P, SITE=SITE_URL, CONTACT=html.escape(CONTACT_URL))
    for k, v in fills.items():
        page = page.replace(f"%%{k}%%", v)
    left = re.findall(r"%%[A-Z_]+%%", page)
    if left:
        sys.exit(f"{template}: 未処理の差し込み {left}")
    os.makedirs(os.path.dirname(os.path.join(root, out)), exist_ok=True)
    with open(os.path.join(root, out), "w", encoding="utf-8") as f:
        f.write(page)


render("top.html", "index.html", "", {
    "STATS": stats(), "SPOTLIGHT": spotlight(""), "FILTER": month_filter(),
    "GALLERY": grid(games, "", FIRST_VISIBLE, FIRST_VISIBLE_SP)})
render("lesson.html", "lesson/index.html", "../", {
    "COUNT": (f'<div class="count"><b>{len(games)}</b><span>本のゲームが<br>公開中！</span></div>'
              if games else ""),
    "SCENES": "",  # TODO: レッスンの様子（写真・動画）。冒頭の TODO を参照
    "GALLERY": grid(games[:LESSON_PREVIEW], "../")})


# ── 保護者向けLP（候補3案）────────────────────────────────
def photo(P, key, alt, label):
    """assets/photos/<key>.* があればその写真、なければ【仮】の枠。"""
    for ext in (".jpg", ".jpeg", ".png", ".webp"):
        if os.path.isfile(os.path.join(root, "assets", "photos", key + ext)):
            return f'<img class="photo" src="{P}assets/photos/{key}{ext}" alt="{e(alt)}" loading="lazy">'
    return (f'<div class="photo ph" role="img" aria-label="{e(alt)}（準備中）">'
            f'<span>【仮】{e(label)}</span></div>')


def line_button():
    if LINE_URL:
        return (f'<a class="btn btn-line" href="{e(LINE_URL)}" target="_blank" rel="noopener">'
                f'LINEで相談する</a>')
    return '<span class="btn btn-line is-soon">LINEで相談（準備中）</span>'


def work(href, art_html, tag, name, desc, meta):
    desc = f'<p class="work-desc">{e(desc)}</p>' if desc else ""
    return (f'<a class="work" href="{e(href)}"><div class="work-thumb">{art_html}'
            f'<span class="work-play">あそぶ</span></div><div class="work-body">'
            f'<p class="work-tag">{e(tag)}</p><h3>{e(name)}</h3>{desc}'
            f'<p class="work-meta">{meta}</p></div></a>')


def lp_works(P):
    """最新の生徒作品。LP_PREVIEW 本に足りない間は、講師の見本を「見本」と明記して添える。"""
    cards = [work(P + g["url"], art(g, P), "生徒の作品", g["name"], g["desc"],
                  f'{who(g)}　{e(month_label(g["month"]))}') for g in games[:LP_PREVIEW]]
    if len(cards) < LP_PREVIEW and sample_ok():
        cards.append(work(P + os.path.dirname(SAMPLE["path"]) + "/", sample_art(P), "講師がつくった見本",
                          SAMPLE["name"], SAMPLE["desc"], "まずは、どんなゲームができるのか遊んでみてください"))
    note = "" if games else ('<p class="works-note">生徒の作品 第1号は、ただいま制作中です。'
                             '公開されたら、ここに並びます。</p>')
    return f'<div class="works n{len(cards)}">{"".join(cards)}</div>{note}'


for v in LP_PAGES:
    P = "../../"
    render(f"lp-{v}.html", f"lp/{v}/index.html", P, dict(
        {k: e(val) for k, val in LESSON_INFO.items()},
        LINE=line_button(), WORKS=lp_works(P),
        PHOTO_SCENE=photo(P, "lesson", "レッスンの様子", "レッスン風景の写真"),
        PHOTO_TEACHER=photo(P, "teacher", "講師の写真", "講師の写真")))
render("lp-index.html", "lp/index.html", "../", {})
print(f"index.html・lesson/index.html・lp/（{'・'.join(LP_PAGES)}）を作成: {len(games)}作品")
