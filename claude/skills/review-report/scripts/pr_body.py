#!/usr/bin/env python3
"""PR の説明文を GitHub の Markdown 描画（無害化済みの HTML）で取り、閉じた状態の `<details>` にして出す。

使い方:
  python3 pr_body.py --gh-repo <owner/repo> --pr <PR 番号>

- 本文は `gh pr view --json body`、描画は `gh api markdown`（mode=gfm、リポジトリの文脈付き）で行う。
  自前で Markdown を HTML にしないのは、GitHub と同じ表示（タスクリスト・表・#123 のリンク）にし、
  `<script>` などを GitHub 側で無害化させるため。
- 標準出力に `<details class="pr-body">…</details>` を 1 つ書き出す。テンプレートの {{PR_BODY}} に貼る。
- 本文が空なら「説明はありません」を出す。gh が失敗したら何も出さずに終了コード 1 を返す（{{PR_BODY}} は空文字にする）。
"""
import argparse
import subprocess
import sys

DOC_ICON = (
    '<svg class="octicon" viewBox="0 0 16 16" aria-hidden="true"><path d="M0 1.75C0 .784.784 0 1.75 0h12.5C15.216 0 16 .784 '
    '16 1.75v12.5A1.75 1.75 0 0 1 14.25 16H1.75A1.75 1.75 0 0 1 0 14.25Zm1.75-.25a.25.25 0 0 0-.25.25v12.5c0 .138.112.25.25.25h12.5a.25.25 '
    '0 0 0 .25-.25V1.75a.25.25 0 0 0-.25-.25ZM3.5 6.25a.75.75 0 0 1 .75-.75h7a.75.75 0 0 1 0 1.5h-7a.75.75 0 0 1-.75-.75Zm.75 2.25h4a.75.75 '
    '0 0 1 0 1.5h-4a.75.75 0 0 1 0-1.5Z"/></svg>'
)


def gh(*args, stdin=None):
    return subprocess.run(["gh", *args], input=stdin, capture_output=True, text=True, check=True).stdout


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--gh-repo", required=True)
    p.add_argument("--pr", required=True, type=int)
    a = p.parse_args()
    try:
        body = gh("pr", "view", str(a.pr), "--repo", a.gh_repo, "--json", "body", "-q", ".body")
        rendered = gh("api", "markdown", "-f", "mode=gfm", "-f", f"context={a.gh_repo}", "-F", "text=@-", stdin=body) if body.strip() else ""
    except subprocess.CalledProcessError as err:
        print(err.stderr.strip(), file=sys.stderr)
        return 1
    content = rendered or '<p class="note">説明はありません。</p>'
    print(
        f'<details class="pr-body"><summary>{DOC_ICON}<b>PR の説明</b><span class="hint">クリックで開く</span></summary>'
        f'<div class="markdown-body">{content}</div></details>'
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
