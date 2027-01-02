#!/usr/bin/env python3
"""CFP学習ログの生成スクリプト（標準ライブラリのみ）。

    python3 _tools/build.py

_cfp/posts/*.md と _cfp/status.json から次を更新する。
  - cfp/<ファイル名>/index.html   記事ページ
  - cfp/index.html                CFPの一覧ページ
  - index.html                    トップの「CFP試験の勉強記録」欄
  - 全ページの「最近の投稿」
  - weekly/<土曜の日付>/index.html  週のまとめ（_weekly/weeks.json にある週だけ）
  - weekly/index.html             週のまとめの一覧
cfp/ と weekly/ 以下は毎回作り直すので、直接編集しない。
"""
import html
import json
import re
import shutil
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://yoko-writing.com"
TOP_COUNT = 3  # トップに出すCFP記事数
RECENT_COUNT = 5  # 「最近の投稿」の件数
RECENT_CFP_MAX = 3  # そのうちCFP記事の上限（他ジャンルを埋もれさせない）
CALLOUTS = {"mistake": "間違えたポイント", "point": "覚えること"}

# GA4の計測タグ。既存記事とトップは各HTMLに直接書いてある
GA_TAG = """    <!-- Google tag (gtag.js) -->
    <script async src="https://www.googletagmanager.com/gtag/js?id=G-46PMNZ50YY"></script>
    <script>
      window.dataLayer = window.dataLayer || [];
      function gtag(){dataLayer.push(arguments);}
      gtag('js', new Date());
      gtag('config', 'G-46PMNZ50YY');
    </script>
"""

esc = html.escape


class BuildError(Exception):
    pass


# ---------- Markdown（学習ログで使う範囲だけ） ----------

def inline(text):
    if "[[" in text:
        raise BuildError(f"Obsidianの内部リンク [[ ]] が残っています: {text}")
    if "![" in text:
        raise BuildError(f"画像は ![説明](/images/ファイル名) を1行だけで書いてください: {text}")
    out = []
    for i, part in enumerate(re.split(r"`([^`]+)`", text)):
        if i % 2:
            out.append(f"<code>{esc(part)}</code>")
            continue
        part = esc(part)
        part = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+|/[^)\s]*)\)", r'<a href="\2">\1</a>', part)
        part = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", part)
        out.append(part)
    return "".join(out)


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


BLOCK_START = re.compile(r"#{1,6} |[-*] |\d+\. |>|\|")


