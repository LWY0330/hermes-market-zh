#!/usr/bin/env python3
"""hermes-market-zh 目录同步脚本（方案 1：定期更新词典）。

对比 Hermes 官方插件目录（hermes-agent/plugin-catalog/*.yaml，跟随 hermes update 更新）
与本地中文字典 data/plugins-zh.json：
  - NEW     目录里出现了、词典里还没有的插件
  - CHANGED 已翻译插件的英文简介变了（sha1 与 data/plugins-src.json 记录不一致）
  - REMOVED 词典里有、目录里已下架的插件（只提示，不删词条）

用法：
  python3 scripts/sync_catalog.py --check                 # 只看差异（默认）
  python3 scripts/sync_catalog.py --translate             # 机器翻译新增/变更的条目并入库
  python3 scripts/sync_catalog.py --translate --build     # 翻译后重新生成 catalog-zh.ts 并重装（调用 install.sh）
可选：
  --tiers official,verified   处理哪些层级（默认 official,verified）
  --catalog-dir DIR           目录 yaml 所在目录（默认 $HERMES_ROOT/plugin-catalog）
  --base-url URL              翻译用 Anthropic 兼容端点（默认 MiniMax CN，读 .env 的 MINIMAX_CN_API_KEY）
  --model NAME                翻译模型（默认 Minimax-M3.1-Flash-Preview）
"""
import argparse, hashlib, json, os, re, subprocess, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(HERE, 'data')
ZH_PATH = os.path.join(DATA, 'plugins-zh.json')
SRC_PATH = os.path.join(DATA, 'plugins-src.json')

SYSTEM = (
    '你是专业的软件本地化译者，把 Hermes 插件市场中的插件简介翻译成简体中文。要求：'
    '1. 忠实、完整地翻译，不遗漏任何句子；'
    '2. 产品名、品牌、公司名、命令、参数、环境变量、URL、代码片段、文件路径保持原文；'
    '3. 术语：agent=智能体，skill=技能，tool=工具，plugin=插件，connector=连接器，hook=钩子，toolset=工具集，session=会话，profile=配置，MCP/API/MCP server 保持原文；'
    '4. 语气像产品文案，简洁自然，不要逐字硬译；'
    '5. 不输出解释、不添加原文没有的内容；'
    '6. 严格输出一个 JSON 对象，key 为插件名，value 为翻译后的完整简介字符串，不要用 markdown 代码块包裹。'
)


def sha1(text: str) -> str:
    return hashlib.sha1(text.strip().encode('utf-8')).hexdigest()


def load_env_key(env_name: str):
    home = os.environ.get('HERMES_HOME') or os.path.expanduser('~/.hermes')
    for line in open(os.path.join(home, '.env')):
        line = line.strip()
        if line.startswith(env_name + '='):
            return line.split('=', 1)[1].strip().strip('"').strip("'")
    return None


def load_catalog(catalog_dir: str, tiers: set[str]) -> dict:
    import yaml
    out = {}
    for fn in sorted(os.listdir(catalog_dir)):
        if not fn.endswith('.yaml'):
            continue
        try:
            d = yaml.safe_load(open(os.path.join(catalog_dir, fn)))
        except Exception:
            continue
        if not isinstance(d, dict) or d.get('tier') not in tiers:
            continue
        name = d.get('name')
        if not name:
            continue
        out[name] = {
            'tier': d.get('tier'),
            'title': d.get('title') or '',
            'description': str(d.get('description') or '').strip(),
        }
    return out


