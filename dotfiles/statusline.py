#!/usr/bin/env python3
"""2-line braille statusline.

line 1: model [effort] │ session title          path  branch*↑n  PR  worktree
line 2: ctx bar │ 5h bar │ 7d bar │ prompt cache
"""
import json, os, re, subprocess, sys, tempfile, time, unicodedata
from datetime import datetime, timezone
from pathlib import Path

if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

raw = sys.stdin.buffer.read().decode('utf-8', errors='replace')
data = json.loads(raw)

STATE_DIR = Path(tempfile.gettempdir()) / 'claude-statusline'
SESSION = re.sub(r'[^A-Za-z0-9_-]', '_', str(data.get('session_id') or 'nosession'))

# Touch ~/.claude/statusline-debug to record the last input of every session
# (plus the CLAUDE* environment) under %TEMP%/claude-statusline/.
if (Path.home() / '.claude' / 'statusline-debug').exists():
    try:
        STATE_DIR.mkdir(exist_ok=True)
        env = {k: v for k, v in os.environ.items()
               if k.startswith(('CLAUDE', 'COLUMNS')) and not re.search(r'KEY|TOKEN|SECRET', k)}
        (STATE_DIR / f'{SESSION}.input.json').write_text(
            json.dumps({'t': time.time(), 'input': data, 'env': env}, ensure_ascii=False, indent=1),
            encoding='utf-8')
        if not (data.get('effort') or {}).get('level'):
            with open(STATE_DIR / 'noeffort.log', 'a', encoding='utf-8') as log:
                log.write(json.dumps({
                    'time': datetime.now().isoformat(timespec='seconds'),
                    'session': SESSION, 'version': data.get('version'),
                    'model': (data.get('model') or {}).get('id'),
                    'cwd': data.get('cwd'), 'CLAUDE_EFFORT': os.environ.get('CLAUDE_EFFORT'),
                    'has_usage': bool((data.get('context_window') or {}).get('current_usage')),
                }, ensure_ascii=False) + '\n')
    except Exception:
        pass

BRAILLE = ' ⣀⣄⣤⣦⣶⣷⣿'
R = '\033[0m'
DIM = '\033[2m'
GREEN = '\033[38;2;80;200;80m'
YELLOW = '\033[38;2;230;190;60m'
RED = '\033[38;2;255;90;60m'
TITLE_COLOR = '\033[38;2;120;180;240m'
ANSI_RE = re.compile(r'\x1b\[[0-9;]*m')

GIT_TTL = 5          # seconds a cached git result stays fresh
GIT_TIMEOUT = 1.5    # give up on slow repos (e.g. SMB shares) instead of stalling
TITLE_MAX = 40       # display columns for the session title


def char_width(ch):
    if unicodedata.combining(ch):
        return 0
    return 2 if unicodedata.east_asian_width(ch) in ('W', 'F') else 1


def visible_len(s):
    return sum(char_width(c) for c in ANSI_RE.sub('', s))


def truncate(s, width):
    out, w = '', 0
    for c in s:
        cw = char_width(c)
        if w + cw > width - 1:
            return out + '…'
        out += c
        w += cw
    return out


def gradient(pct):
    if pct < 50:
        r = int(pct * 5.1)
        return f'\033[38;2;{r};200;80m'
    g = int(200 - (pct - 50) * 4)
    return f'\033[38;2;255;{max(g, 0)};60m'


def braille_bar(pct, width=8):
    level = min(max(pct, 0), 100) / 100
    bar = ''
    for i in range(width):
        seg_start, seg_end = i / width, (i + 1) / width
        if level >= seg_end:
            bar += BRAILLE[7]
        elif level <= seg_start:
            bar += BRAILLE[0]
        else:
            frac = (level - seg_start) / (seg_end - seg_start)
            bar += BRAILLE[min(int(frac * 7), 7)]
    return bar


def fmt_tokens(tokens):
    if tokens >= 1_000_000:
        v = tokens / 1_000_000
        return f'{v:.1f}M' if v < 10 else f'{int(v)}M'
    if tokens >= 1_000:
        v = tokens / 1_000
        return f'{v:.1f}k' if v < 10 else f'{int(v)}k'
    return str(tokens)


