# YOKO-writing サイト管理メモ

最終更新: 2026年12月30日

---

## 利用サービス一覧

| サービス | 用途 | URL/備考 |
|---------|------|---------|
| GitHub | ソースコード管理・ホスティング | https://github.com/yyosuke31/yoko-writing |
| GitHub Pages | サイト公開（静的HTML） | main ブランチから自動デプロイ |
| ムームードメイン | ドメイン管理 | yoko-writing.com（自動更新設定を要確認） |
| Google アナリティクス（GA4） | アクセス解析 | 測定ID: G-46PMNZ50YY。全ページの `<head>` にタグを設置（CFPページは `_tools/build.py` の `GA_TAG`） |
| ~~ロリポップ~~ | ~~旧WordPressサーバー~~ | 2027/02/16 契約終了（解約済み） |
| ~~Vercel~~ | ~~旧ホスティング~~ | 削除済み |

---

## ドメイン・DNS設定（ムームードメイン）

ドメイン: `yoko-writing.com`

| サブドメイン | 種別 | 内容 |
|------------|------|------|
| (空欄) | A | 185.199.108.153 |
| (空欄) | A | 185.199.109.153 |
| (空欄) | A | 185.199.110.153 |
| (空欄) | A | 185.199.111.153 |
| www | CNAME | yyosuke31.github.io. |

---

## ローカル環境

| 項目 | パス |
|------|------|
| 作業ディレクトリ | ~/Desktop/yoko-blog-deploy |
| Git リモート | https://github.com/yyosuke31/yoko-writing.git |
| ブランチ | main |

### 更新手順

```bash
cd ~/Desktop/yoko-blog-deploy
# ファイルを編集後
git add -A
git commit -m "変更内容"
git push
```

push後、GitHub Pagesが自動で再デプロイ（通常1〜2分）

---

## CFP学習ログの更新

記事の元データは `_cfp/posts/*.md`、課目の進捗は `_cfp/status.json`。`cfp/` 以下は自動生成なので直接編集しない。

1. Claude Code にObsidianのメモを貼り、「CFPの記事にして」と頼む（書き方のルールは `.claude/skills/cfp-post/SKILL.md`）
2. 内容を確認して `main` にpushすると公開

手で直す場合は `_cfp/posts/` のMarkdownを編集し、`python3 _tools/build.py` を実行してからコミットする。
記事ページ、`/cfp/`、トップのCFP欄、全ページの「最近の投稿」がまとめて更新される。

**このリポジトリは公開。** 生メモは `_memo/`（git管理外）に置き、コミットしない。
サッカーなどの記事を手で追加するときは、トップに記事カードを足してからビルドすると「最近の投稿」に反映される。

---

## CFP学習トラッカー（/tracker/）

自分専用のページ。ログインした本人の記録だけをSupabaseから読み書きする。検索には出ない設定（noindex）で、ブログからはリンクしない。

| ファイル | 役割 |
|---|---|
| `tracker/index.html` | 画面 |
| `tracker/db.js` | ログインと保存 |
| `tracker/config.js` | SupabaseのURLとPublishable key（公開してよい値だけ） |
| `tracker/supabase-2.120.0.js` | supabase-js（MITライセンス）をそのまま置いたもの |
| `_tracker/schema.sql` | 保存先の表とアクセス制限。SupabaseのSQL Editorで1回実行する |

- **Secret keyとパスワードは、このリポジトリに書かない。**
- 問題集の一覧、メモ、バックアップのファイルもコミットしない。データはSupabaseにだけ置く。
- Supabaseの無料プランは、1週間ほど使わないとプロジェクトが停止する。開けなくなったら、Supabaseの管理画面で再開する。
- 停止が長引くと再開できなくなるので、「データ」→「バックアップを保存」でときどき手元に残す。

---

## 週のまとめ記事（自動公開）

毎週土曜20時ごろ（日本時間）に、日曜〜土曜の日付の記事をまとめた `/weekly/土曜の日付/` を自動で公開する。

- 動かす設定は `.github/workflows/weekly.yml`、プログラムは `_tools/weekly.py`。`main` に入っているときだけ動く
- 記事がない週は休む
- 公開した週は `_weekly/weeks.json` に記録される。取り消すときは日付を消して `python3 _tools/build.py` を実行し、pushする
- `weekly/` 以下は自動生成なので直接編集しない
- 自動で `main` が更新されるので、手元で編集する前に `git pull` する
- リポジトリの更新が60日ないと自動実行は止まる。GitHubのActions画面から再開できる
- 止めたいときも、Actions画面でこのワークフローを無効にする

