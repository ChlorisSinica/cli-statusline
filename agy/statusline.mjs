// Antigravity CLI (agy) Custom Status Line Script
// Configured for "stack_with_default": true with items 2-4 enabled.
// Toggle individual features below as needed:
const FEATURES = {
  // [4] セッション情報 & サンドボックス
  conversationTitle: true, // 1行目左側に会話タイトルをスカイブルーで表示
  remoteControlBadge: true, // 起動時の AGY_RC=1 で右端に "⇄remote"（緑）を表示
  showRemoteControlOff: false, // Claude Code 同様、OFF 時は非表示（true にすると薄字で表示）
  sandboxBadge: true,      // サンドボックス有効時に "sandbox" バッジを表示
  costSegment: true,       // 2行目末尾に推定コスト ($0.xx) を表示（JSONに含まれる場合のみ）

  // [2] 稼働中のみ出現する動的バッジ (> 0 のときだけ表示)
  subagentsBadge: true,    // 稼働中・確認待ちのサブエージェント数 (例: "← 1 agent" / "! 1 waiting")
  tasksBadge: true,        // バックグラウンドタスク数 (例: "1 task")
  artifactsBadge: true,    // 生成された Artifact 数 (例: "1 artifact")

  // [3] ANSI カラーによるしきい値ハイライト (緑 -> 60%黄 -> 85%赤)
  ansiColors: true,

  // オプション: 標準バーと別に3行目(モード表示)も出す場合は true
  showModeLine: false,
};

const ANSI = {
  reset: "\x1b[0m",
  dim: "\x1b[2m",
  skyBlue: "\x1b[38;5;75m",
  brightGreen: "\x1b[92m",
  brightYellow: "\x1b[93m",
  brightRedBold: "\x1b[1;91m",
  brightBlue: "\x1b[94m",
  brightCyan: "\x1b[96m",
  // Claude Code 風: 緑の "⇄remote"（文字色のみ）
  rcOnColor: "\x1b[92m",
};

function paint(text, code) {
  if (!FEATURES.ansiColors || !code) return text;
  return `${code}${text}${ANSI.reset}`;
}

function usageColor(pct) {
  if (pct >= 85) return ANSI.brightRedBold;
  if (pct >= 60) return ANSI.brightYellow;
  return ANSI.brightGreen;
}

const BRAILLE = [" ", "⡀", "⣀", "⣄", "⣤", "⣦", "⣶", "⣷", "⣿"];

function brailleBar(pct, cells = 8) {
  const clamped = Math.max(0, Math.min(100, Number(pct) || 0));
  const steps = Math.round((clamped / 100) * cells * 8);
  let bar = "";
  for (let i = 0; i < cells; i++) {
    bar += BRAILLE[Math.max(0, Math.min(8, steps - i * 8))];
  }
  return bar;
}

function fmtTokens(n) {
  if (!n || n <= 0) return "0";
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
  if (n >= 1_000) return `${Math.round(n / 1_000)}k`;
  return `${Math.round(n)}`;
}

function fmtDuration(sec) {
  if (sec == null || sec < 0) return "-";
  const d = Math.floor(sec / 86400);
  const h = Math.floor((sec % 86400) / 3600);
  const m = Math.floor((sec % 3600) / 60);
  if (d > 0) return `${d}d${h}h`;
  if (h > 0) return `${h}h${m}m`;
  return `${m}m`;
}

function charWidth(cp) {
  if (
    cp >= 0x1100 &&
    (cp <= 0x115f ||
      cp === 0x2329 ||
      cp === 0x232a ||
      (cp >= 0x2e80 && cp <= 0xa4cf && cp !== 0x303f) ||
      (cp >= 0xac00 && cp <= 0xd7a3) ||
      (cp >= 0xf900 && cp <= 0xfaff) ||
      (cp >= 0xfe10 && cp <= 0xfe19) ||
      (cp >= 0xfe30 && cp <= 0xfe6f) ||
      (cp >= 0xff00 && cp <= 0xff60) ||
      (cp >= 0xffe0 && cp <= 0xffe6))
  ) {
    return 2;
  }
  return 1;
}

