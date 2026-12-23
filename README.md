# cli-statusline

Claude Code と agy（Antigravity CLI）のカスタム statusline，および Windows Terminal の設定を管理するリポジトリ（旧 claude-dotfiles）．

statusline の体裁は [nyosegawa.com Pattern5](https://nyosegawa.com/posts/claude-code-statusline-rate-limits/) を拡張したもの（Claude Code 版・agy 版とも）:

```text
ctx ⣿⣿⣿⣿⣿⣿⣀  78% (313k/1.0M) │ 5h          0% (4h45m) │ 7d ⣿⣄       17% (2d15h)
```

## 構成

```text
claude-code/statusline.py   Claude Code の statusline（Python）
agy/statusline.mjs          agy の statusline（Node）
scripts/setup.py            上の 2 つを配布し，各ツールの settings.json の statusLine を設定
windows-terminal/           Windows Terminal / Git Bash / pwsh の設定と通知
tests/                      setup.py と両 statusline のテスト
docs/                       各機能の説明
```

## セットアップ

前提: Python 3.11+．agy の statusline には Node も必要．

```bash
python scripts/setup.py            # Claude Code と agy の両方
python scripts/setup.py --claude   # Claude Code だけ
python scripts/setup.py --agy      # agy だけ
python scripts/setup.py -f         # 配布先で直接編集されたスクリプトも上書き
```

| | 配布先 | 設定するキー（`settings.json` の `statusLine`） |
|---|---|---|
| Claude Code | `~/.claude/statusline.py` | `type`，`command`，`refreshInterval: 60` |
| agy | `~/.gemini/antigravity-cli/statusline.mjs` | `type`，`command`，`enabled`，`stack_with_default` |

- `settings.json` は `statusLine` だけを書き換える．他の設定と，`statusLine` に手で足したキー（`padding` など）は残る
- 配布先のスクリプトがリポジトリと違う（その場で編集された）ときは上書きせず `DIFF` と表示して終了コード 1．残したい変更はリポジトリへ取り込んでから再実行し，捨ててよいなら `-f`
- `python` は例．環境に応じて `python3` / `py -3` に置き換え

## 変更の流れ

1. リポジトリの `claude-code/statusline.py` / `agy/statusline.mjs` を編集する
2. `python -m unittest discover -s tests` でテスト
3. `python scripts/setup.py` で配布

Claude Code や agy のセッションに配布先のファイルを直接直してもらった場合は，そのファイルをリポジトリへコピーしてからコミットする．

## 管理しないもの

認証情報（`~/.claude/.credentials.json`，`~/.codex/auth.json`，`~/.gemini` の認証関連），履歴・会話・DB（`history.jsonl`，`*.sqlite`，`brain/`，`conversations/`），PC ごとに違う設定（プロジェクトの信頼一覧など）．

## 以前の内容

`/init-project` のプロジェクト雛形（`commands/`，`templates/`，`scripts/init-project.py`），Codex 用スキルと review runner は削除した．Git の履歴には残っている．`~/.claude` / `~/.codex` に配布済みのコピーはそのまま動くが，このリポジトリからは更新されない．

## さらに読む

- [Claude Code の statusline](./docs/claude-code-statusline.md)
- [agy の statusline](./docs/agy-statusline.md)
- [Windows Terminal](./docs/windows-terminal.md)