---

## リポジトリのファイル構成

```
yoko-blog-deploy/
├── CNAME                          # 独自ドメイン設定（yoko-writing.com）
├── index.html                     # トップページ（記事一覧）
├── blog.html                      # ブログページ（未使用）
├── css/
│   ├── article.css                # 全記事共通のCSS
│   └── cfp.css                    # CFP学習ログ用のCSS
├── _cfp/                          # CFP記事の元データ（サイトには出ない）
├── tracker/                       # 自分用のCFP学習トラッカー
├── _tracker/schema.sql            # トラッカーの保存先の定義（サイトには出ない）
├── _tools/build.py                # CFP記事の生成スクリプト
├── cfp/                           # 自動生成されたCFPページ
├── _weekly/weeks.json            # まとめ記事を公開した週の記録
├── weekly/                        # 自動生成された週のまとめ
├── images/                        # アイキャッチ画像
│   ├── Cover.jpg                  # article-history_arsenal用
│   ├── Cover.png                  # threelions-euro2024用
│   ├── 9a4177919c...jpg           # analysis-karadanote用
│   ├── ab758cd810...png           # analysis-kamakurashinsho用
│   ├── 0c3952f663...png           # analysis-port用
│   ├── 1961948_s.jpg              # dazn-overseas-football用
│   ├── family_tv_soccer2.png      # dazn-advertisement用
│   ├── naming-raights.jpg         # naming-rights用
│   ├── 854eea029d...jpg           # premierleague-owner用
│   └── eye_catch_image_fixed.jpg  # sol-campbell用
├── threelions-euro2024/index.html
├── sol-campbell/index.html
├── naming-rights/index.html
├── premierleague-owner/index.html
├── article-history_arsenal/index.html
├── kings_league/index.html
├── dazn-advertisement/index.html
├── dazn-overseas-football/index.html
├── analysis-port/index.html
├── analysis-kamakurashinsho/index.html
├── analysis-karadanote/index.html
└── SITE_MANAGEMENT.md             # このファイル
```

---

## 記事一覧（投稿日の新しい順）

| 投稿日 | URL | タイトル | アイキャッチ画像 |
|-------|-----|---------|-------------|
| 2024-06-16 | /threelions-euro2024/ | EURO2024のイングランド代表 | あり |
| 2024-06-09 | /sol-campbell/ | ソル・キャンベル「トッテナム→アーセナル」禁断移籍の末路 | あり |
| 2024-06-09 | /naming-rights/ | Jリーグのネーミングライツをもつ上場企業リスト | あり |
| 2023-08-01 | /premierleague-owner/ | プレミアリーグ オーナー一覧/資産ランキング(2023-24シーズン) | あり |
| 2023-05-05 | /article-history_arsenal/ | アーセナルのロゴの歴史 | あり |
| 2023-03-26 | /kings_league/ | スペインで話題の７人制サッカー「キングス・リーグ」とは？ | なし |
| 2023-03-01 | /analysis-port/ | 「ポート株式会社（7047）」に学ぶメディアのマネタイズ方法 | あり |
| 2023-01-01 | /dazn-overseas-football/ | DAZNで観られる海外サッカーのリーグは？ | あり |
| 2023-01-01 | /dazn-advertisement/ | 有料のDAZN（ダゾーン）で広告が流れるのはなぜ？ | あり |
| 2023-01-01 | /analysis-kamakurashinsho/ | 終活ビジネスのリーダー「鎌倉新書」 | あり |
| 2022-12-09 | /analysis-karadanote/ | メディア企業が「ストック型収益」を実現する方法〜「カラダノート」に学ぶ〜 | あり |

---

## 残タスク・注意点

- **kings_league** のアイキャッチ画像が未設定（WPエクスポートに含まれていなかった）
- **article-history_arsenal** の記事内画像（エンブレム画像・地図）は削除済み。必要なら再取得が必要
- **blog.html** は現在未使用（トップページ index.html が記事一覧を兼ねている）
- ムームードメインの **自動更新設定**・**支払い方法** を要確認（ロリポップ特典が外れたため）
