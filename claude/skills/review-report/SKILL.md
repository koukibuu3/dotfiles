---
name: review-report
description: >-
  コードレビューの結果を、GitHub の PR 画面に寄せた単体 HTML レポートに整形して出力する。
  PR・Jira チケット・指摘箇所のファイル（レビューした head の行）へリンクする。
  /review・/code-review・/security-review などでレビューを終えた直後に
  「HTML化して」「HTMLでまとめて」「レビュー結果を見やすくして」「共有用に整形して」
  と言われたら必ずこのスキルを使う。レビュー自体は行わず、
  すでに会話にあるレビュー結果を整形するだけ。会話にレビュー結果が無い場合は先にレビューを実施する。
---

# レビュー結果 → HTML レポート

直前のレビュー結果を、そのまま貼って共有できる **単体 HTML**（外部依存なし・CSS インライン）に整形する。見た目は GitHub の PR 画面に寄せ、PR・Jira・指摘箇所のファイルから元をすぐ開けるようにする。

## 0. 大原則

- **レビューをやり直さない／指摘を増やさない。** 会話にある指摘だけを整形する。整形の過程で新しい問題を思いついても、このスキルの出力には入れない（別途テキストで伝える）。
- **指摘を薄めない。** 重要度・条件・ファイルパスは会話の内容をそのまま引き継ぐ。
- **日本語で書く。** 見出し・ラベル・本文すべて日本語。
- 会話にレビュー結果が無い場合のみ、先に対象（PR 番号・ブランチ・差分）を確認してレビューを実施し、そのうえで整形する。

## 1. 手順

1. **会話からレビュー結果を回収する。** 指摘・良い点・総評・確認したファイルパス・CI 状況と、立てた観点・立てなかった観点（観点ごとにサブエージェントを立てたレビューのとき）を洗い出す。
2. **PR の情報を取る**（§3）。会話に無いものは `gh pr view <番号> --repo <owner/repo> --json number,title,url,author,headRefName,baseRefName,headRefOid,isDraft,additions,deletions,changedFiles,body` で取る。
3. **各指摘に重要度を割り当て、判定を決める**（§2・§2.1）。会話中で「高」「nit」等を既に明示していればそれに従う。判定は重要度から決め、重要度と食い違う判定にしない。
4. **指摘箇所のコードを差分付きで取る**（§5.2）。行の分かる `ファイル:行` ごとに `scripts/snippet.py` を実行する。ローカルに clone が要る。無ければ `gh repo clone` ではなく、手元の clone で `git fetch origin <baseRefName> pull/<番号>/head` してから使う（head の SHA がローカルに無いと取れない）。
   あわせて PR の説明文を `python3 ~/.claude/skills/review-report/scripts/pr_body.py --gh-repo <owner/repo> --pr <番号>` で取る。GitHub の Markdown 描画（無害化済み）を、閉じた状態の「PR の説明」にして出すので、そのまま `{{PR_BODY}}` に貼る。自分で Markdown を HTML にしない。
5. **`assets/template.html` を読み、プレースホルダを差し替えて 1 ファイルに組み立てる**（§4・§5）。テンプレートの CSS は変更しない（レポート間で見た目を揃えるため）。`{{...}}` が 1 つも残っていないことを確かめる。
6. **書き出す。** 呼び出し元（スケジュールタスクなど）が出力先を指定していればそこへ。指定が無ければスクラッチパッドに、`<リポジトリ名>-pr<番号>-review.html`（PR が無ければ `<ブランチ名>-review.html`）で置く。ユーザーのリポジトリ内には置かない。
7. **呼び出し元が送付方法を決めていなければ、`SendUserFile` で `display: "render"` として渡す。** キャプションは 1 行。
8. **チャット側には構成の要約のみ書く。** HTML の中身を再掲しない。スクラッチパッドに置いた場合は、最後に `open <パス>` の bash ブロックと、「スクラッチパッド配下なので残すならコピーを」の一文を添える。

## 2. 重要度の割り当て

