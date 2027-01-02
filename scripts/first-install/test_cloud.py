import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import cloud


class CloudRunTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.args = SimpleNamespace(work=root, key=root/'key', repo='owner/project', gib=80)
        self.dispatched = []
        self.downloaded = []
        self.meta = {}
        self.recv = 0
        self.fail = False

    def api(self, *args):
        if args[0] == 'api':
            if args[1] == 'user':
                return 'owner'
            if args[1].endswith('commits/main'):
                return 'revision'
            if '/runs/' in args[1]:
                return json.dumps(self.meta[args[1].split('/')[-1]])
            return json.dumps(dict(fork=True, owner=dict(login='owner'),
                                   source=dict(full_name='TongHuaQWQ/UniXNU-uke-macOS')))
        if args[:2] == ('workflow', 'run'):
            self.dispatched.append(args[2])
            n = str(len(self.dispatched))
            role = {'1': 'kernel', '2': 'addon'}.get(n, '')
            self.meta[n] = dict(path='.github/workflows/'+args[2], head_sha='revision',
                                event='workflow_dispatch', head_branch='main', status='completed',
                                display_title=role+'-'+args[-1].removeprefix('pair='), conclusion='success')
            if self.fail and n == '2':
                return ''
            return 'https://github.com/owner/project/actions/runs/'+n
        self.assertEqual(args[:2], ('run', 'download'))
        self.downloaded.append(args[2])
        path = Path(args[-1])/('boot-uke-unified.img' if args[2] == '3' else 'data.dbr')
        path.write_bytes(b'fixture')
        Path(str(path)+'.sha256').write_text(cloud.sha(path))

    def script(self, cmd, **kwargs):
        if cmd[0].name == 'receive.sh':
            self.recv += 1
            cmd[-1].mkdir()
            (cmd[-1]/'report.json').write_text('{}')
        else:
            self.assertEqual(cmd[-1], '--prepare')

    def build(self):
        with (patch.object(cloud, 'gh', self.api), patch.object(cloud, 'head', return_value='revision'),
              patch.object(cloud, 'verify', return_value={}), patch.object(cloud.shutil, 'which', return_value='/bin/tool'),
              patch.object(cloud.subprocess, 'check_output', return_value=b''),
              patch.object(cloud.subprocess, 'run', self.script)):
            cloud.cloud(self.args)

    def test_resume(self):
        self.build()
        self.build()
        self.assertEqual(len(self.dispatched), 4)
        self.assertEqual(self.downloaded, ['3', '4'])
        self.assertEqual(self.recv, 1)
        self.meta['3']['head_sha'] = 'unknown'
        with self.assertRaisesRegex(SystemExit, 'wrong run'):
            self.build()

    def test_unconfirmed(self):
        self.fail = True
        with self.assertRaisesRegex(SystemExit, 'unconfirmed'):
            self.build()
        self.assertIsNone(json.loads((self.args.work/'runs.json').read_text())['runs']['addon'])
        with self.assertRaisesRegex(SystemExit, 'check the dispatched addon'):
            self.build()
        self.assertEqual(len(self.dispatched), 2)