def markdown(lines, mistakes):
    """行のリストをHTMLにする。間違えたポイントの見出しは mistakes に追加する。"""
    out, i = [], 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
        elif m := re.match(r"(#{1,6}) (.+)", line):
            level = len(m[1])
            if level not in (2, 3):
                raise BuildError(f"見出しは ## か ### だけ使えます: {line}")
            out.append(f"<h{level}>{inline(m[2].strip())}</h{level}>")
            i += 1
        elif m := re.fullmatch(r"!\[([^\]]+)\]\((/images/[^)\s]+)\)\s*", line):
            if not (ROOT / m[2].lstrip("/")).is_file():
                raise BuildError(f"画像がありません: {m[2]}")
            out.append(f'<figure class="figure"><img src="{esc(m[2])}" alt="{esc(m[1])}" /></figure>')
            i += 1
        elif line.startswith(">"):
            block = []
            while i < len(lines) and lines[i].startswith(">"):
                block.append(re.sub(r"^> ?", "", lines[i]))
                i += 1
            m = re.match(r"\[!(\w+)\]\s*(.*)", block[0])
            if not m:
                out.append(f"<blockquote>{markdown(block, mistakes)}</blockquote>")
                continue
            kind, title = m[1].lower(), m[2].strip()
            if kind not in CALLOUTS or not title:
                raise BuildError(f"囲みは [!mistake] か [!point] で、見出しが必要です: {block[0]}")
            anchor = ""
            if kind == "mistake":
                mistakes.append(title)
                anchor = f' id="mistake-{len(mistakes)}"'
            out.append(
                f'<section class="callout callout-{kind}"{anchor}>'
                f'<p class="callout-label">{CALLOUTS[kind]}</p>'
                f"<h3>{inline(title)}</h3>\n{markdown(block[1:], mistakes)}\n</section>"
            )
        elif m := re.match(r"([-*]|\d+\.) ", line):
            ordered = m[1][0].isdigit()
            pattern = r"\d+\. (.+)" if ordered else r"[-*] (.+)"
            items = []
            while i < len(lines) and (m := re.match(pattern, lines[i])):
                items.append(f"<li>{inline(m[1])}</li>")
                i += 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>{''.join(items)}</{tag}>")
        elif line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append(cells(lines[i]))
                i += 1
            if len(rows) < 2 or not all(re.fullmatch(r":?-+:?", c) for c in rows[1]):
                raise BuildError(f"表の2行目に区切り行 |---| が必要です: {line}")
            head = "".join(f"<th>{inline(c)}</th>" for c in rows[0])
            body = "".join(
                "<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in rows[2:]
            )
            out.append(
                f'<div class="table-scroll"><table><thead><tr>{head}</tr></thead>'
                f"<tbody>{body}</tbody></table></div>"
            )
        elif re.match(r"\s+([-*]|\d+\.) ", line):
            raise BuildError(f"入れ子のリストには対応していません: {line}")
        else:
            para = []
            while i < len(lines) and lines[i].strip() and not BLOCK_START.match(lines[i]):
                para.append(lines[i].strip())
                i += 1
            if not para:
                raise BuildError(f"解釈できない行です: {line}")
            out.append(f"<p>{'<br>'.join(inline(p) for p in para)}</p>")
    return "\n".join(out)


# ---------- 読み込み ----------

def load_post(path, subjects):
    m = re.fullmatch(r"(\d{4}-\d{2}-\d{2})-[a-z0-9-]+", path.stem)
    if not m:
        raise BuildError("ファイル名は YYYY-MM-DD-英小文字.md にしてください")
    try:
        date.fromisoformat(m[1])
    except ValueError:
        raise BuildError(f"存在しない日付です: {m[1]}") from None
    fm = re.match(r"---\n(.*?)\n---\n(.*)", path.read_text(encoding="utf-8"), re.S)
    if not fm:
        raise BuildError("先頭に --- で囲んだ項目（title, subject, description）が必要です")
    meta = {}
    for line in fm[1].splitlines():
        key, sep, value = line.partition(":")
        if sep:
            meta[key.strip()] = value.strip().strip("\"'")
    for key in ("title", "subject", "description"):
        if not meta.get(key):
            raise BuildError(f"{key} がありません")
    if meta["subject"] not in subjects:
        raise BuildError(f"subject は {' / '.join(subjects)} のどれかにしてください")
    if not meta.get("order", "1").isdigit():
        raise BuildError("order は数字にしてください（同じ日の何本目か）")
    mistakes = []
    body = markdown(fm[2].splitlines(), mistakes)
    return {
        **{k: meta[k] for k in ("title", "subject", "description")},
        "date": m[1],
        "order": int(meta.get("order", "1")),
        "url": f"/cfp/{path.stem}/",
        "slug": path.stem,
        "body": body,
        "mistakes": mistakes,
    }


def load_other_posts(top):
    """既存記事はトップの手書きカードを一覧の元データにする。"""
    found = re.findall(
        r'<article class="post-card"><div class="post-meta">.*?datetime="([\d-]+)".*?'
        r'<h2 class="post-title">(.*?)</h2><a class="post-link" href="/?([^"]+)"',
        top,
    )
    if not found:
        raise BuildError("index.html から既存記事を読み取れません")
    posts = [{"date": d, "title": html.unescape(t), "url": "/" + u} for d, t, u in found]
    return sorted(posts, key=lambda p: p["date"], reverse=True)


# ---------- 部品 ----------

