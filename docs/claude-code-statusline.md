# Claude Code の statusline

2 行構成の Claude Code 用カスタムステータスラインです（`claude-code/statusline.py`）．[nyosegawa.com Pattern5](https://nyosegawa.com/posts/claude-code-statusline-rate-limits/) を拡張したものです．

```text
Opus 5.5 [xhigh] │ Claude Codeのstatusline        ~/cli-statusline ⎇ master*↑1 #42●
ctx ⣿⣀       29% (116k/1.0M) │ 5h ⣀        6% (2h30m) │ 7d ⣿⣿⣿⣿     51% (1d18h) │ cache 58m
```

## 表示内容

- 1 行目左: モデル名 + エフォートレベル（`[low]`〜`[max]`）+ `fast`（fast mode 時）+ `│` 区切りで会話タイトル（`session_name`，空色，最大 40 桁）
- 1 行目右: プロジェクトパス（`~` 相対）+ Git ブランチ（`*` 未コミット変更，`↑n`/`↓n` 未 push / 未 pull）+ PR 番号とレビュー状態（`✓` approved，`✗` changes requested，`●` pending，`◌` draft）+ worktree 名 + Remote Control がオンのとき緑の `⇄ remote`
- 2 行目: context 使用率 / 5 時間レート制限 / 7 日レート制限 / プロンプトキャッシュの残り時間（切れたら黄色の `cache cold`）
- Braille ドットバーを緑 → 黄 → 赤で着色
- ホーム外のパス（例: `C:/myapp`）はフルパス表示
- 1 行目右側は端末の右端（`COLUMNS` − 4 桁）に右寄せ．幅が足りないときは 2 行目のトークン数とキャッシュを省略し，1 行目はパス以降を次の行へ回して右寄せ

## 補足

- **ctx の %**: v2.1.336 以降，Claude Code は `used_percentage` を自動コンパクト発動点に対する割合で渡す．括弧内のトークン数は実使用量 / モデルの最大コンテキスト
- **エフォート**: 入力 JSON の `effort.level` を優先し，欠けているときは Claude Code が子プロセスに渡す `CLAUDE_EFFORT` 環境変数で補う
- **Git**: 入力 JSON にブランチ名は含まれないため `git status` を実行する．結果はセッションごとに 5 秒キャッシュ（`%TEMP%/claude-statusline/`），1.5 秒でタイムアウト
- **Remote Control**: 入力 JSON には含まれない．Claude Code 自身のセッション記録 `~/.claude/sessions/<CLAUDE_PID>.json` に `bridgeSessionId` があればオンとみなす（非公開の内部ファイルなので，バージョンアップで変わる可能性あり）
- **更新間隔**: `settings.json` の `statusLine.refreshInterval`（60 秒）で，待機中もレート制限の残り時間などを更新

## デバッグ

`~/.claude/statusline-debug` を作成すると，各セッションの最新入力と `CLAUDE*` 環境変数を `%TEMP%/claude-statusline/<session_id>.input.json` に保存する．`effort.level` が欠けていた実行は `noeffort.log` に追記される．調査が済んだらファイルを削除する．

## セットアップ

```bash
python scripts/setup.py --claude      # リポジトリ直下で実行
python scripts/setup.py --claude -f   # 配布先で直接編集された statusline.py も上書き
```

`~/.claude/statusline.py` にコピーし，`~/.claude/settings.json` の `statusLine` に `command` と `refreshInterval: 60` を設定します．`statusLine` の他のキー（`padding` など）と，他の設定は保持します．