| ラベル | class | 使う場面 |
| --- | --- | --- |
| `高 / 要確認` | `high` | 本番影響・データ不整合・権限漏れ・リリース手順への依存。マージ前に必ず解消／確認が要るもの |
| `中` | `mid` | 実装は動くが設計・ロジックとして問題がある。別チケット化でも可なもの |
| `低` | `low` | ドキュメント齟齬、テスト不足、軽微な挙動差 |
| `nit` | `low` | 好みの範囲。直さなくてよいと明言できるもの |
| `プロセス` | `info` | コードではなく進め方の話（差分の作り方、コミット分割、レビュー負荷、マージ順） |

良い点は §5.3 の形で**必ず 1 件以上**入れる。無理に褒めず、実際に確認できた設計判断を書く。

件数は 4 枠（`高 / 中 / 低+nit / プロセス`）。0 件のカテゴリも 0 として表示する。

**低と nit を詳しく書くのは 5 件まで。** 読み手の判断や動作に効くもの（挙動の差・テストの穴・ドキュメントと実装のずれ）を先に、好みの範囲の nit を後に並べ、6 件目以降は §5.6 の「その他の細かい指摘」に見出しと場所と 1 文だけで並べる。指摘を落とすのではなく、書き方を短くするだけ（件数にはすべて数える）。高・中・プロセスはこの上限の対象にしない。

### 2.1 判定の決め方

判定は総評の書きぶりではなく、重要度の件数から決める。レビュー棚の一覧はこの判定で並び、色分けされるため、レポートごとに基準がぶれないようにする。

| 判定 | `{{VERDICT_STATE}}` | 条件 |
| --- | --- | --- |
| 修正が必要 | `blocked` | 高が 1 件以上 |
| 条件付き approve | `conditional` | 高が 0 件で、中が 1 件以上。または、マージ前に満たす条件（マージ順・リリース手順・確認事項）があり、それをプロセスの指摘として書いたとき |
| approve 可 | `approve` | 高・中が 0 件で、マージ前に満たす条件も無い |

- 判定に合わないと感じたら、判定ではなく重要度を見直す。「直さなくてもマージしてよい」と言える指摘は高にしない（中か低にする）。確認さえ取れればよいものは、確認の内容をプロセスの指摘にして条件付きにする
- 条件付きの総評で挙げる条件は、必ずどれかの指摘（`#f<番号>`）を指す。指摘が 0 件のまま条件付きにしない
- approve 可でも、低・nit やプロセスの指摘は載せてよい

## 3. リンクの作り方

| 対象 | URL | 取り方 |
| --- | --- | --- |
| PR | `https://github.com/<owner>/<repo>/pull/<番号>` | `gh pr view` の `url` |
| Jira | `https://<サイト>.atlassian.net/browse/<キー>` | ブランチ名 → PR タイトルの順に `[A-Z][A-Z0-9]+-\d+` を探す。無ければ PR 本文の `atlassian.net/browse/<キー>` へのリンクから取る（本文に素で出てくるキーは、動作確認に使ったチケットなどのことがあるので使わない） |
| レビューした head | `<PR URL>/commits/<headRefOid>` | `headRefOid`。表示は先頭 7 桁 |
| 指摘箇所のファイル | `https://github.com/<owner>/<repo>/blob/<headRefOid>/<パス>#L<行>`（範囲は `#L39-L41`） | 指摘の `ファイル:行` から組む |

- ファイルへのリンクは**レビューした head の SHA で固定**する（ブランチ名にすると、push のたびに行がずれる）。
- 行が分からない指摘は `#L…` を付けずにファイルへリンクする。`（invoke 冒頭）` のような補足はリンクの外に書く。
- 実在するファイルパスにだけリンクする。`*.spec.ts` のようなワイルドカードや「〜付近」はリンクにしない。
- Jira のサイト（URL の `<サイト>`）は、呼び出し元が指定していればそれを使う。指定が無ければ PR 本文にある `atlassian.net/browse/` のリンクのサイトを使い、それも無ければキーが分かっても Jira のリンクは付けない（サイトを推測しない）。
- Jira のキーが見つからなければ、ヘッダーの Jira のリンクを要素ごと消し、`review:jira` は空文字にする。推測でキーを作らない。

## 4. プレースホルダの埋め方