def recent_items(cfp, others, current):
    cfp = [p for p in cfp if p["url"] != current][:RECENT_CFP_MAX]
    others = [p for p in others if p["url"] != current]
    # 日付順に選ぶ。同日の場合は元の並びを保つ
    picked = sorted(cfp + others, key=lambda p: p["date"], reverse=True)[:RECENT_COUNT]
    return "".join(
        f'            <li><a href="{p["url"]}">{esc(p["title"])}</a></li>\n' for p in picked
    )


def time_tag(p):
    return f'<time datetime="{p["date"]}">{p["date"].replace("-", ".")}</time>'


def card(p, heading):
    return (
        f'        <article class="post-card"><div class="post-meta">'
        f'<span class="category-badge">CFP・{esc(p["subject"])}</span>{time_tag(p)}</div>'
        f'<{heading} class="post-title"><a href="{p["url"]}">{esc(p["title"])}</a></{heading}>'
        f'<p class="post-excerpt">{esc(p["description"])}</p></article>\n'
    )


def page(title, description, url, og_type, main, recent):
    return f"""<!doctype html>
<html lang="ja">
  <head>
    <meta charset="UTF-8" />
{GA_TAG}    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>{esc(title)} | YOKO-writing</title>
    <meta name="description" content="{esc(description)}" />
    <link rel="canonical" href="{SITE}{url}" />
    <meta property="og:type" content="{og_type}" />
    <meta property="og:site_name" content="YOKO-writing" />
    <meta property="og:title" content="{esc(title)}" />
    <meta property="og:description" content="{esc(description)}" />
    <meta property="og:url" content="{SITE}{url}" />
    <link rel="stylesheet" href="/css/article.css" />
    <link rel="stylesheet" href="/css/cfp.css" />
  </head>
  <body>
    <header class="site-header">
      <div class="container site-header-inner">
        <p class="site-title"><a href="/"><span>YOKO</span>-writing</a></p>
        <p class="site-subtitle">副業webライターヨウスケ</p>
      </div>
    </header>

    <main class="container layout">
{main}
      <aside class="sidebar" aria-label="サイドバー">
        <section class="widget" aria-label="最近の投稿">
          <h2>最近の投稿</h2>
          <ul class="widget-list">
{recent}          </ul>
        </section>
      </aside>
    </main>

    <footer class="site-footer">
      <div class="container">
        <p>&copy; 2026 YOKO-writing. All rights reserved.</p>
      </div>
    </footer>
  </body>
</html>
"""


def post_main(p, older, newer):
    links = '          <a href="/cfp/">CFP®試験の勉強記録 一覧</a>\n'
    if older:
        links = f'          <a href="{older["url"]}">&larr; 前の記録：{esc(older["title"])}</a>\n' + links
    if newer:
        links += f'          <a href="{newer["url"]}">次の記録：{esc(newer["title"])} &rarr;</a>\n'
    return f"""      <article class="article-card" aria-label="ブログ記事">
        <div class="post-meta">
          <span class="category-badge">CFP・{esc(p["subject"])}</span>
          {time_tag(p)}
        </div>
        <h1 class="article-title">{esc(p["title"])}</h1>
        <div class="article-body">
{p["body"]}
        </div>
        <p class="note">CFP®資格審査試験に向けた個人の学習記録です。制度や税率は記事の日付時点のもので、正確さは保証できません。実際の判断には公的機関の最新情報をご確認ください。</p>
        <nav class="pager" aria-label="前後の記事リンク">
{links}        </nav>
      </article>
"""


