#!/usr/bin/env python3
"""把本目录内容推到 GitHub 仓库（走 GitHub REST API，绕开 git 协议——国内网络 git push 常连不上）。

用法：
  python3 scripts/push_github.py                # 推送到默认 owner/repo，提交信息自动生成
  python3 scripts/push_github.py -m "说明"       # 自定义提交信息
  python3 scripts/push_github.py --repo OWNER/REPO
前提：本机 `gh auth login` 已登录（读取 `gh auth token`）。
"""
import argparse, base64, datetime, json, os, subprocess, sys, urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXCLUDE_DIRS = {'.git', 'dist', '__pycache__'}


def excluded_dir(name: str) -> bool:
    """隐藏的 git 备份目录（.git-local-backup 等）也不推。"""
    return name in EXCLUDE_DIRS or name.startswith('.git')


def call(token, method, path, body=None, timeout=120):
    req = urllib.request.Request('https://api.github.com' + path, method=method,
        data=(json.dumps(body).encode() if body is not None else None),
        headers={'Authorization': f'Bearer {token}', 'Accept': 'application/vnd.github+json',
                 'X-GitHub-Api-Version': '2022-11-28', 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default='LWY0330/hermes-market-zh')
    ap.add_argument('-m', '--message', default='chore: sync hermes-market-zh')
    a = ap.parse_args()
    owner, repo = a.repo.split('/', 1)
    token = subprocess.run(['gh', 'auth', 'token'], capture_output=True, text=True, check=True).stdout.strip()

    files = []
    for dirpath, dirnames, filenames in os.walk(HERE):
        dirnames[:] = [d for d in dirnames if not excluded_dir(d)]
        for fn in filenames:
            if fn.endswith('.pyc') or fn == '.DS_Store' or fn.endswith('.partial.jsonl') or fn.endswith('.progress.log') or fn == 'bulk.log':
                continue
            full = os.path.join(dirpath, fn)
            files.append((os.path.relpath(full, HERE), full))
    files.sort()

    try:
        ref = call(token, 'GET', f'/repos/{owner}/{repo}/git/refs/heads/main')
        parent = ref['object']['sha']
        base_tree = call(token, 'GET', f'/repos/{owner}/{repo}/git/commits/{parent}')['tree']['sha']
        tree_body = {'base_tree': base_tree, 'tree': []}
        tree_key = 'tree'
        parents = [parent]
    except Exception:
        tree_body = {'tree': []}
        tree_key = 'tree'
        parents = []

    for rel, full in files:
        data = open(full, 'rb').read()
        blob = call(token, 'POST', f'/repos/{owner}/{repo}/git/blobs', {
            'content': base64.b64encode(data).decode(), 'encoding': 'base64'})
        mode = '100755' if (rel.endswith('.sh') or rel.startswith('scripts/')) else '100644'
        tree_body['tree'].append({'path': rel, 'mode': mode, 'type': 'blob', 'sha': blob['sha']})
    t = call(token, 'POST', f'/repos/{owner}/{repo}/git/trees', tree_body)
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat()
    who = {'name': owner, 'email': f'{owner}@users.noreply.github.com', 'date': now}
    commit = call(token, 'POST', f'/repos/{owner}/{repo}/git/commits', {
        'message': a.message, 'tree': t['sha'], 'parents': parents, 'author': who, 'committer': who,
    })
    if parents:
        call(token, 'PATCH', f'/repos/{owner}/{repo}/git/refs/heads/main', {'sha': commit['sha'], 'force': False})
    else:
        call(token, 'POST', f'/repos/{owner}/{repo}/git/refs', {'ref': 'refs/heads/main', 'sha': commit['sha']})
    print(f'pushed {len(files)} files → https://github.com/{owner}/{repo}/commit/{commit["sha"]}')


if __name__ == '__main__':
    main()