| プレースホルダ | 内容 |
| --- | --- |
| `{{TITLE}}` | `<title>` 用。`<repo> #7370 レビュー — <PRタイトル>` |
| `{{REPO}}` | `example-org/app` のような `owner/repo` |
| `{{REPO_OWNER}}` / `{{REPO_NAME}}` | `example-org` / `app` |
| `{{PR_NUMBER}}` / `{{PR_URL}}` | PR 番号と URL |
| `{{PR_TITLE}}` | PR タイトル。`<` `&` はエスケープする |
| `{{PR_TITLE_ATTR}}` | `<meta>` 用の PR タイトル。`"` もエスケープする |
| `{{AUTHOR}}` | PR 作者の GitHub ログイン名 |
| `{{HEAD_BRANCH}}` / `{{BASE_BRANCH}}` | `headRefName` / `baseRefName` |
| `{{HEAD_SHA}}` / `{{HEAD_SHA_SHORT}}` | `headRefOid` と先頭 7 桁 |
| `{{JIRA_KEY}}` / `{{JIRA_URL}}` | §3 のとおり |
| `{{DIFFSTAT}}` | `<span>13 files</span><span class="add">+351</span><span class="del">−44</span>` |
| `{{PR_BODY}}` | `scripts/pr_body.py` の出力（閉じた `<details>`）。PR が無いときと、スクリプトが終了コード 1 を返したときは空文字 |
| `{{COUNTS}}` | `<meta>` 用。`高,中,低+nit,プロセス` の件数をカンマ区切りで（例: `1,2,10,0`） |
| `{{SUMMARY_COUNTS}}` | 絞り込み用のラジオボタンと `.count` を 5 組（§5.1） |
| `{{VERDICT_STATE}}` | `approve`（このまま approve 可）／ `conditional`（条件付き approve）／ `blocked`（修正が必要） |
| `{{VERDICT_LABEL}}` | 総評の一言。`approve 可` ／ `条件付き approve` ／ `修正が必要` など |
| `{{VERDICT_ICON}}` | §5.4 の SVG |
| `{{VERDICT}}` | `<p>` 2〜3 本（§5.4） |
| `{{FINDINGS}}` | `.thread` を重要度の高い順に列挙（§5.2）。低・nit は 5 件まで。0 件なら `<p class="note">指摘はありません。</p>` |
| `{{MINOR_FINDINGS}}` | 6 件目以降の低・nit（§5.6）。無ければ空文字 |
| `{{PERSPECTIVES}}` | 立てた観点と立てなかった観点の表（§5.7）。観点を分けずにレビューしたときは空文字 |
| `{{GOOD_POINTS}}` | `<li>` を列挙（§5.3） |
| `{{EXTRA_SECTION}}` | 任意。整理表など（§5.5）。不要なら空文字 |
| `{{FOOTER}}` | 何を確認した結果か 1 行。例: `生成: example-org/app #7370 のレビュー結果まとめ（差分・CI・周辺コードの残存参照 grep まで確認）` |

- PR が draft なら、ヘッダーの `<span class="State">` に `draft` を足し、表示を `Draft` にする。
- `<meta name="review:*">` はレビュー棚（複数レポートの切り替えページ）が件数と判定を読むためのもの。消さない。

## 5. 各ブロックの型

### 5.1 件数（絞り込み）

件数のバッジは、クリックするとその重要度の指摘だけを表示するラジオボタンを兼ねる。`<script>` は使わず、テンプレートの CSS（`:has`）が `id` を見て切り替えるので、**`id` と順序はこのとおりにする**。先頭に「すべて」を置いて `checked` にし、0 件のカテゴリは `disabled` を付ける（押しても何も出ないため）。

```html
<input type="radio" name="sev" id="sev-all" checked><label class="count" for="sev-all">すべて <span class="n">13</span></label>
<input type="radio" name="sev" id="sev-high"><label class="count high" for="sev-high">高 / 要確認 <span class="n">1</span></label>
<input type="radio" name="sev" id="sev-mid"><label class="count mid" for="sev-mid">中 <span class="n">2</span></label>
<input type="radio" name="sev" id="sev-low"><label class="count low" for="sev-low">低 / nit <span class="n">10</span></label>
<input type="radio" name="sev" id="sev-info" disabled><label class="count" for="sev-info">プロセス <span class="n">0</span></label>
```

絞り込みは `.thread` の重要度 class（`high` / `mid` / `low` / `info`）で行う。nit は `low` に含める。

### 5.2 指摘 1 件

