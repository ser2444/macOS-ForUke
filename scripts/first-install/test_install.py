import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import addon
import audit
import verify


class FirstInstall(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_kernel(self):
        data = bytes.fromhex('cffaedfe0c000001000000000c000000') + audit.PROBE
        data += b''.join(m[0] for m in audit.DRIVERS.values())
        for name in audit.BLOBS:
            path = self.root / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(name.encode())
            data += path.read_bytes()
        audit.audit(data, self.root)
        with self.assertRaises(ValueError):
            audit.audit(data[:-1], self.root)
        with self.assertRaises(ValueError):
            audit.audit(data.replace(audit.PROBE, b''), self.root)

    def test_addon(self):
        addon.userland(self.root)
        subprocess.run(['sh', '-n', self.root / 'first-install/install.sh'], check=True)
        with patch.object(addon, 'signature', return_value={}):
            blob, files = addon.pack(self.root)
        self.assertEqual(blob[:8], b'NGPUADD2')
        self.assertIn('first-install/rotation-bin', {f['path'] for f in files})
        (self.root / 'manifest.json').write_text(json.dumps(dict(pair='test', device='x', sha256=addon.digest(blob))))
        with self.assertRaisesRegex(ValueError, 'unexpected pair'):
            verify.verify(self.root, 'wrong', 'x')
        (self.root / 'gpuaddon.bin').write_bytes(blob[:-1])
        with self.assertRaisesRegex(ValueError, 'digest mismatch'):
            verify.verify(self.root, 'test', 'x')

    def test_firmware(self):
        result = subprocess.run(['python3', addon.DEVICE / 'scripts/stage-bluetooth-firmware.py',
                                 self.root, '--source', self.root], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Missing Bluetooth firmware file', result.stderr)

    def test_complete_pair(self):
        tree = self.root / 'tree'
        files = ['GPUBundles/' + addon.V2 + '/Contents/MacOS/NativeAdrenoMetalV2',
                 'GPUBundles/NativeAdrenoMetal.publish', 'GPUBundles/NativeAdrenoMetalV2.publish',
                 'sbin/BlueTool', 'sbin/bluetoothd', 'lib/QcaBTType0.dylib', 'sbin/QcaBluetooth.runtime',
                 'bootshim/apfs_boot_util', 'bin/unixnu-absentd', 'first-install/install.sh',
                 'Library/LaunchDaemons/org.unixnu.first-install.plist',
                 'firmware/qca/msbtfw12.mbn', 'firmware/qca/msbtfw12.tlv', 'firmware/qca/msnv12.bin']
        for name in files:
            p = tree / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(name)
        blob, entries = addon.pack(tree)
        (self.root / 'gpuaddon.bin').write_bytes(blob)
        (self.root / 'manifest.json').write_text(json.dumps(dict(pair='test', device='x',
            sha256=addon.digest(blob), files=entries, optional_missing=[])))
        data = bytes.fromhex('cffaedfe0c000001000000000c000000') + audit.PROBE
        (self.root / 'kernel.macho').write_bytes(data + b''.join(m[0] for m in audit.DRIVERS.values()))
        self.assertFalse(verify.verify(self.root, 'test', 'x')['hardware_verified'])

    def test_encryption(self):
        keys = []
        for i in range(2):
            path = self.root / str(i)
            subprocess.run(['age-keygen', '-o', path], check=True, stderr=subprocess.PIPE)
            keys.append(path)
        recipient = addon.output('age-keygen', '-y', keys[0]).strip()
        data = b'kernel test'
        cipher = subprocess.run(['age', '-r', recipient], input=data, capture_output=True, check=True).stdout
        for i, key in enumerate(keys):
            result = subprocess.run(['age', '-d', '-i', key], input=cipher, capture_output=True)
            self.assertEqual(result.returncode == 0, i == 0)
            self.assertEqual(result.stdout, b'' if i else data)


if __name__ == '__main__':
    unittest.main()