def translate(batch: dict, api_key: str, base_url: str, model: str, attempt: int = 1) -> dict:
    body = {
        'model': model, 'max_tokens': 8000, 'system': SYSTEM,
        'messages': [{'role': 'user', 'content': json.dumps(batch, ensure_ascii=False)}],
    }
    req = urllib.request.Request(base_url.rstrip('/') + '/v1/messages', data=json.dumps(body).encode(), headers={
        'x-api-key': api_key, 'anthropic-version': '2023-06-01', 'content-type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            res = json.loads(r.read())
        text = ''.join(b.get('text', '') for b in res.get('content', []) if b.get('type') == 'text').strip()
        m = re.search(r'\{.*\}', text, re.S)
        if not m:
            raise ValueError('no json in reply: ' + text[:200])
        data = json.loads(m.group(0))
        missing = [k for k in batch if k not in data]
        if missing:
            raise ValueError('missing keys: %s' % missing)
        return data
    except Exception:
        if attempt >= 4:
            raise
        time.sleep(5 * attempt)
        return translate(batch, api_key, base_url, model, attempt + 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true', help='只检查差异（默认行为）')
    ap.add_argument('--translate', action='store_true', help='翻译新增/变更条目并写入 plugins-zh.json')
    ap.add_argument('--build', action='store_true', help='翻译后调用 install.sh 重建并重装')
    ap.add_argument('--tiers', default='official,verified')
    ap.add_argument('--catalog-dir', default=None)
    ap.add_argument('--base-url', default='https://api.minimaxi.com/anthropic')
    ap.add_argument('--model', default='Minimax-M3.1-Flash-Preview')
    a = ap.parse_args()

    hermes_root = os.environ.get('HERMES_ROOT') or os.path.expanduser('~/.hermes/hermes-agent')
    catalog_dir = a.catalog_dir or os.path.join(hermes_root, 'plugin-catalog')
    if not os.path.isdir(catalog_dir):
        sys.exit(f'找不到目录 yaml：{catalog_dir}（用 --catalog-dir 指定）')
    tiers = {t.strip() for t in a.tiers.split(',') if t.strip()}

    catalog = load_catalog(catalog_dir, tiers)
    zh = json.load(open(ZH_PATH)) if os.path.exists(ZH_PATH) else {}
    src = json.load(open(SRC_PATH)) if os.path.exists(SRC_PATH) else {}

    new, changed, removed = [], [], []
    for name, e in sorted(catalog.items()):
        if not e['description']:
            continue
        h = sha1(e['description'])
        if name not in zh:
            new.append(name)
        elif src.get(name, {}).get('sha1') not in (None, h):
            changed.append(name)
    for name in sorted(zh):
        if name in src and name not in catalog:
            removed.append(name)

    print(f'目录（{",".join(sorted(tiers))}）：{len(catalog)} 条 | 已有中文：{len([n for n in zh if n in catalog])} 条')
    print(f'新增 {len(new)} · 变更 {len(changed)} · 已下架 {len(removed)}')
    for n in new:
        print('  + NEW    ', n, '|', catalog[n]['description'][:60].replace('\n', ' '))
    for n in changed:
        print('  ~ CHANGED', n)
    for n in removed:
        print('  - REMOVED', n)

    if not (a.translate and (new or changed)):
        if not a.translate and (new or changed):
            print('\n有差异。运行 `--translate` 翻译入库，再 `./install.sh` 重建生效。')
        elif not new and not changed:
            print('词典已是最新，无需更新。')
        return

    key = load_env_key('MINIMAX_CN_API_KEY')
    if not key:
        sys.exit('缺少 MINIMAX_CN_API_KEY（~/.hermes/.env）')

    todo = {n: catalog[n]['description'] for n in new + changed}
    batches, cur, size = [], {}, 0
    for n, d in todo.items():
        if cur and size + len(d) > 3200:
            batches.append(cur); cur, size = {}, 0
        cur[n] = d; size += len(d)
        if len(d) > 3200:
            batches.append(cur); cur, size = {}, 0
    if cur:
        batches.append(cur)
    print(f'\n翻译 {len(todo)} 条，共 {len(batches)} 批…')
    with ThreadPoolExecutor(3) as ex:
        futs = {ex.submit(translate, b, key, a.base_url, a.model): list(b) for b in batches}
        for fut in as_completed(futs):
            names = futs[fut]
            try:
                data = fut.result()
            except Exception as e:
                print('  ✗ 失败', names[:1], e)
                continue
            for n in names:
                zh[n] = data[n]
                src[n] = {'sha1': sha1(catalog[n]['description']), 'tier': catalog[n]['tier']}
                print('  ✓', n)
    # 首次运行时给已存在但未记状态的老词条补记录
    for n in list(zh):
        if n in catalog and n not in src:
            src[n] = {'sha1': sha1(catalog[n]['description']), 'tier': catalog[n]['tier']}
    json.dump(zh, open(ZH_PATH, 'w'), ensure_ascii=False, indent=1)
    json.dump(src, open(SRC_PATH, 'w'), ensure_ascii=False, indent=1)
    print(f'已写入 {ZH_PATH}（{len(zh)} 条）与 {SRC_PATH}')

    if a.build:
        subprocess.run(['bash', os.path.join(HERE, 'install.sh')], check=True)
    else:
        print('翻译完成。运行 `./install.sh` 重建桌面端生效。')


if __name__ == '__main__':
    main()
