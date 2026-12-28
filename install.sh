#!/usr/bin/env bash
# hermes-market-zh 安装脚本（macOS）
# 1) 装语言包插件（界面词条）  2) 打补丁（插件简介/分类/标题）  3) 重建并替换 Hermes Desktop
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
HERMES_HOME="${HERMES_HOME:-$HOME/.hermes}"
HERMES_ROOT="${HERMES_ROOT:-$HERMES_HOME/hermes-agent}"
PATCH="$HERE/patch/files.patch"

say()  { printf '\033[1m%s\033[0m\n' "$*"; }
warn() { printf '\033[33m%s\033[0m\n' "$*"; }
die()  { printf '\033[31m%s\033[0m\n' "$*" >&2; exit 1; }

[ -d "$HERMES_ROOT/apps/desktop" ] || die "找不到 Hermes 源码目录: $HERMES_ROOT（用 HERMES_ROOT=... 指定）"

# ---------- 1. 语言包插件 ----------
say "→ 安装语言包插件到 $HERMES_HOME/plugins/hermes-market-zh"
mkdir -p "$HERMES_HOME/plugins"
rm -rf "$HERMES_HOME/plugins/hermes-market-zh"
cp -R "$HERE/plugin" "$HERMES_HOME/plugins/hermes-market-zh"
if command -v hermes >/dev/null 2>&1; then
  hermes plugins enable hermes-market-zh || true
fi

# ---------- 2. 补丁 ----------
cd "$HERMES_ROOT"
if git apply --reverse --check "$PATCH" >/dev/null 2>&1; then
  say "→ 补丁已存在，跳过"
elif git apply --check "$PATCH" >/dev/null 2>&1; then
  say "→ 应用桌面端补丁"
  git apply "$PATCH"
else
  die "补丁和当前 Hermes 版本对不上（可能刚执行过 hermes update）。请先更新本仓库的补丁，或手动检查。"
fi

# ---------- 2.5 生成中文词典 ----------
say "→ 生成中文词典 catalog-zh.ts"
python3 "$HERE/scripts/gen_catalog_zh.py" "$HERMES_ROOT"

# ---------- 3. 选 Node >= 26 + pnpm ----------
NODE_BIN=""
for cand in "${NODE_BIN:-}" "$HOME/.hermes/tools"/node-*/bin; do
  [ -n "$cand" ] && [ -x "$cand/node" ] || continue
  major="$("$cand/node" -p 'process.versions.node.split(".")[0]')"
  [ "$major" -ge 26 ] && NODE_BIN="$cand" && break
done
[ -n "$NODE_BIN" ] || die "需要 Node >= 26 来构建桌面端（放到 ~/.hermes/tools/node-*/bin 或用 NODE_BIN=... 指定）"
PNPM_DIR="$(ls -d "$HOME/.hermes/tools"/pnpm-* 2>/dev/null | tail -1 || true)"
export PATH="$NODE_BIN:${PNPM_DIR:+$PNPM_DIR:}$PATH"

# ---------- 4. 构建 + 打包到暂存目录 ----------
say "→ 构建渲染层（node $(node -v), pnpm $(pnpm -v)）"
cd "$HERMES_ROOT/apps/desktop"
pnpm run build >/dev/null
STAGE="build/pack-zh"
say "→ 打包到 $STAGE"
pnpm run builder --dir --publish never --config.directories.output="$STAGE" >/dev/null

ARCH="$(uname -m)"
[ "$ARCH" = "arm64" ] && TARGET="mac-arm64" || TARGET="mac"
NEW_APP="$HERMES_ROOT/apps/desktop/$STAGE/$TARGET/Hermes.app"
REL_DIR="$HERMES_ROOT/apps/desktop/release/$TARGET"
CUR_APP="$REL_DIR/Hermes.app"
[ -d "$NEW_APP" ] || die "打包失败：找不到 $NEW_APP"

# ---------- 5. 替换当前 app（退出 → 备份 → 换上 → 重开） ----------
say "→ 退出 Hermes Desktop 并替换 app"
osascript -e 'quit app "Hermes"' >/dev/null 2>&1 || true
for _ in $(seq 1 20); do
  pgrep -f "$CUR_APP/Contents/MacOS/Hermes" >/dev/null || break
  sleep 0.5
done
pgrep -f "$CUR_APP/Contents/MacOS/Hermes" >/dev/null && pkill -TERM -f "$CUR_APP/Contents/MacOS/Hermes" || true
sleep 1
if [ -d "$CUR_APP" ]; then
  BK="$HERMES_ROOT/apps/desktop/build/Hermes-backup-$(date +%Y%m%d-%H%M%S).app"
  mv "$CUR_APP" "$BK"
  say "  旧版本备份 → $BK"
fi
mkdir -p "$REL_DIR"
mv "$NEW_APP" "$CUR_APP"
open "$CUR_APP"

say "✓ 完成：已启用 zh 语言包 + 中文插件目录（批次 1）+ 重建 Hermes Desktop。"
say "  打开 Hermes 市场（左侧插头图标）即可看到效果。"
