#!/usr/bin/env python3
"""review-report のレポート（単体 HTML）を集めて、切り替えて読む 1 枚の棚ページを作る。

使い方:
  # 日付ごとのフォルダ（<root>/YYYY-MM-DD/*.html）から、直近 N 日分の棚を作る（毎朝の運用はこちら）
  python3 build_shelf.py --out <出力先の .html> --archive-root <reports のフォルダ> --today 2026-10-29 [--days 30]

  # 渡したファイル・フォルダだけで 1 日分の棚を作る
  python3 build_shelf.py --out <出力先の .html> --label 2026-10-29 <レポート.html | フォルダ> ...

- 各レポートの <meta name="review:*"> を読んで一覧を作る。件数や判定を書き写さない。
- 並び順は 修正が必要 → 条件付き → approve 可、同じ判定の中では 高 → 中 の件数が多い順。
- いちばん新しい日のレポートはそのまま埋め込み、それより前の日は日ごとに gzip + base64 で埋め込む
  （30 日分を 1 枚に入れてもページの上限 16MB に収めるため）。一覧に出すメタ情報は圧縮しない。
- 同じ PR を別の日にもレビューしていれば、何回目か（round）と前回の判定・件数（prev）を付ける。
  --archive-root のときは、載せる日より前のフォルダも数える。
- review:* のメタ情報が無いファイル（古い形式のレポート）は載せず、標準エラーに名前を出して終了コード 2 を返す。
"""
import argparse
import base64
import datetime
import glob
import gzip
import html
import json
import os
import re
import sys

META = re.compile(r'<meta name="review:([\w-]+)" content="([^"]*)">')
EXTERNAL_LINK = re.compile(r'<a (?![^>]*\btarget=)([^>]*\bhref="https?://)')
DATE_DIR = re.compile(r"^\d{4}-\d{2}-\d{2}$")
VERDICT_ORDER = {"blocked": 0, "conditional": 1, "approve": 2}

TEMPLATE = os.path.join(os.path.dirname(__file__), "..", "assets", "shelf.html")


def collect(paths):
    files = []
    for p in paths:
        if os.path.isdir(p):
            files += sorted(glob.glob(os.path.join(p, "*.html")))
        else:
            files.append(p)
    return files


def jira_url(src, key):
    """Jira のリンクはレポートの中のものを使う（Jira のサイトをこのスクリプトに書かないため）。"""
    if not key:
        return ""
    m = re.search(r'href="(https://[^"/]+/browse/' + re.escape(key) + r')"', src)
    return m.group(1) if m else ""


def load(path, with_html=True):
    src = open(path, encoding="utf-8").read()
    meta = {k: html.unescape(v) for k, v in META.findall(src)}
    if not {"repo", "pr", "counts", "verdict"} <= meta.keys():
        return None
    # 棚の iframe の中で外部リンクを開くと GitHub などが埋め込みを拒否して真っ白になるため、別タブで開かせる
    src = EXTERNAL_LINK.sub(r'<a target="_blank" rel="noopener" \1', src) if with_html else ""
    return {
        "id": f'{meta["repo"].split("/")[-1]}-{meta["pr"]}',
        "repo": meta["repo"],
        "pr": int(meta["pr"]),
        "title": meta.get("title", ""),
        "url": meta.get("url", f'https://github.com/{meta["repo"]}/pull/{meta["pr"]}'),
        "jira": meta.get("jira", ""),
        "jiraUrl": jira_url(src, meta.get("jira", "")),
        "counts": [int(x) for x in meta["counts"].split(",")],
        "verdict": meta["verdict"],
        "verdictLabel": meta.get("verdict-label", ""),
        "html": src,
    }


def load_day(date, files, skipped):
    reports = []
    for f in files:
        r = load(f)
        (reports.append(r) if r else skipped.append(f))
    reports.sort(key=lambda r: (VERDICT_ORDER.get(r["verdict"], 9), -r["counts"][0], -r["counts"][1], r["repo"], r["pr"]))
    return {"date": date, "reports": reports}


