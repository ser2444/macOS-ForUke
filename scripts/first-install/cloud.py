"""Track one Linux first-install build across four GitHub Actions runs."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import uuid

from local import DEVICE, head, require, sha, verify


def gh(*args):
    return subprocess.check_output(['gh', *args], text=True).strip()


def cloud(a):
    for exe in ('git', 'gh', 'age', 'age-keygen', 'tar', 'zstd', 'bash'):
        require(shutil.which(exe), 'missing command '+exe)
    require(re.fullmatch(r'[\w.-]+/[\w.-]+', a.repo), 'expected owner/repo')
    require(1 <= a.gib <= 1024, 'invalid size')
    root = a.work.resolve()
    key = a.key.resolve()
    require(not root.is_relative_to(DEVICE) and not key.is_relative_to(DEVICE), 'keep private inputs outside checkout')
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    repo = 'repos/'+a.repo
    info = json.loads(gh('api', repo))
    require(info['fork'] and info['owner']['login'].lower() == gh('api', 'user', '--jq', '.login').lower()
            and info['source']['full_name'].lower() == 'tonghuaqwq/unixnu-uke-macos', 'expected your personal fork')
    rev = head(DEVICE)
    require(gh('api', repo+'/commits/main', '--jq', '.sha') == rev, 'different fork main')
    require(not subprocess.check_output(['git', '-C', DEVICE, 'status', '--porcelain']), 'use a clean checkout')
    state_path = root/'runs.json'
    config = dict(repo=a.repo, rev=rev, gib=a.gib)
    state = json.loads(state_path.read_text()) if state_path.exists() else dict(config=config, pair=uuid.uuid4().hex, runs={})
    require(state['config'] == config, 'use a different work directory for changed inputs')
    pair = state['pair']
    require(re.fullmatch('[0-9a-f]{32}', pair), 'invalid pair')
    runs = state['runs']

    def save():
        tmp = root/'runs.tmp'
        tmp.write_text(json.dumps(state, indent=2))
        tmp.replace(state_path)

    save()
    subprocess.run([DEVICE/'scripts/first-install/dispatch.sh', a.repo, key, '--prepare'], check=True)
    jobs = {'kernel': 'build-first-install-kernel.yml', 'addon': 'build-macos27-gpu-addon.yml',
            'uefi': 'build-uefi.yml', 'data': 'build-data-seed.yml'}
    for role, value in runs.items():
        require(role in jobs and str(value).isdecimal(), 'check the dispatched '+role+' run ID in runs.json')
    for role, workflow in jobs.items():
        if role in runs:
            continue
        inputs = ['-f', 'pair='+pair] if role in ('kernel', 'addon') else []
        if role == 'data':
            inputs = ['-f', 'data_gib='+str(a.gib)]
        runs[role] = None
        save()
        url = gh('workflow', 'run', workflow, '-R', a.repo, '--ref', 'main', *inputs)
        print(role, url, flush=True)
        match = re.search(r'/actions/runs/(\d+)\s*$', url)
        require(match, 'dispatch unconfirmed: check Actions and record the exact run ID in runs.json')
        runs[role] = match[1]
        save()
    for role, workflow in jobs.items():
        run = str(runs[role])
        endpoint = repo+'/actions/runs/'+run
        metadata = json.loads(gh('api', endpoint))
        require(metadata['path'] == '.github/workflows/'+workflow and metadata['head_sha'] == rev
                and metadata['event'] == 'workflow_dispatch' and metadata['head_branch'] == 'main', 'wrong run '+run)
        if role in ('kernel', 'addon'):
            require(metadata['display_title'] == role+'-'+pair, 'wrong pair '+run)
        if metadata['status'] != 'completed':
            subprocess.run(['gh', 'run', 'watch', run, '-R', a.repo, '--exit-status'], check=True)
        else:
            require(metadata['conclusion'] == 'success', 'inspect failed run '+run)
    if 'received' not in state:
        output = root/('received-'+uuid.uuid4().hex)
        subprocess.run([DEVICE/'scripts/first-install/receive.sh', a.repo, pair, key, str(runs['kernel']),
                        str(runs['addon']), output], check=True)
        state['received'] = str(output)
        save()
    folder = Path(state['received'])
    report = json.loads((folder/'report.json').read_text())
    require(verify(folder, pair, rev) == report, 'changed pair')
    for role, artifact, name in [('uefi', 'uke-uefi', 'boot-uke-unified.img'),
                                 ('data', f'uke-macos-data-seed-{a.gib}g', 'data.dbr')]:
        if role not in state:
            directory = Path(tempfile.mkdtemp(prefix=role+'-', dir=root))
            gh('run', 'download', str(runs[role]), '-R', a.repo, '-n', artifact, '-D', str(directory))
            state[role] = str(directory/name)
        path = Path(state[role])
        require(sha(path) == Path(str(path)+'.sha256').read_text().split()[0], 'bad '+name)
        save()
    print(state_path)


if __name__ == '__main__':
    os.umask(0o077)
    os.chdir(DEVICE)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repo')
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--gib', type=int, required=True)
    parser.add_argument('--key', type=Path, default=Path.home()/'.config/unixnu/first-install.agekey')
    cloud(parser.parse_args())