def fmt_time(seconds):
    if seconds <= 0:
        return 'now'
    h, m = int(seconds // 3600), int((seconds % 3600) // 60)
    if h >= 24:
        d, h2 = divmod(h, 24)
        return f'{d}d{h2}h' if h2 else f'{d}d'
    if h > 0:
        return f'{h}h{m:02d}m' if m else f'{h}h'
    return f'{m}m'


def seconds_until(epoch):
    if epoch is None:
        return None
    try:
        if isinstance(epoch, (int, float)):
            return max(epoch - time.time(), 0)
        dt = datetime.fromisoformat(str(epoch).replace('Z', '+00:00'))
        return max((dt - datetime.now(timezone.utc)).total_seconds(), 0)
    except Exception:
        return None


def tilde_path(p):
    if not p:
        return ''
    home, posix = Path.home().as_posix(), Path(p).as_posix()
    return '~' + posix[len(home):] if posix.startswith(home) else posix


# ---------- git (not in the stdin JSON: run git, cached per session) ----------

def git_info(cwd):
    if not cwd:
        return None
    cache = STATE_DIR / f'{SESSION}.git.json'
    try:
        c = json.loads(cache.read_text(encoding='utf-8'))
        if c.get('cwd') == cwd and time.time() - c.get('t', 0) < GIT_TTL:
            return c.get('git')
    except Exception:
        pass

    info = None
    try:
        out = subprocess.run(
            ['git', '-C', cwd, '--no-optional-locks', 'status', '--porcelain=v2', '--branch'],
            capture_output=True, text=True, encoding='utf-8', timeout=GIT_TIMEOUT,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
        )
        if out.returncode == 0:
            head = oid = ''
            ahead = behind = 0
            dirty = False
            for line in out.stdout.splitlines():
                if line.startswith('# branch.head '):
                    head = line[14:]
                elif line.startswith('# branch.oid '):
                    oid = line[13:]
                elif line.startswith('# branch.ab '):
                    a, b = line[12:].split()
                    ahead, behind = int(a), -int(b)
                elif line and not line.startswith('#'):
                    dirty = True
            if head == '(detached)':
                head = oid[:7]
            info = {'branch': head, 'dirty': dirty, 'ahead': ahead, 'behind': behind}
    except Exception:
        info = None

    try:
        STATE_DIR.mkdir(exist_ok=True)
        cache.write_text(json.dumps({'cwd': cwd, 't': time.time(), 'git': info}), encoding='utf-8')
    except Exception:
        pass
    return info


# ---------- segments ----------

def seg_ctx(ctx, detail=True):
    pct = ctx.get('used_percentage')
    if pct is None:
        return None
    # Since v2.1.336 used_percentage is measured against the auto-compact
    # window, so derive the token count from the usage itself.
    usage = ctx.get('current_usage') or {}
    used = sum(usage.get(k) or 0 for k in
               ('input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens'))
    if not used:
        used = ctx.get('total_input_tokens') or 0
    size = ctx.get('context_window_size')
    tok = f' {DIM}({fmt_tokens(used)}/{fmt_tokens(size)}){R}' if detail and used and size else ''
    return f'{DIM}ctx{R} {gradient(pct)}{braille_bar(pct)}{R} {round(pct)}%{tok}'


def seg_rate(label, rl):
    pct = (rl or {}).get('used_percentage')
    if pct is None:
        return None
    secs = seconds_until(rl.get('resets_at'))
    rem = f' {DIM}({fmt_time(secs)}){R}' if secs is not None else ''
    return f'{DIM}{label}{R} {gradient(pct)}{braille_bar(pct)}{R} {round(pct)}%{rem}'


def seg_cache(pc):
    if not pc or not pc.get('caching_observed'):
        return None
    if pc.get('warm'):
        secs = seconds_until(pc.get('expires_at'))
        return f'{DIM}cache {fmt_time(secs)}{R}' if secs is not None else None
    return f'{YELLOW}cache cold{R}'


def seg_git(g):
    if not g or not g.get('branch'):
        return ''
    s = f'{DIM}⎇{R} {g["branch"]}'
    if g.get('dirty'):
        s += f'{YELLOW}*{R}'
    if g.get('ahead'):
        s += f'{DIM}↑{g["ahead"]}{R}'
    if g.get('behind'):
        s += f'{DIM}↓{g["behind"]}{R}'
    return s


PR_STYLE = {
    'approved': (GREEN, '✓'),
    'changes_requested': (RED, '✗'),
    'pending': (YELLOW, '●'),
    'draft': (DIM, '◌'),
}


def seg_pr(pr):
    if not pr or pr.get('number') is None:
        return ''
    col, mark = PR_STYLE.get(pr.get('review_state'), ('', ''))
    prefix = '!' if pr.get('kind') == 'mr' else '#'
    return f'{col}{prefix}{pr["number"]}{mark}{R}'


# ---------- Remote Control (not in the stdin JSON) ----------
# Undocumented: while Remote Control is on, Claude Code's own session record
# ~/.claude/sessions/<pid>.json carries a bridgeSessionId. CLAUDE_PID names
# that file; the sessionId check guards against a reused pid.

def remote_control_on():
    sid = data.get('session_id')
    sessions = Path.home() / '.claude' / 'sessions'
    pid = os.environ.get('CLAUDE_PID', '')
    files = [sessions / f'{pid}.json'] if pid.isdigit() else []
    try:
        files += [p for p in sessions.glob('*.json') if p not in files]
    except Exception:
        pass
    for p in files:
        try:
            s = json.loads(p.read_text(encoding='utf-8'))
        except Exception:
            continue
        if sid and s.get('sessionId') == sid:
            return bool(s.get('bridgeSessionId'))
    return False


# ---------- assemble ----------

model = (data.get('model') or {}).get('display_name', 'Claude')
# effort.level is sometimes missing from the input (seen in some sessions);
# Claude Code also exports the session's effort to child processes.
effort = (data.get('effort') or {}).get('level') or os.environ.get('CLAUDE_EFFORT')
left1 = model
if effort:
    left1 += f' {DIM}[{effort}]{R}'
if data.get('fast_mode'):
    left1 += f' {YELLOW}fast{R}'
title = data.get('session_name')
if title:
    left1 += f' {DIM}│{R} {TITLE_COLOR}{truncate(title, TITLE_MAX)}{R}'

ws = data.get('workspace') or {}
cwd = ws.get('current_dir') or data.get('cwd') or ''
right1_parts = [f'{DIM}{tilde_path(ws.get("project_dir") or cwd)}{R}']
git_seg = seg_git(git_info(cwd))
if git_seg:
    right1_parts.append(git_seg)
pr_seg = seg_pr(data.get('pr'))
if pr_seg:
    right1_parts.append(pr_seg)
wt = (data.get('worktree') or {}).get('name') or ws.get('git_worktree')
if wt:
    right1_parts.append(f'{DIM}wt:{R}{wt}')
if remote_control_on():
    right1_parts.append(f'{GREEN}⇄ remote{R}')
right1 = ' '.join(right1_parts)

try:
    cols = int(os.environ.get('COLUMNS', '0')) - 4   # docs: leave 4 columns
except ValueError:
    cols = 0

sep = f' {DIM}│{R} '
rl = data.get('rate_limits') or {}


def build_line2(compact):
    return sep.join(s for s in (
        seg_ctx(data.get('context_window') or {}, detail=not compact),
        seg_rate('5h', rl.get('five_hour')),
        seg_rate('7d', rl.get('seven_day')),
        None if compact else seg_cache(data.get('prompt_cache')),
    ) if s)


line2 = build_line2(compact=False)
if cols > 0 and visible_len(line2) > cols:
    line2 = build_line2(compact=True)

w_left, w_right = visible_len(left1), visible_len(right1)
# Right-align to the terminal edge given by COLUMNS; without it, to the end
# of line 2. Too narrow: the path moves to its own line, still right-aligned.
width = cols if cols > 0 else max(visible_len(line2), w_left + 2 + w_right)
if w_left + 2 + w_right <= width:
    line1 = f'{left1}{" " * (width - w_left - w_right)}{right1}'
else:
    line1 = f'{left1}\n{" " * max(width - w_right, 0)}{right1}'
print(line1 + (f'\n{line2}' if line2 else ''), end='')