def history(root, today):
    """PR ごとに、today までにレビューした日を古い順に並べる。"""
    hist = {}
    for name in sorted(os.listdir(root)):
        if not DATE_DIR.match(name) or datetime.date.fromisoformat(name) > today:
            continue
        for f in collect([os.path.join(root, name)]):
            r = load(f, with_html=False)
            if r:
                hist.setdefault((r["repo"], r["pr"]), []).append(
                    {k: r[k] for k in ("id", "verdict", "verdictLabel", "counts")} | {"date": name})
    return hist


def annotate(days, hist):
    for d in days:
        for r in d["reports"]:
            rounds = hist.get((r["repo"], r["pr"]), [])
            i = next((j for j, h in enumerate(rounds) if h["date"] == d["date"]), 0)
            r["round"] = i + 1
            r["prev"] = rounds[i - 1] if i > 0 else None


def pack(day, compress):
    """一覧に出すメタ情報はそのまま、レポート本体は compress のときだけ日ごとにまとめて圧縮する。"""
    bodies = [r.pop("html") for r in day["reports"]]
    if compress:
        raw = json.dumps(bodies, ensure_ascii=False).encode("utf-8")
        day["gz"] = base64.b64encode(gzip.compress(raw, 9)).decode("ascii")
    else:
        for r, b in zip(day["reports"], bodies):
            r["html"] = b
    return day


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--archive-root", help="YYYY-MM-DD のフォルダが並ぶ reports のフォルダ")
    p.add_argument("--today", help="--archive-root と一緒に使う。この日を含む直近 --days 日分を載せる")
    p.add_argument("--days", type=int, default=30)
    p.add_argument("--label", help="ファイルを直接渡すときの日付")
    p.add_argument("inputs", nargs="*")
    a = p.parse_args()

    skipped, days = [], []
    if a.archive_root:
        today = datetime.date.fromisoformat(a.today or datetime.date.today().isoformat())
        oldest = today - datetime.timedelta(days=a.days - 1)
        for name in sorted(os.listdir(a.archive_root), reverse=True):
            if not DATE_DIR.match(name) or not (oldest <= datetime.date.fromisoformat(name) <= today):
                continue
            day = load_day(name, collect([os.path.join(a.archive_root, name)]), skipped)
            if day["reports"]:
                days.append(day)
        annotate(days, history(a.archive_root, today))
    else:
        if not a.label or not a.inputs:
            p.error("--archive-root か、--label とレポートのパスを指定してください")
        day = load_day(a.label, collect(a.inputs), skipped)
        if day["reports"]:
            days.append(day)
        annotate(days, {})

    if not days:
        print("review:* のメタ情報を持つレポートがありません", file=sys.stderr)
        return 1

    for d in days:
        for r in d["reports"]:
            print(f'{d["date"]}\t{r["repo"]}#{r["pr"]}\t{r["verdictLabel"]}\t'
                  f'高{r["counts"][0]} 中{r["counts"][1]} 低{r["counts"][2]} プロセス{r["counts"][3]}'
                  + (f'\t{r["round"]} 回目（前回 {r["prev"]["date"]}）' if r["prev"] else ""))
    days = [pack(d, compress=i > 0) for i, d in enumerate(days)]

    # </script> で埋め込み先の script 要素が閉じないよう、JSON の中の "</" をエスケープする。
    # U+FFFD（PR タイトルの「�」など）がそのまま入ったページは Artifact の公開で拒否されるため、JSON のエスケープで書く
    data = json.dumps({"days": days}, ensure_ascii=False).replace("</", "<\\/").replace("\ufffd", "\\ufffd")
    page = open(TEMPLATE, encoding="utf-8").read().replace("{{DATA}}", data)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    open(a.out, "w", encoding="utf-8").write(page)
    print(f"{len(days)} 日分 / {os.path.getsize(a.out) / 1024 / 1024:.2f} MB", file=sys.stderr)

    if skipped:
        print("メタ情報が無いため載せなかったファイル:", *skipped, sep="\n  ", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
