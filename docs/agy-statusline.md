# agy の statusline

agy（Antigravity CLI）用のカスタムステータスラインです（`agy/statusline.mjs`，Node で実行）．`stack_with_default: true` で agy 標準のバー（モード・モデル名）の下に 2 行を足します．体裁は Claude Code 版（[nyosegawa.com Pattern5](https://nyosegawa.com/posts/claude-code-statusline-rate-limits/) を拡張したもの）に揃えています．

```text
  Status line check · 2 artifacts                               C:/work/demo ⇄remote
  ctx ⣿⣶       22% (110k/1.0M) │ 5h           0% (4h50m) │ 7d ⡀         1% (5h53m)
```

## 表示内容

- 1 行目左: 会話タイトル（`conversation_title`，空色．未生成時は `new session`）+ 動的バッジ（0 のときは非表示）
  - `sandbox`（サンドボックス有効時）
  - `← N agent(s)`（実行中のサブエージェント），`! N agent waiting` / `! confirm pending`（承認待ち）
  - `N task(s)`（バックグラウンドタスク），`N artifact(s)`
- 1 行目右: 作業フォルダ（`terminal_width` の右端に寄せる．長いときは先頭を `…` で省略）+ Remote Control がオンのとき緑の `⇄remote`
  - agy の入力 JSON には Remote Control の状態が含まれないため，agy を起動するときの環境変数 `AGY_RC=1` で判定する．`showRemoteControlOff: true` にするとオフのときに薄字の `⇄local` を出す
- 2 行目: context 使用率 / 5 時間 / 週間のクォータ（`quota` の `remaining_fraction` から使用率に換算．Gemini 系モデルは `gemini-*`，それ以外は `3p-*` のバケットを使う）/ 推定コスト（`cost.total_usd` がある場合）
- 色: 使用率 60% 以上で黄，85% 以上で赤

## 機能の切り替え

スクリプト冒頭の `FEATURES` で個別にオン・オフできます（`conversationTitle`，`remoteControlBadge`，`showRemoteControlOff`，`sandboxBadge`，`costSegment`，`subagentsBadge`，`tasksBadge`，`artifactsBadge`，`ansiColors`，`showModeLine`）．

## セットアップ

```bash
python scripts/setup.py --agy      # リポジトリ直下で実行
python scripts/setup.py --agy -f   # 配布先で直接編集された statusline.mjs も上書き
```

`~/.gemini/antigravity-cli/statusline.mjs` にコピーし，`~/.gemini/antigravity-cli/settings.json` の `statusLine` に `type: command`，`command: node …/statusline.mjs`，`enabled: true`，`stack_with_default: true` を設定します．`trustedWorkspaces` など他の設定は保持します．
