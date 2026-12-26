#!/usr/bin/env python3
"""从 data/plugins-zh.json + data/installed-zh.json 生成桌面端 catalog-zh.ts。

包含：插件简介中文覆盖（词汇表）、已安装/内置插件的名称+简介、插件分类名/简介、
来源标签（Official/Bundled/…）、以及对应的查询函数。

用法：
    python3 scripts/gen_catalog_zh.py [hermes_root]
默认 hermes_root = $HERMES_ROOT 或 ~/.hermes/hermes-agent。
"""
import json, os, sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
root = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('HERMES_ROOT') or os.path.expanduser('~/.hermes/hermes-agent')
out_path = os.path.join(root, 'apps/desktop/src/app/capabilities/catalog/catalog-zh.ts')

zh = json.load(open(os.path.join(HERE, 'data/plugins-zh.json')))
installed_path = os.path.join(HERE, 'data/installed-zh.json')
installed = json.load(open(installed_path)) if os.path.exists(installed_path) else {}

cats = {
    'desktop': ('桌面', 'Hermes 桌面端的面板、标签页与视图'),
    'memory': ('记忆', '记忆提供商与上下文引擎'),
    'platform': ('平台', '消息与频道适配器'),
    'web': ('网页与浏览器', '搜索后端、内容提取与浏览器控制'),
    'tools': ('工具', '智能体可以调用的新工具'),
    'voice': ('语音', '语音、TTS 与实时音频'),
    'automation': ('自动化', '钩子、唤醒触发器与会话自动化'),
    'models': ('模型', '模型与推理提供商'),
    'general': ('通用', '跨多个领域的插件'),
}

# 目录里 entry.source 的显示名（列表角标、筛选器、来源徽章共用）
source_labels = {
    'official': '官方',
    'verified': '认证',
    'community': '社区',
    'bundled': '内置',
    'built-in': '内置',
    'user': '用户安装',
    'git': 'Git 安装',
    'local': '本地',
    'catalog': '目录',
}

def js(s):
    return json.dumps(s, ensure_ascii=False)

L = []
L.append('// hermes-market-zh 补丁：Hermes 市场中文覆盖层（目录简介 · 已安装/内置插件 · 分类 · 来源标签）。')
L.append('// 由 hermes-market-zh/scripts/gen_catalog_zh.py 生成；仅当界面语言为简体中文（zh）时生效，其余语言回退英文原数据。')
L.append("import { getRuntimeI18nLocale } from '@/i18n/runtime'")
L.append('')
L.append('/** 目录条目（插件市场 feed）简介：key 为插件名。 */')
L.append('export const ZH_PLUGIN_DESCRIPTIONS: Record<string, string> = {')
for k in sorted(zh):
    L.append(f'  {js(k)}: {js(zh[k])},')
L.append('}')
L.append('')
L.append('/** 已安装/内置插件（Plugins 页的已安装列表，含应用内置插件）：key 为包名或 desktop:<id>。 */')
L.append('export const ZH_INSTALLED_PLUGINS: Record<string, { name?: string; description: string }> = {')
for k in sorted(installed):
    v = installed[k]
    entry = {}
    if v.get('name'):
        entry['name'] = v['name']
    entry['description'] = v.get('description', '')
    fields = ', '.join(f'{js(fk)}: {js(fv)}' for fk, fv in entry.items())
    L.append(f'  {js(k)}: {{ {fields} }},')
L.append('}')
L.append('')
L.append('export const ZH_PLUGIN_CATEGORIES: Record<string, { label: string; blurb: string }> = {')
for k, (label, blurb) in cats.items():
    L.append(f'  {js(k)}: {{ label: {js(label)}, blurb: {js(blurb)} }},')
L.append('}')
L.append('')
L.append('/** 目录条目 source 字段（official / verified / bundled / …）的显示名。 */')
L.append('export const ZH_SOURCE_LABELS: Record<string, string> = {')
for k, v in source_labels.items():
    L.append(f'  {js(k)}: {js(v)},')
L.append('}')
L.append('')
L.append("const isZh = () => getRuntimeI18nLocale() === 'zh'")
L.append('')
L.append('/** 目录插件简介的中文覆盖；没有对应词条或当前不是中文界面时返回 undefined。 */')
L.append('export function zhPluginDescription(name: string): string | undefined {')
L.append('  return isZh() ? ZH_PLUGIN_DESCRIPTIONS[name] : undefined')
L.append('}')
L.append('')
L.append('/** 已安装/内置插件（按包 key：包名或 desktop:<id>）的中文名称与简介。 */')
L.append('export function zhInstalledPlugin(key: string): { name?: string; description: string } | undefined {')
L.append('  return isZh() ? ZH_INSTALLED_PLUGINS[key] : undefined')
L.append('}')
L.append('')
L.append('/** 插件分类名（PLUGIN_CATEGORIES）的中文覆盖。 */')
L.append('export function zhPluginCategoryLabel(key: string, fallback?: string): string | undefined {')
L.append('  if (!isZh()) return fallback')
L.append('  return ZH_PLUGIN_CATEGORIES[key]?.label ?? fallback')
L.append('}')
L.append('')
L.append('/** 插件分类简介的中文覆盖。 */')
L.append('export function zhPluginCategoryBlurb(key: string, fallback?: string): string | undefined {')
L.append('  if (!isZh()) return fallback')
L.append('  return ZH_PLUGIN_CATEGORIES[key]?.blurb ?? fallback')
L.append('}')
L.append('')
L.append('/** source 字段（official / verified / community / bundled / …）的中文显示名。 */')
L.append('export function zhSourceLabel(source: string | undefined): string | undefined {')
L.append('  if (!isZh() || !source) return undefined')
L.append('  return ZH_SOURCE_LABELS[source]')
L.append('}')
L.append('')

open(out_path, 'w').write('\n'.join(L))
print(f'wrote {out_path} ({len(zh)} descriptions, {len(installed)} installed entries)')
