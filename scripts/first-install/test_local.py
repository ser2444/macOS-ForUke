import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from local import table_from_blocks, DEVICE, head, GIB, capacity, flash, sha, targets


class Install(unittest.TestCase):
    def test_table(self):
        raw = bytes(range(256))*32
        table = hashlib.sha256(raw[:4096]).digest()*2
        header = bytes(56) + hashlib.sha256(raw).digest() + hashlib.sha256(table).digest()
        target = self.args.report.with_name('table')
        table_from_blocks([raw[:5000], raw[5000:]], target, header)
        self.assertEqual(target.read_bytes(), table)
        with self.assertRaises(SystemExit):
            table_from_blocks([raw], target.with_suffix('.bad'), header[:88]+bytes(32))

    def test_limits(self):
        capacity(100*GIB, 80, 17*GIB)
        with self.assertRaises(SystemExit):
            capacity(100*GIB, 192, 17*GIB)
        with self.assertRaises(SystemExit):
            targets('unknown')

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.args = SimpleNamespace(serial='TEST', report=base/'report', phase='initial', apply=False)
        images = {}
        for name in ('initial', 'normal', 'boot', 'root'):
            path = base/name
            path.write_text(name)
            images[name] = dict(path=str(path), sha256=sha(path))
        self.state = dict(pair={'device': head(DEVICE)}, mode='dual', partition_bytes=100*GIB, data_gib=80, images=images)
        self.values = {'product': 'uke', 'unlocked': 'yes', 'current-slot': 'a', 'partition-size:macos': hex(100*GIB)}
        def get(cmd, **kwargs):
            if cmd[0] == "git":
                return self.state["pair"]["device"]
            key = cmd[-1]
            return key + ': ' + self.values.get(key, '0x6000000')
        for name, effect in [('check_output', get), ('run', None)]:
            mock = patch.object(subprocess, name, side_effect=effect)
            self.run_cmd = mock.start()
            self.addCleanup(mock.stop)

    def invoke(self, answer=''):
        self.args.report.write_text(json.dumps(self.state))
        with patch('builtins.input', return_value=answer):
            flash(self.args)

    def test_preflight(self):
        self.invoke()
        self.args.apply = True
        with self.assertRaises(SystemExit):
            self.invoke()
        self.run_cmd.assert_not_called()

    def test_refusals(self):
        self.args.apply = True
        for key, value in [('product', 'other'), ('unlocked', 'no'), ('partition-size:macos', '0x1000')]:
            with patch.dict(self.values, {key: value}), self.assertRaises(SystemExit):
                self.invoke()
        self.state['images']['root']['sha256'] = 'bad'
        with self.assertRaises(SystemExit):
            self.invoke()
        self.run_cmd.assert_not_called()

    def test_dual(self):
        self.args.apply = True
        self.invoke('WRITE TEST boot_b vendor_boot_b macos')
        self.assertEqual([call.args[0][4] for call in self.run_cmd.call_args_list if call.args[0][3]=='flash'],
                         ['boot_b', 'vendor_boot_b', 'macos'])

    def test_interrupted_write(self):
        self.args.apply = True
        self.run_cmd.side_effect = subprocess.CalledProcessError(1, 'fastboot')
        with self.assertRaises(subprocess.CalledProcessError):
            self.invoke('WRITE TEST boot_b vendor_boot_b macos')
        with self.assertRaises(FileExistsError):
            self.invoke('WRITE TEST boot_b vendor_boot_b macos')
        self.assertEqual(self.run_cmd.call_count, 1)

    def test_normal(self):
        self.state['mode'] = 'single'
        self.values['partition-size:userdata'] = hex(100*GIB)
        self.args.apply = True
        self.args.phase = 'normal'
        self.invoke('WRITE TEST vendor_boot_a')
        self.assertEqual(self.run_cmd.call_count, 3)
        self.assertEqual(self.run_cmd.call_args_list[0].args[0][4], 'vendor_boot_a')


if __name__ == '__main__':
    unittest.main()
