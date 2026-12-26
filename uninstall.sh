#!/usr/bin/env bash
# hermes-market-zh 卸载/还原脚本（macOS）
# 还原源码补丁、停用语言包插件，并用最近的备份 app 恢复（没有备份就重建）。
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
HERMES_HOME="${HERMES_HOME:-$HOME/.hermes}"
HERMES_ROOT="${HERMES_ROOT:-$HERMES_HOME/hermes-agent}"
PATCH="$HERE/patch/files.patch"

say() { printf '\033[1m%s\033[0m\n' "$*"; }

cd "$HERMES_ROOT"
if git apply --reverse --check "$PATCH" >/dev/null 2>&1; then
  say "→ 还原源码补丁"
  git apply -R "$PATCH"
else
  say "→ 源码没有已应用的补丁，跳过"
fi
rm -f "$HERMES_ROOT/apps/desktop/src/app/capabilities/catalog/catalog-zh.ts"

if command -v hermes >/dev/null 2>&1; then
  hermes plugins disable hermes-market-zh >/dev/null 2>&1 || true
fi
say "→ 已停用语言包插件（目录保留在 $HERMES_HOME/plugins/hermes-market-zh，可手动删除）"

ARCH="$(uname -m)"
[ "$ARCH" = "arm64" ] && TARGET="mac-arm64" || TARGET="mac"
CUR_APP="$HERMES_ROOT/apps/desktop/release/$TARGET/Hermes.app"
BK="$(ls -dt "$HERMES_ROOT/apps/desktop/build"/Hermes-backup-*.app 2>/dev/null | head -1 || true)"

say "→ 退出 Hermes 并恢复 app"
osascript -e 'quit app "Hermes"' >/dev/null 2>&1 || true
for _ in $(seq 1 20); do
  pgrep -f "$CUR_APP/Contents/MacOS/Hermes" >/dev/null || break
  sleep 0.5
done
pkill -TERM -f "$CUR_APP/Contents/MacOS/Hermes" 2>/dev/null || true
sleep 1

if [ -n "$BK" ] && [ -d "$BK" ]; then
  OLD="$HERMES_ROOT/apps/desktop/build/Hermes-unpatched-$(date +%Y%m%d-%H%M%S).app"
  [ -d "$CUR_APP" ] && mv "$CUR_APP" "$OLD"
  mv "$BK" "$CUR_APP"
  open "$CUR_APP"
  say "✓ 已还原为打补丁前的 app（备份已移回 $CUR_APP）"
else
  say "→ 没有备份 app，改为重新构建（Node >= 26）"
  NODE_BIN=""
  for cand in "${NODE_BIN:-}" "$HOME/.hermes/tools"/node-*/bin; do
    [ -n "$cand" ] && [ -x "$cand/node" ] || continue
    [ "$("$cand/node" -p 'process.versions.node.split(".")[0]')" -ge 26 ] && NODE_BIN="$cand" && break
  done
  [ -n "$NODE_BIN" ] || { echo "需要 Node >= 26"; exit 1; }
  PNPM_DIR="$(ls -d "$HOME/.hermes/tools"/pnpm-* 2>/dev/null | tail -1 || true)"
  export PATH="$NODE_BIN:${PNPM_DIR:+$PNPM_DIR:}$PATH"
  cd "$HERMES_ROOT/apps/desktop"
  pnpm run build >/dev/null
  pnpm run builder --dir --publish never >/dev/null
  open "$CUR_APP"
  say "✓ 已重建并恢复 Hermes Desktop"
fi
