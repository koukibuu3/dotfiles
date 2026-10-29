#!/usr/bin/env python3
"""指摘箇所 1 つぶんの `.file-block`（ファイル名の行 + 差分付きのコード）を HTML で出す。

使い方:
  python3 snippet.py --repo <ローカルの clone> --base <ベースの ref> --head <レビューした head の SHA> \
      --gh-repo <owner/repo> --pr <PR 番号> --path <ファイルパス> --lines 39[-41] \
      [--note "（invoke 冒頭）"] [--context 3] [--max 24]

- 差分は `git diff <base>...<head>`（merge-base との比較）で取る。PR で変わっていない行なら、head の内容を差分の色なしで出す。
- ファイル名は、レビューした head の SHA で固定した blob の該当行へリンクする。
- 指摘の行が PR の差分に出ている（GitHub で行コメントを付けられる）ときだけ、Files changed の該当行を開くリンクを足す。
- ファイルが head に無いなど取れないときは何も出さずに終了コード 1 を返す（その指摘は SKILL.md の型で `.file-block` を手で書く）。
"""
import argparse
import hashlib
import html
import re
import subprocess
import sys

HUNK = re.compile(r"^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@")
# GitHub の Files changed が差分に出す前後の行数。これより離れた行には行コメントを付けられない
DIFF_CONTEXT = 3

FILE_ICON = (
    '<svg class="octicon" viewBox="0 0 16 16" aria-hidden="true"><path d="M2 1.75C2 .784 2.784 0 3.75 0h6.586c.464 0 '
    '.909.184 1.237.513l2.914 2.914c.329.328.513.773.513 1.237v9.586A1.75 1.75 0 0 1 13.25 16h-9.5A1.75 1.75 0 0 1 2 '
    '14.25Zm1.75-.25a.25.25 0 0 0-.25.25v12.5c0 .138.112.25.25.25h9.5a.25.25 0 0 0 .25-.25V6h-2.75A1.75 1.75 0 0 1 9 '
    '4.25V1.5Zm6.75.062V4.25c0 .138.112.25.25.25h2.688l-.011-.013-2.914-2.914-.013-.011Z"/></svg>'
)
COMMENT_ICON = (
    '<svg class="octicon" viewBox="0 0 16 16" aria-hidden="true"><path d="M1 2.75C1 1.784 1.784 1 2.75 1h10.5c.966 0 '
    '1.75.784 1.75 1.75v7.5A1.75 1.75 0 0 1 13.25 12H9.06l-2.573 2.573A1.458 1.458 0 0 1 4 13.543V12H2.75A1.75 1.75 0 0 '
    '1 1 10.25Zm1.75-.25a.25.25 0 0 0-.25.25v7.5c0 .138.112.25.25.25h2a.75.75 0 0 1 .75.75v2.19l2.72-2.72a.749.749 0 0 1 '
    '.53-.22h4.5a.25.25 0 0 0 .25-.25v-7.5a.25.25 0 0 0-.25-.25Z"/></svg>'
)


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, check=True).stdout


def rows_for(repo, base, head, path):
    """ファイル全体を (種類, 旧行番号, 新行番号, 本文) の行に展開する。種類は ' ' / '+' / '-'。"""
    diff = git(repo, "diff", "-U1000000", f"{base}...{head}", "--", path)
    if not diff.strip():
        text = git(repo, "show", f"{head}:{path}")
        lines = text.split("\n")
        if text.endswith("\n"):
            lines = lines[:-1]
        return [(" ", i, i, line) for i, line in enumerate(lines, 1)]
    rows, old, new, started = [], 0, 0, False
    for line in diff.split("\n"):
        m = HUNK.match(line)
        if m:
            old, new, started = int(m.group(1)), int(m.group(2)), True
            continue
        if not started or line.startswith("\\"):
            continue
        kind, body = (line[:1] or " "), line[1:]
        if kind == "+":
            rows.append(("+", None, new, body)); new += 1
        elif kind == "-":
            rows.append(("-", old, None, body)); old += 1
        elif kind == " ":
            rows.append((" ", old, new, body)); old += 1; new += 1
    return rows


def in_diff(rows, line):
    """その行が Files changed に出ている（行コメントを付けられる）か。"""
    changed = [i for i, r in enumerate(rows) if r[0] != " "]
    target = next((i for i, r in enumerate(rows) if r[2] == line), None)
    return target is not None and any(abs(target - j) <= DIFF_CONTEXT for j in changed)


