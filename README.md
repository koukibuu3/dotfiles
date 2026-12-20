# README

## Quick Start

```sh
sh setup.sh
```

再実行しても安全（冪等）。既に配置済みのものは警告を出してスキップする。

## セットアップの検証

偽の `HOME` を使って、新規構築と差分更新が壊れていないかを確認できる。
実インストール（`brew bundle install` / Rosetta / anyenv / Claude Code）は行わないので数秒で終わる。

```sh
zsh scripts/ci/verify_setup.sh
```

検証内容は「設定の配置」「再実行の冪等性」「シンボリックリンクであること」
「ログインシェルで `brew` の PATH が通ること」。
過去にこの4点で新規構築が壊れたため、その回帰テストとして置いている。
GitHub Actions（`macos-latest`）でも同じスクリプトを回している。

cask 23 個の実インストールは数 GB かかり低速かつ不安定なため CI の対象外。

## Homebrew

formula と cask は `Brewfile` で管理し、`brew bundle` で導入する。

```sh
# Brewfile の内容をインストール
brew bundle install --file=~/dotfiles/Brewfile

# 不足しているものを確認（インストールはしない）
brew bundle check --verbose --file=~/dotfiles/Brewfile
```

`Brewfile` は普段使う環境を再現するためのキュレーション済みリスト。
間接依存（他の formula の依存として入るもの）は brew が解決するので書かない。
単発の作業用ツールも入れない。
現在の環境をそのまま書き出したい場合は `brew bundle dump --force`。

`aws` は brew 管理外（公式インストーラで `/usr/local/bin/aws` に入っている）。
`starship.toml` が AWS SSO のログイン状態表示で参照しているが、
`brew "awscli"` を足すと二重管理になるため Brewfile には含めない。

`1password` は自動更新する cask のため、アプリが入っていても
`brew bundle check` が「要インストール」と報告することがある。

Rosetta 2 のインストールは brew とは無関係なので
`scripts/homebrew/install_rosetta.sh` に分離してある（Apple Silicon のみ実行）。

## zsh

`~/.zshrc` と `~/.zprofile` はツール（Kiro CLI / Docker / OrbStack / Ghostty）が
自動追記するため実体はホームに残し、dotfiles 側のファイルを source する形で共有している。

| 置き場所 | 内容 |
| --- | --- |
| `zshrc`（共有） | alias、`setopt`、履歴設定、starship / anyenv の init |
| `zprofile`（共有） | PATH の追加 |
| `~/.zshrc.local`（**git 管理しない**） | トークンなどの秘密情報 |
| `~/.zshrc` / `~/.zprofile`（未管理） | ツールの自動追記分と、上記を source する行 |

### PATH は zprofile に置く

`zshrc` は対話シェルごとに再評価されるため、PATH の追加を `zshrc` に書くと
ネストしたシェルで要素が増え続ける。ログイン時1回だけ評価される `zprofile` に置き、
あわせて `typeset -U path PATH` で重複を除去している。

`zprofile` は `HOMEBREW_PREFIX` を使うので、`~/.zprofile` 側の
`eval "$(brew shellenv)"` より後に source する必要がある。

### 秘密情報

`~/.zshrc.local` に置き、`~/.zshrc` から source する。
このリポジトリには持ち込まない（`.gitignore` にも保険として入れてある）。

## Zed

`zed/` に置いたファイルを `~/.config/zed/` へシンボリックリンクする。
`keymap.json` などを増やしたくなったら `zed/` に置くだけでよい。

同期しないもの:

- `~/.config/zed/prompts/` — LMDB のバイナリDB（`data.mdb` / `lock.mdb`）で git 管理に向かない
- `~/Library/Application Support/Zed/` — DB・ログ・拡張の実体。端末ローカル

Zed が設定を書き戻すときにファイルを差し替える実装だと、symlink が通常ファイルに
置き換わって以降 dotfiles 側に差分が現れなくなる。
その場合は再実行時に `differs` の警告が出るので気づける。

## Claude Code

`claude/` 配下に実体を置き、`~/.claude/` からシンボリックリンクを張って共有している。
Claude Code 側で skills や settings を編集すると、そのまま `claude/` の作業ツリーに差分として現れるので、
`git commit` するだけで他端末に引き継げる。

