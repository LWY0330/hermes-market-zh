# hermes-market-zh

Hermes Desktop「Hermes 市场」（Capabilities）简体中文汉化 —— **界面词条 + 插件目录内容** 两件套，可分享。

## 组成

| 部分 | 作用 | 机制 |
|---|---|---|
| `plugin/` | 补齐 Hermes 内置 zh 缺失的 89 条界面词条（Discover、Official Plugins、徽章、排序筛选、开发者模式…） | 官方「语言包插件」（`provides_locales: zh`，纯 YAML，无代码） |
| `patch/files.patch` | ① 插件简介中文覆盖 ② 9 个插件分类名/简介中文 ③ 已安装/内置插件（看板、电台、机器人、磁盘清理、安全指引、Token 速度）的名称+简介 ④ 来源标签（Official→官方、Bundled→内置…） ⑤ 硬编码标题 “Hermes Market” → “Hermes 市场” | 桌面端源码补丁（11 个文件小改；`catalog-zh.ts` 由安装时 `scripts/gen_catalog_zh.py` 生成） |
| `data/plugins-zh.json` | **全量目录插件中文字典：3332 条**（官方 29 + 认证 23 + 社区 3270 + 无层级 10，v0.2 全量机翻） | — |
| `data/installed-zh.json` | 已安装/内置插件的中文名称+简介（按包名或 `desktop:<id>`，含桌面端内置插件） | — |

中文覆盖只在界面语言为**简体中文**时生效，其它语言回退英文。

## 安装（macOS，需 Node ≥ 26 用于重建桌面端）

```bash
git clone <本仓库> ~/hermes-market-zh
cd ~/hermes-market-zh && ./install.sh
```

脚本会：装并启用语言包插件 → 打补丁 → 用 Node 26 构建渲染层 + 重新打包 Hermes.app → 退出旧 app、备份、换上新的并重开。

- 自定义路径：`HERMES_HOME=... HERMES_ROOT=... ./install.sh`
- Node 26 查找顺序：`$NODE_BIN` → `~/.hermes/tools/node-*/bin`

## 卸载 / 还原

```bash
./uninstall.sh
```

还原源码补丁、停用语言包插件，并把最近一次备份的 app 换回来（`apps/desktop/build/Hermes-backup-*.app`）。

## 注意

- **`hermes update` 之后**：源码补丁可能被覆盖，重跑 `./install.sh` 即可（幂等）；若上游改动了补丁涉及的文件导致 `git apply` 失败，需要先更新 `patch/files.patch`。
- 本汉化只翻「静态内容」：插件简介 / 分类 / 界面文案。插件名、作者（Touchdesigner、NouResearch）保留原文。
- **v0.2.0 覆盖范围**：目录全部 **3332** 条插件简介（官方/认证/社区全量机翻）+ 全部插件分类 + 6 个内置插件 + 界面 89 条词条。**技能页（skills feed）仍为英文**，属另一套数据结构，后续再补。

## 定期更新（方案 1：同步脚本）

官方/认证目录出现新插件、或已有插件改了简介时，用同步脚本增量更新：

```bash
python3 scripts/sync_catalog.py --check                 # 只看差异：新增 / 变更 / 下架
python3 scripts/sync_catalog.py --translate             # 用 MiniMax 机翻新增/变更条目并写回 data/
python3 scripts/sync_catalog.py --translate --build     # 翻译后直接重建并重装（调用 install.sh）
```

- 数据源：`hermes-agent/plugin-catalog/*.yaml`（跟随 `hermes update` 自动变新），层级默认 `official,verified`
- 状态记录在 `data/plugins-src.json`（每条英文简介的 sha1），用于发现「简介被改」的条目
- 机翻需要 `~/.hermes/.env` 里的 `MINIMAX_CN_API_KEY`（`--model` / `--base-url` 可换）
- 想全量跟进社区插件：加 `--tiers official,verified,community`（3270 条，耗时/费用高）

## 分享

- 推 GitHub：`git init && git add -A && git commit -m init && gh repo create hermes-market-zh --public --source=. --push`（国内 git 协议连不上时用 `python3 scripts/push_github.py`，走 GitHub API）
- 别人使用：`git clone https://github.com/LWY0330/hermes-market-zh ~/hermes-market-zh && cd ~/hermes-market-zh && ./install.sh`
- 国内无代理下载：
  - Gitee 镜像：`git clone https://gitee.com/<你的>/hermes-market-zh ~/hermes-market-zh`（Gitee 支持“从 GitHub 导入仓库”一键建镜像）
  - 或直接用 zip：`dist/hermes-market-zh-0.2.0.zip`（解压后进目录跑 `./install.sh`）
- 只装界面语言包（不需要改桌面端）：把 `plugin/` 目录发给对方放到 `~/.hermes/plugins/hermes-market-zh/` 再 `hermes plugins enable hermes-market-zh`；但插件简介汉化（补丁）不包含在内
- 前置条件：macOS、源码安装的 Hermes（`~/.hermes/hermes-agent`）、Node ≥ 26（`install.sh` 会自动找 `~/.hermes/tools/node-*/bin`）

## 扩展词条（批次 2/3）

1. 往 `data/plugins-zh.json` 增加 `"<插件名>": "中文简介"`（插件名 = `plugin-catalog/<name>.yaml` 的 `name`）。
2. 重新生成 `catalog-zh.ts` 并打到源码：

```bash
python3 scripts/gen_catalog_zh.py            # 读 data/plugins-zh.json → 写 <hermes-root>/apps/desktop/.../catalog-zh.ts
cd ~/.hermes/hermes-agent && git diff > ~/hermes-market-zh/patch/files.patch
```

3. 重跑 `./install.sh`（会跳过已应用的补丁——先 `git apply -R patch/files.patch` 或 `./uninstall.sh` 的源码部分再打）。

## 目录

```
hermes-market-zh/
├── install.sh / uninstall.sh
├── plugin/                 # 语言包插件
│   ├── plugin.yaml
│   └── locales/{zh.yaml, zh.desktop.yaml}
├── patch/files.patch       # 桌面端源码补丁（git diff，可直接 git apply）
├── data/plugins-zh.json    # 目录插件中文字典（批次 1）
├── data/installed-zh.json  # 已安装/内置插件中文（名称 + 简介）
└── scripts/gen_catalog_zh.py
```