function displayWidth(str) {
  const clean = str.replace(/\x1b\[[0-9;]*m/g, "");
  let w = 0;
  for (const ch of clean) {
    w += charWidth(ch.codePointAt(0));
  }
  return w;
}

function truncateToWidth(str, maxCols) {
  if (displayWidth(str) <= maxCols) return str;
  let out = "";
  let w = 0;
  for (const ch of str) {
    const cw = charWidth(ch.codePointAt(0));
    if (w + cw + 1 > maxCols) break;
    out += ch;
    w += cw;
  }
  return `${out}…`;
}

function pickQuotaBuckets(quotaObj, isGemini) {
  if (!quotaObj || typeof quotaObj !== "object") return { q5h: null, q7d: null };

  const primary5h = isGemini ? "gemini-5h" : "3p-5h";
  const fallback5h = isGemini ? "3p-5h" : "gemini-5h";
  const primary7d = isGemini ? "gemini-weekly" : "3p-weekly";
  const fallback7d = isGemini ? "3p-weekly" : "gemini-weekly";

  let q5h = quotaObj[primary5h] ?? null;
  let q7d = quotaObj[primary7d] ?? null;

  const entries = Object.entries(quotaObj);
  if (!q5h) {
    const match =
      entries.find(([k]) => /5h|5-hour/i.test(k) && (isGemini ? /gemini/i.test(k) : !/gemini/i.test(k))) ??
      entries.find(([k]) => /5h|5-hour/i.test(k));
    q5h = match?.[1] ?? quotaObj[fallback5h] ?? null;
  }
  if (!q7d) {
    const match =
      entries.find(([k]) => /week|7d/i.test(k) && (isGemini ? /gemini/i.test(k) : !/gemini/i.test(k))) ??
      entries.find(([k]) => /week|7d/i.test(k));
    q7d = match?.[1] ?? quotaObj[fallback7d] ?? null;
  }

  return { q5h, q7d };
}

let raw = "";
for await (const chunk of process.stdin) {
  raw += chunk;
}

let data = {};
try {
  data = JSON.parse(raw || "{}");
} catch {
  data = {};
}

const rawModel = data.model?.display_name ?? data.model?.id ?? "Antigravity";
const termWidth = Number(data.terminal_width) > 20 ? Number(data.terminal_width) : 100;
const dotSep = paint(" · ", ANSI.dim);

// ─────────────────────────────────────────────────────────────
// Line 1: [Title · sandbox · ← agents · tasks · artifacts] ... CWD [⇄remote]
// ─────────────────────────────────────────────────────────────
const statusBadges = [];

if (FEATURES.sandboxBadge && data.sandbox?.enabled) {
  statusBadges.push(paint("sandbox", ANSI.brightBlue));
}

if (FEATURES.subagentsBadge) {
  const subs = Array.isArray(data.subagents) ? data.subagents : [];
  const waitingCount = subs.filter((a) => a.status === "waiting").length;
  const runningCount = subs.filter((a) => !a.status || a.status === "running").length;
  if (waitingCount > 0) {
    statusBadges.push(paint(`! ${waitingCount} agent waiting`, ANSI.brightYellow));
  } else if (data.tool_confirmation_pending) {
    statusBadges.push(paint("! confirm pending", ANSI.brightYellow));
  }
  if (runningCount > 0) {
    statusBadges.push(paint(`← ${runningCount} agent${runningCount > 1 ? "s" : ""}`, ANSI.brightCyan));
  }
}

if (FEATURES.tasksBadge) {
  const taskCount = Number(data.task_count) || 0;
  if (taskCount > 0) {
    statusBadges.push(paint(`${taskCount} task${taskCount > 1 ? "s" : ""}`, ANSI.brightBlue));
  }
}

if (FEATURES.artifactsBadge) {
  const artCount = Number(data.artifact_count) || 0;
  if (artCount > 0) {
    statusBadges.push(`${artCount} artifact${artCount > 1 ? "s" : ""}`);
  }
}

let rcSuffix = "";
if (FEATURES.remoteControlBadge) {
  const rcVal = (process.env.AGY_RC ?? "").trim().toLowerCase();
  const isRcOn = rcVal === "1" || rcVal === "true" || rcVal === "on";
  if (isRcOn) {
    rcSuffix = ` ${paint("⇄remote", ANSI.rcOnColor)}`;
  } else if (FEATURES.showRemoteControlOff) {
    rcSuffix = ` ${paint("⇄local", ANSI.dim)}`;
  }
}

let dir = (data.workspace?.current_dir ?? data.cwd ?? "").replace(/\\/g, "/");
const rcWidth = displayWidth(rcSuffix);
const badgesJoined = statusBadges.join(dotSep);
const badgesWidth = badgesJoined ? displayWidth(badgesJoined) + 3 : 0;

const leftBadges = [];
if (FEATURES.conversationTitle) {
  const title = (data.conversation_title ?? "").trim();
  if (title) {
    const availForTitle = Math.min(48, Math.max(12, termWidth - displayWidth(dir) - rcWidth - badgesWidth - 6));
    leftBadges.push(paint(truncateToWidth(title, availForTitle), ANSI.skyBlue));
  } else {
    leftBadges.push(paint("new session", ANSI.dim));
  }
}
leftBadges.push(...statusBadges);

// Fallback if all Line 1 left items are turned off
if (leftBadges.length === 0) {
  const parenMatch = rawModel.match(/\(([^)]+)\)\s*$/);
  const baseModel = rawModel.replace(/\s*\([^)]+\)\s*$/, "");
  const effortVal = data.model?.effort ?? (parenMatch ? parenMatch[1].toLowerCase() : "");
  leftBadges.push(`${baseModel}${effortVal ? ` [${effortVal}]` : ""}`);
}