def index_main(posts, status):
    marks = {"合格": "passed", "勉強中": "active"}
    rows = "".join(
        f'          <li><span>{esc(s["name"])}</span>'
        f'<span class="status status-{marks.get(s["status"], "todo")}">{esc(s["status"])}</span></li>\n'
        for s in status["subjects"]
    )
    groups = ""
    for s in status["subjects"]:
        items = "".join(
            f'            <li><a href="{p["url"]}#mistake-{n}">{inline(title)}</a> {time_tag(p)}</li>\n'
            for p in posts if p["subject"] == s["key"]
            for n, title in enumerate(p["mistakes"], 1)
        )
        if items:
            groups += (
                f'          <h3>{esc(s["name"])}</h3>\n'
                f'          <ul class="mistake-list">\n{items}          </ul>\n'
            )
    if groups:
        groups = (
            '        <section class="article-card">\n'
            "          <h2>間違えたポイントまとめ</h2>\n"
            f"{groups}        </section>\n"
        )
    logs = "".join(card(p, "h3") for p in posts) or "        <p>最初の記録を準備中です。</p>\n"
    return f"""      <div class="cfp-index">
        <section class="article-card">
          <h1 class="article-title">CFP®試験の勉強記録</h1>
          <p>{esc(status["goal"])}間違えたポイントを中心に、日々の学習を記録しています。</p>
          <ul class="subject-list">
{rows}          </ul>
        </section>
{groups}        <h2 class="section-title">学習ログ</h2>
{logs}      </div>
"""


def replace_once(text, pattern, new, where):
    text, n = re.subn(pattern, lambda m: m[1] + new + m[2], text, flags=re.S)
    if n != 1:
        raise BuildError(f"{where}: 差し込み位置が見つかりません（{n}件）")
    return text


# ---------- 週のまとめ ----------

def load_week(saturday, posts, others):
    """日曜〜土曜の記事を古い順に集める。記事がない週は None。"""
    end = date.fromisoformat(saturday)
    if end.weekday() != 5:
        raise BuildError(f"weeks.json: 土曜の日付ではありません: {saturday}")
    start = end - timedelta(days=6)
    in_week = [p for p in (others + posts)[::-1] if start.isoformat() <= p["date"] <= saturday]
    in_week.sort(key=lambda p: p["date"])  # 同じ日の中では書いた順のまま
    if not in_week:
        return None
    label = "学習" if all("subject" in p for p in in_week) else "更新"
    return {
        "date": saturday,
        "url": f"/weekly/{saturday}/",
        "title": f"今週の{label}まとめ（{start.month}/{start.day}〜{end.month}/{end.day}）",
        "description": f"{start.year}年{start.month}月{start.day}日から{end.month}月{end.day}日までに書いた"
                       f"{len(in_week)}本の記事のまとめです。",
        "posts": in_week,
    }


def week_card(w, heading):
    return (
        f'        <article class="post-card"><div class="post-meta">'
        f'<span class="category-badge">週のまとめ</span>{time_tag(w)}</div>'
        f'<{heading} class="post-title"><a href="{w["url"]}">{esc(w["title"])}</a></{heading}>'
        f'<p class="post-excerpt">{esc(w["description"])}</p></article>\n'
    )


def week_main(w):
    items = "".join(
        f'          <h3><a href="{p["url"]}">{esc(p["title"])}</a></h3>\n'
        + (f'          <p>{esc(p["description"])}</p>\n' if "description" in p else "")
        for p in w["posts"]
    )
    mistakes = "".join(
        f'            <li><a href="{p["url"]}#mistake-{n}">{inline(title)}</a></li>\n'
        for p in w["posts"] for n, title in enumerate(p.get("mistakes", []), 1)
    )
    if mistakes:
        mistakes = (
            "          <h2>今週間違えたポイント</h2>\n"
            f'          <ul class="mistake-list">\n{mistakes}          </ul>\n'
        )
    return f"""      <article class="article-card" aria-label="週のまとめ">
        <div class="post-meta">
          <span class="category-badge">週のまとめ</span>
          {time_tag(w)}
        </div>
        <h1 class="article-title">{esc(w["title"])}</h1>
        <div class="article-body">
          <p>今週は{len(w["posts"])}本の記事を書きました。</p>
{mistakes}          <h2>今週の記事</h2>
{items}        </div>
        <nav class="pager" aria-label="週のまとめのリンク">
          <a href="/weekly/">週のまとめ 一覧</a>
        </nav>
      </article>
"""