タイトルには **通し番号を付け**、`id` を `f<番号>` にする（チャットで「指摘 1」と参照でき、`#f1` でリンクできるようにするため）。

```html
<div class="thread high" id="f1">
  <div class="thread-head">
    <span class="Label high">高 / 要確認</span>
    <span class="title">1. 一文で言い切る見出し</span>
    <a class="anchor" href="#f1">#1</a>
    <label class="viewed"><input type="checkbox" id="viewed-f1">Viewed</label>
  </div>
  <div class="thread-body">
    <!-- 行の分かる箇所は scripts/snippet.py の出力（<div class="file-block">…</div>）をそのまま貼る -->
    <!-- 行の分からない箇所・snippet.py が終了コード 1 を返した箇所は、次の形で手で書く -->
    <div class="file-block">
      <div class="file">
        <svg class="octicon" viewBox="0 0 16 16" aria-hidden="true"><path d="M2 1.75C2 .784 2.784 0 3.75 0h6.586c.464 0 .909.184 1.237.513l2.914 2.914c.329.328.513.773.513 1.237v9.586A1.75 1.75 0 0 1 13.25 16h-9.5A1.75 1.75 0 0 1 2 14.25Zm1.75-.25a.25.25 0 0 0-.25.25v12.5c0 .138.112.25.25.25h9.5a.25.25 0 0 0 .25-.25V6h-2.75A1.75 1.75 0 0 1 9 4.25V1.5Zm6.75.062V4.25c0 .138.112.25.25.25h2.688l-.011-.013-2.914-2.914-.013-.011Z"/></svg>
        <span class="file-name"><a href="https://github.com/example-org/app/blob/<SHA>/apps/.../stories.tsx">apps/.../stories.tsx</a><span class="file-note">（補足）</span></span>
      </div>
    </div>
    <div class="comment">
      <p>何が起きるかを先に書く。原因の説明は後。</p>
      <div class="suggestion">
        <div class="suggestion-head">提案</div>
        <div class="suggestion-body">どう対処するか。1〜2 文。</div>
      </div>
      <pre><code>SELECT COUNT(*) FROM orders WHERE customer_id IS NULL;</code></pre>
      <p class="note">※ 補足・除外条件</p>
      <div class="comment-actions">
        <button type="button" class="copy-comment" data-copy="（PR に貼るコメント文。下記）"><svg class="octicon ic-copy" viewBox="0 0 16 16" aria-hidden="true"><path d="M0 6.75C0 5.784.784 5 1.75 5h1.5a.75.75 0 0 1 0 1.5h-1.5a.25.25 0 0 0-.25.25v7.5c0 .138.112.25.25.25h7.5a.25.25 0 0 0 .25-.25v-1.5a.75.75 0 0 1 1.5 0v1.5A1.75 1.75 0 0 1 9.25 16h-7.5A1.75 1.75 0 0 1 0 14.25Z"/><path d="M5 1.75C5 .784 5.784 0 6.75 0h7.5C15.216 0 16 .784 16 1.75v7.5A1.75 1.75 0 0 1 14.25 11h-7.5A1.75 1.75 0 0 1 5 9.25Zm1.75-.25a.25.25 0 0 0-.25.25v7.5c0 .138.112.25.25.25h7.5a.25.25 0 0 0 .25-.25v-7.5a.25.25 0 0 0-.25-.25Z"/></svg><svg class="octicon ic-done" viewBox="0 0 16 16" aria-hidden="true"><path d="M13.78 4.22a.75.75 0 0 1 0 1.06l-7.25 7.25a.75.75 0 0 1-1.06 0L2.22 9.28a.751.751 0 0 1 .018-1.042.751.751 0 0 1 1.042-.018L6 10.94l6.72-6.72a.75.75 0 0 1 1.06 0Z"/></svg><span class="lbl">コメント文をコピー</span><span class="lbl-done">コピーしました</span></button>
      </div>
    </div>
  </div>
</div>
```

右上の Viewed にチェックすると `.thread-body` が畳まれ、見出しの行だけが残る（CSS だけで動く。再読み込みすると戻る）。

**PR へのコメントの下準備。** 採用したい指摘は、本文右下の「コメント文をコピー」で文を写し、ファイル名の行の「該当行を開く」で GitHub の Files changed の該当行へ飛んで、行コメントとして貼ってもらう。ボタンは `.comment` の末尾に置く（読み終えたところで押せるように）。このページから GitHub に書き込むことはしない（静的な HTML は認証を持てない）。