def render_code(rows, start, end, context, limit, more_url):
    lo, hi = start - context, end + context
    idx = [i for i, r in enumerate(rows) if r[2] is not None and lo <= r[2] <= hi]
    if not idx:
        return None
    sl = rows[idx[0]: idx[-1] + 1]
    omitted = 0
    if len(sl) > limit:
        omitted = len(sl) - limit
        sl = sl[:limit]
    changed = any(r[0] != " " for r in sl)
    # 追加行だけの範囲は旧ファイルに行が無いので、直前の旧行番号を起点にする（git の hunk ヘッダーと同じ数え方）
    o0 = next((r[1] for r in sl if r[1] is not None),
              next((r[1] for r in reversed(rows[: idx[0]]) if r[1] is not None), 0))
    n0 = next((r[2] for r in sl if r[2] is not None), 0)
    olen = sum(1 for r in sl if r[1] is not None)
    nlen = sum(1 for r in sl if r[2] is not None)
    out = ['<div class="code"><table class="diff"><tbody>']
    if changed:
        out.append(f'<tr class="hunk"><td colspan="3">@@ -{o0},{olen} +{n0},{nlen} @@</td></tr>')
    for kind, o, n, body in sl:
        cls = {"+": "add", "-": "del", " ": "ctx"}[kind]
        if n is not None and start <= n <= end:
            cls += " target"
        mark = kind if changed else " "
        old_cell = f'<td class="ln">{o if o is not None else ""}</td>' if changed else ""
        out.append(
            f'<tr class="{cls}">{old_cell}<td class="ln">{n if n is not None else ""}</td>'
            f'<td class="src"><span class="mk">{html.escape(mark)}</span>{html.escape(body)}</td></tr>'
        )
    if omitted:
        span = 3 if changed else 2
        out.append(f'<tr class="hunk"><td colspan="{span}"><a href="{html.escape(more_url)}">以下 {omitted} 行は GitHub で見る</a></td></tr>')
    out.append("</tbody></table></div>")
    return "".join(out)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--repo", required=True, help="ローカルの clone")
    p.add_argument("--base", required=True, help="ベースの ref（origin/develop など）")
    p.add_argument("--head", required=True, help="レビューした head の SHA")
    p.add_argument("--gh-repo", required=True, help="owner/repo")
    p.add_argument("--pr", required=True, type=int)
    p.add_argument("--path", required=True)
    p.add_argument("--lines", required=True, help="39 または 39-41")
    p.add_argument("--note", default="", help="ファイル名の後ろに添える補足（「（invoke 冒頭）」など）")
    p.add_argument("--context", type=int, default=3)
    p.add_argument("--max", type=int, default=24)
    a = p.parse_args()
    s, _, e = a.lines.partition("-")
    start, end = int(s), int(e or s)

    try:
        rows = rows_for(a.repo, a.base, a.head, a.path)
    except subprocess.CalledProcessError as err:
        print(err.stderr.strip(), file=sys.stderr)
        return 1

    anchor = f"#L{start}" + (f"-L{end}" if end != start else "")
    blob_url = f"https://github.com/{a.gh_repo}/blob/{a.head}/{a.path}{anchor}"
    code = render_code(rows, start, end, a.context, a.max, blob_url)
    if code is None:
        print(f"{a.path}:{a.lines} は head に存在しない行です", file=sys.stderr)
        return 1

    label = html.escape(f"{a.path}:{a.lines}")
    note = f'<span class="file-note">{html.escape(a.note)}</span>' if a.note else ""
    open_line = ""
    if in_diff(rows, start):
        digest = hashlib.sha256(a.path.encode()).hexdigest()
        files_url = f"https://github.com/{a.gh_repo}/pull/{a.pr}/files#diff-{digest}R{start}" + (f"-R{end}" if end != start else "")
        open_line = f'<a class="open-line" href="{files_url}">{COMMENT_ICON}該当行を開く</a>'
    print(
        f'<div class="file-block"><div class="file">{FILE_ICON}'
        f'<span class="file-name"><a href="{html.escape(blob_url)}">{label}</a>{note}</span>{open_line}</div>{code}</div>'
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