# ---------- 実行 ----------

def main():
    status = json.loads((ROOT / "_cfp/status.json").read_text(encoding="utf-8"))
    subjects = [s["key"] for s in status["subjects"]]

    posts = []
    for path in sorted((ROOT / "_cfp/posts").glob("*.md"), reverse=True):
        try:
            posts.append(load_post(path, subjects))
        except BuildError as e:
            raise BuildError(f"{path.name}: {e}") from None
    posts.sort(key=lambda p: (p["date"], p["order"]), reverse=True)

    top_path = ROOT / "index.html"
    top = top_path.read_text(encoding="utf-8")
    start, end = r"(<!-- cfp:start[^>]*-->\n)", r"( *<!-- cfp:end -->)"
    top = replace_once(top, f"{start}.*?{end}", "", "index.html")
    others = load_other_posts(top)

    saturdays = json.loads((ROOT / "_weekly/weeks.json").read_text(encoding="utf-8"))
    weeks = [w for s in sorted(set(saturdays), reverse=True) if (w := load_week(s, posts, others))]

    # 全ページ分を組み立ててから書き込む（途中のエラーで半端に更新しない）
    writes = {}
    if posts:
        block = (
            '        <div class="section-head"><h2>CFP®試験の勉強記録</h2>'
            '<a class="post-link" href="/cfp/">すべて見る</a></div>\n'
            + "".join(card(p, "h3") for p in posts[:TOP_COUNT])
            + (week_card(weeks[0], "h3") if weeks else "")
            + '        <div class="section-head"><h2>サッカー・企業分析</h2></div>\n'
        )
        top = replace_once(top, f"{start}{end}", block, "index.html")
    recent_re = r'(aria-label="最近の投稿">.*?<ul class="widget-list">\n).*?( *</ul>)'
    writes[top_path] = replace_once(top, recent_re, recent_items(posts, others, "/"), "index.html")
    for p in others:
        path = ROOT / p["url"].strip("/") / "index.html"
        writes[path] = replace_once(
            path.read_text(encoding="utf-8"), recent_re, recent_items(posts, others, p["url"]), p["url"]
        )

    for i, p in enumerate(posts):
        newer = posts[i - 1] if i else None
        older = posts[i + 1] if i + 1 < len(posts) else None
        writes[ROOT / "cfp" / p["slug"] / "index.html"] = page(
            p["title"], p["description"], p["url"], "article",
            post_main(p, older, newer), recent_items(posts, others, p["url"]),
        )
    writes[ROOT / "cfp/index.html"] = page(
        "CFP®試験の勉強記録",
        "CFP®資格審査試験の学習ログ。間違えたポイントを課目別にまとめています。",
        "/cfp/", "website", index_main(posts, status), recent_items(posts, others, "/cfp/"),
    )

    for w in weeks:
        writes[ROOT / "weekly" / w["date"] / "index.html"] = page(
            w["title"], w["description"], w["url"], "article",
            week_main(w), recent_items(posts, others, w["url"]),
        )
    if weeks:
        cards = "".join(week_card(w, "h2") for w in weeks)
        writes[ROOT / "weekly/index.html"] = page(
            "週のまとめ", "その週に書いた記事と、間違えたポイントのまとめです。", "/weekly/", "website",
            '      <div class="cfp-index">\n        <h1 class="article-title">週のまとめ</h1>\n'
            f"{cards}      </div>\n",
            recent_items(posts, others, "/weekly/"),
        )

    shutil.rmtree(ROOT / "cfp", ignore_errors=True)
    shutil.rmtree(ROOT / "weekly", ignore_errors=True)
    for path, text in writes.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    print(f"完了: CFP記事 {len(posts)}本 / 既存記事 {len(others)}本 / 週のまとめ {len(weeks)}本")


if __name__ == "__main__":
    try:
        main()
    except BuildError as e:
        sys.exit(f"エラー: {e}")