- `data-copy` には、そのまま PR に貼れる Markdown を入れる。見出し（番号は付けない）を太字で 1 行、空行、本文、空行、`提案: …` の順。`<code>` はバッククォート、箇条書きは `- ` に直す。`.note` の内容（レビュアー向けの補足）と重要度のラベルは入れない
- 属性値なので `&` `"` `<` はエスケープする。改行はそのまま入れてよい

指摘箇所の `.file-block` は `scripts/snippet.py` で作る。手で書き写さない（行番号とエスケープを間違えるため）。

```bash
python3 ~/.claude/skills/review-report/scripts/snippet.py \
  --repo <ローカルの clone> --base origin/<baseRefName> --head <headRefOid> \
  --gh-repo <owner/repo> --pr <番号> \
  --path apps/.../target-file.ts --lines 39-41 [--note "（invoke 冒頭）"]
```

- ファイル名は、レビューした head の SHA で固定した blob の該当行へリンクする
- 指摘の行が PR の差分に出ている（GitHub で行コメントを付けられる）ときだけ、「該当行を開く」のリンク（`/pull/<番号>/files#diff-<パスの SHA-256>R<行>`）が付く。差分の外の行には行コメントを付けられないので、リンクも出ない
- コードは、PR で変わった行を含むときは GitHub の差分と同じ形（旧・新の行番号、追加は緑・削除は赤）で出る。変わっていない行なら、head の内容を差分の色なしで出す。どちらも指摘の行は行番号が黄色になる
- 前後 3 行を付け、24 行を超える分は「以下 N 行は GitHub で見る」に置き換わる。範囲の広い指摘（`:58-147` など）は、要点の行に絞って渡してよい
- `41-42, 76-77` のように飛び飛びの範囲は、範囲ごとに 1 回ずつ実行して `.file-block` を並べる
- 終了コードが 1 のとき（ファイルが head に無い、行が無い）と、行の分からないファイルは、上の型で `.file-block` を手で書く（コードと「該当行を開く」は付けない）

使う要素の判断:

- `.file-block` — 該当箇所が特定できるとき。複数なら `.file-block` を並べる。特定できない指摘（プロセスなど）は `.file-block` ごと省く
- `.suggestion` — **対処方針があるときだけ。** 「こうしてほしい」が無い指摘には付けない
- `<pre>` — 実行できるコマンド／クエリ／最小コードがあるとき。長い引用はしない（10 行以内）
- `.note` — 「これは本 PR 以前からの問題」「表示上の影響はない」など、指摘を正しく値切る情報

### 5.3 良い点

```html
<li>
  <svg class="octicon" viewBox="0 0 16 16" aria-hidden="true"><path d="M13.78 4.22a.75.75 0 0 1 0 1.06l-7.25 7.25a.75.75 0 0 1-1.06 0L2.22 9.28a.751.751 0 0 1 .018-1.042.751.751 0 0 1 1.042-.018L6 10.94l6.72-6.72a.75.75 0 0 1 1.06 0Z"/></svg>
  <b>後方互換の設計が正しく成立している</b>
  <p>何をどう確認して成立していると言えるのか、根拠まで書く。</p>
</li>
```

### 5.4 総評

- 1 本目: 全体評価（ブロッカーの有無を明言する）
- 2 本目: **approve の条件を 1 つに絞って書く。** 「指摘 1 を手順として固定できれば approve」のように、読んだ人が次に何をすればいいか分かる形にする
- ブロッカーがある場合は条件ではなく「修正が必要な項目」として列挙する

```html
<p>方針・網羅性・後方互換の設計はいずれも妥当で、<strong>実装面のブロッカーはありません</strong>。</p>
<p>マージ前に <strong><a href="#f1">指摘 1</a>（...）</strong> を手順として固定できれば approve でよいと考えます。</p>
```

`{{VERDICT_ICON}}` は `{{VERDICT_STATE}}` に合わせて選ぶ。