const left1 = `  ${leftBadges.join(dotSep)}`;
const leftWidth = displayWidth(left1);
const maxDirWidth = Math.max(12, termWidth - leftWidth - rcWidth - 4);
while (displayWidth(dir) > maxDirWidth && dir.length > 4) {
  dir = "…" + dir.slice(2);
}
const right1 = `${paint(dir, ANSI.dim)}${rcSuffix}`;
const gap = Math.max(2, termWidth - leftWidth - displayWidth(right1));
const line1 = `${left1}${" ".repeat(gap)}${right1}`;

// ─────────────────────────────────────────────────────────────
// Line 2: ctx │ 5h │ 7d [│ $cost]
// ─────────────────────────────────────────────────────────────
function renderMeter(label, pct, detail) {
  const color = usageColor(pct);
  const barAndPct = paint(`${brailleBar(pct)} ${String(pct).padStart(2)}%`, color);
  const detailStr = detail ? ` ${paint(detail, ANSI.dim)}` : "";
  return `${paint(label, ANSI.dim)} ${barAndPct}${detailStr}`;
}

const cw = data.context_window ?? {};
const ctxPct = Math.round(cw.used_percentage ?? 0);
const maxTok = cw.context_window_size ?? 0;
const u = cw.current_usage;
const usedTok = u
  ? (u.input_tokens ?? 0) +
    (u.output_tokens ?? 0) +
    (u.cache_creation_input_tokens ?? 0) +
    (u.cache_read_input_tokens ?? 0)
  : 0;

const tokDetail = maxTok > 0 ? `(${fmtTokens(usedTok)}/${fmtTokens(maxTok)})` : "";
const segs = [renderMeter("ctx", ctxPct, tokDetail)];

const isGemini = /gemini|neon|carbon|hydrogen|orchestrator/i.test(rawModel);
const { q5h, q7d } = pickQuotaBuckets(data.quota, isGemini);

if (q5h && !q5h.disabled && typeof q5h.remaining_fraction === "number") {
  const used5h = Math.round(Math.max(0, Math.min(1, 1 - q5h.remaining_fraction)) * 100);
  segs.push(renderMeter("5h", used5h, `(${fmtDuration(q5h.reset_in_seconds)})`));
}
if (q7d && !q7d.disabled && typeof q7d.remaining_fraction === "number") {
  const used7d = Math.round(Math.max(0, Math.min(1, 1 - q7d.remaining_fraction)) * 100);
  segs.push(renderMeter("7d", used7d, `(${fmtDuration(q7d.reset_in_seconds)})`));
}

if (FEATURES.costSegment && typeof data.cost?.total_usd === "number" && data.cost.total_usd > 0) {
  const usd = data.cost.total_usd;
  const formatted = usd < 0.01 ? `$${usd.toFixed(4)}` : `$${usd.toFixed(2)}`;
  segs.push(paint(formatted, ANSI.dim));
}

const barSep = paint(" │ ", ANSI.dim);
const line2 = `  ${segs.join(barSep)}`;

const lines = [line1, line2];

if (FEATURES.showModeLine) {
  const mode = data.cycle_mode;
  const modeText = mode
    ? `⏵⏵ ${mode} mode on (shift+tab to cycle)`
    : `⏵ default mode (shift+tab to cycle)`;
  lines.push(`  ${paint(modeText, ANSI.dim)}`);
}

process.stdout.write(lines.join("\n"));