| dotfiles | リンク先 |
| --- | --- |
| `claude/settings.json` | `~/.claude/settings.json` |
| `claude/statusline-command.sh` | `~/.claude/statusline-command.sh` |
| `claude/commands/` | `~/.claude/commands` |
| `claude/skills/` | `~/.claude/skills` |
| `claude/AGENTS.md` | `~/.claude/CLAUDE.md` |

CLI（`~/.local/share/claude/`）とデスクトップアプリ同梱版
（`~/Library/Application Support/Claude/claude-code/`）は別バイナリだが、
どちらも `~/.claude/` を読み、シンボリックリンクも辿る。

### グローバルの指示ファイル

実体は `claude/AGENTS.md` だが、リンク名は `CLAUDE.md` にしている。
**user スコープでは `CLAUDE.md` しか読まれず、`~/.claude/AGENTS.md` は無視される**ため
（リポジトリ側と違い `AGENTS.md` はフォールバックされない）、リポジトリと同じ流儀で
実体を `AGENTS.md` に置き、名前だけ `CLAUDE.md` に見せている。

グローバルなので**全プロジェクトに効く**。プロジェクト固有の構成・コマンド・
アーキテクチャは書かず、各リポジトリの `AGENTS.md` / `CLAUDE.md` に残す。

プラグインは `claude/settings.json` の `enabledPlugins` が有効化状態を持ち、
取得元の marketplace 登録とインストールは `scripts/claude/install_plugins.sh` が再現する。

### dotfiles の外から入れるスキル

`claude/skills/` には、dotfiles で管理しないスキルも置かれる。どれも `.gitignore` に入れてあり、新しい端末では個別に入れ直す。

| スキル | 入れ方 |
| --- | --- |
| `twg`・`twg-*` | twg CLI が `~/.config/twg/skills/` に入れ、ここへ symlink を張る |
| `find-skills` | `npx skills add` で入れる配布スキル |
| `nihongo` | OSS の配布元から入れる。`claude/AGENTS.md` が `ALWAYS.md` を読み込むため、入れるまでその読み込みは失敗する |
| 社内の情報に依存するスキル | 公開リポジトリに入れない。社内で共有するものは、社内の非公開リポジトリのスキルやプラグインに置く |

### 管理しないもの

`~/.claude.json` は OAuth アカウント、machineID、全プロジェクトの履歴に加えて、
`mcpServers` の認証情報を **平文** で持つため、リポジトリには含めない。
`~/.claude/` 配下の `history.jsonl` / `projects/` / `sessions/` / `session-env/` /
`shell-snapshots/` / `security/` / `backups/` / `cache/` / `plugins/` も端末ローカルの状態なので対象外。

### 新しい端末でのセットアップ

1. Claude Code をインストールして `claude` にログインする
2. `cp .env.local.example .env.local` して、1Password などから認証情報を埋める
3. MCP サーバーを使う場合は `anyinc/dev-mcp-servers` を clone してビルドしておく
4. `sh setup.sh` を実行する

`.env.local` は `.gitignore` 対象。ここに実値を書き、リポジトリには `.env.local.example` だけを置く。

### MCP の認証情報をローテートしたとき

`.env.local` を書き換えたうえで、`--force` を付けて再登録する。
`--force` なしだと登録済みのサーバーはスキップされるため、`~/.claude.json` 側が古い値のまま残る。

```sh
cd ~/dotfiles && zsh scripts/claude/setup_mcp.sh --force
```

`CLAUDE_MCP_FORCE=1` でも同じ。`setup.sh` 経由でまとめて流したい場合はこちらを使う。

### なぜ ~/.claude.json に実値を書いているのか

Claude Code は MCP の `env` に書いた `${VAR}` を起動時に展開するが、展開元は
**親プロセスの環境変数**か **`settings.json` の `env`** に限られる（`~/.claude/settings.local.json` は
user スコープでは読まれない）。前者はデスクトップアプリからの起動が zshrc を経由しないため効かず、
後者はコミット対象のファイルなので秘密を置けない。
また変数が未設定でもエラーにならずリテラル `${VAR}` がそのまま渡るため、失敗が分かりにくい。

よって `${VAR}` 参照は採らず、`.env.local` を単一の正として `~/.claude.json` に実値を流し込む方式にしている。