```html
<!-- approve / conditional -->
<svg class="octicon" viewBox="0 0 16 16" aria-hidden="true"><path d="M13.78 4.22a.75.75 0 0 1 0 1.06l-7.25 7.25a.75.75 0 0 1-1.06 0L2.22 9.28a.751.751 0 0 1 .018-1.042.751.751 0 0 1 1.042-.018L6 10.94l6.72-6.72a.75.75 0 0 1 1.06 0Z"/></svg>
<!-- blocked -->
<svg class="octicon" viewBox="0 0 16 16" aria-hidden="true"><path d="M3.72 3.72a.75.75 0 0 1 1.06 0L8 6.94l3.22-3.22a.749.749 0 0 1 1.275.326.749.749 0 0 1-.215.734L9.06 8l3.22 3.22a.749.749 0 0 1-.326 1.275.749.749 0 0 1-.734-.215L8 9.06l-3.22 3.22a.751.751 0 0 1-1.042-.018.751.751 0 0 1-.018-1.042L6.94 8 3.72 4.78a.75.75 0 0 1 0-1.06Z"/></svg>
```

### 5.5 任意セクション

大規模な削除・移行・リファクタで「どこを触ってどこを残したか」が要点になる場合は、`<section>` + 表を 1 つ足す。それ以外では入れない。

```html
<section>
  <h2>削除範囲の整理</h2>
  <div class="table-wrap"><table>
    <tr><th style="width:22%">レイヤ</th><th>内容</th></tr>
    <tr><td>フロント</td><td>...</td></tr>
  </table></div>
</section>
```

### 5.6 その他の細かい指摘

6 件目以降の低・nit を 1 つの箱にまとめる。通し番号は `.thread` の続きにし、`id` も `f<番号>` にする（総評やチャットから `#f8` で参照できるように）。重要度の絞り込みで「低 / nit」か「すべて」を選んだときだけ表示される。

```html
<div class="minor">
  <div class="minor-head">その他の細かい指摘 <span class="note">（低・nit 3 件。直さなくてもマージできる）</span></div>
  <ol>
    <li id="f8"><b>8. 一文で言い切る見出し</b><a class="where" href="https://github.com/example-org/app/blob/<SHA>/apps/.../x.ts#L12">apps/.../x.ts:12</a><p>どうすればよいかを 1 文で。</p></li>
  </ol>
</div>
```

- 場所のリンクは §3 のとおり head の SHA で固定する。場所が無い指摘は `.where` を省く
- コード・提案・コメント文のコピーは付けない。PR に書きたくなるほどのものは、詳しく書く 5 件に入れる

### 5.7 見た観点

観点ごとにサブエージェントを立ててレビューしたときだけ、良い点の後に置く。どの観点で見たか・何が見つかったかを残し、見落としの振り返りに使う。

```html
<section>
  <h2>見た観点</h2>
  <div class="table-wrap"><table>
    <tr><th style="width:24%">観点</th><th style="width:16%">指摘</th><th>見たこと</th></tr>
    <tr><td>correctness</td><td><a href="#f1">1</a>・<a href="#f3">3</a></td><td>注文を確定する分岐と、在庫を戻す経路</td></tr>
    <tr><td>authz</td><td>なし</td><td>ID を直に指定して他のユーザーの注文を操作できないこと</td></tr>
    <tr><td>rollout-compat（立てていない）</td><td>—</td><td>サーバー間の契約を変える差分が無いため</td></tr>
  </table></div>
</section>
```

- 「指摘」の欄は、その観点から出た指摘へのリンク。統合して 1 件にまとめた指摘は、出したすべての観点に載せる
- 立てなかった観点は、会話に理由があるものだけ「（立てていない）」として載せる。理由を作らない

## 6. やらないこと

- レポートごとの CSS の書き換え・色の追加（レポート間の一貫性が崩れる。見た目を変えるときは `assets/template.html` を直す）
- テンプレートにある以外の `<script>` の追加（絞り込みと Viewed は CSS だけで動かしている。script はブランチ名とコメント文のコピー用の 1 つだけ）
- このページから GitHub へコメント・レビューを投稿する仕組み（API 呼び出しやトークンの埋め込み）
- 指摘カードの左端に重要度の色線を付けること（重要度はラベルの色で示す）
- 画像・外部フォント・CDN の参照（単体で開けなくなる）
- リポジトリ内へのファイル出力（レビュー成果物はコミット対象ではない）
- チャット本文への HTML 全文の再掲
