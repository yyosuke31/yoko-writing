#!/usr/bin/env python3
"""直近の土曜までの1週間（日曜〜土曜）のまとめ記事を追加する。

    python3 _tools/weekly.py              日本時間の今日を基準にする
    python3 _tools/weekly.py 2027-01-02   指定した日を基準にする

毎週土曜に .github/workflows/weekly.yml から動く。記事がない週は何もしない。
"""
import json
import sys
from datetime import date, datetime, timedelta, timezone

import build

JST = timezone(timedelta(hours=9))
WEEKS = build.ROOT / "_weekly/weeks.json"


def main():
    today = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else datetime.now(JST).date()
    # 実行が遅れて日曜になっても、前日の土曜の分を作る
    saturday = (today - timedelta(days=(today.weekday() - 5) % 7)).isoformat()

    weeks = json.loads(WEEKS.read_text(encoding="utf-8"))
    status = json.loads((build.ROOT / "_cfp/status.json").read_text(encoding="utf-8"))
    subjects = [s["key"] for s in status["subjects"]]
    posts = [build.load_post(p, subjects) for p in (build.ROOT / "_cfp/posts").glob("*.md")]
    top = (build.ROOT / "index.html").read_text(encoding="utf-8")
    top = build.re.sub(r"<!-- cfp:start.*?cfp:end -->", "", top, flags=build.re.S)
    if saturday in weeks:
        print(f"{saturday} の週は作成済みです")
        return
    if not build.load_week(saturday, posts, build.load_other_posts(top)):
        print(f"{saturday} の週は記事がないので休みます")
        return
    WEEKS.write_text(json.dumps(sorted([*weeks, saturday]), indent=2) + "\n", encoding="utf-8")
    build.main()


if __name__ == "__main__":
    try:
        main()
    except build.BuildError as e:
        sys.exit(f"エラー: {e}")
