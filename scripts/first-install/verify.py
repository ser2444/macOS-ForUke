"""Verify both decrypted files against the selected checkout before manual assembly."""
import argparse
import json
import re
import runpy
from pathlib import Path

from addon import DEVICE, V2, digest, output
from audit import DRIVERS, PROBE


def verify(folder, pair, device):
    manifest = json.loads((folder / 'manifest.json').read_text())
    if (manifest['pair'], manifest['device']) != (pair, device):
        raise ValueError('unexpected pair or device repository revision')
    blob = (folder / 'gpuaddon.bin').read_bytes()
    if digest(blob) != manifest['sha256']:
        raise ValueError('addon digest mismatch')
    _, files = runpy.run_path(str(DEVICE / 'scripts/build-gpu-addon-blob.py'))['describe'](blob)
    if files != [{k: f[k] for k in ('path', 'mode', 'bytes', 'sha256')} for f in manifest['files']]:
        raise ValueError('entry mismatch')
    paths = {entry['path'] for entry in files}
    required = {'GPUBundles/' + V2 + '/Contents/MacOS/NativeAdrenoMetalV2',
                'GPUBundles/NativeAdrenoMetal.publish', 'GPUBundles/NativeAdrenoMetalV2.publish',
                'sbin/BlueTool', 'sbin/bluetoothd', 'lib/QcaBTType0.dylib', 'sbin/QcaBluetooth.runtime',
                'bootshim/apfs_boot_util', 'bin/unixnu-absentd', 'first-install/install.sh',
                'Library/LaunchDaemons/org.unixnu.first-install.plist'}
    required.update('firmware/qca/' + x for x in json.loads((DEVICE / 'firmware/bluetooth/manifest.json').read_text())['files'])
    if required - paths or len(paths) != len(files):
        raise ValueError(f'duplicate paths or missing components: {required - paths}')
    kernel = (folder / 'kernel.macho').read_bytes()
    if (kernel[:8] != bytes.fromhex('cffaedfe0c000001') or kernel[12:16] != b'\x0c\0\0\0' or
            PROBE not in kernel or not all(any(x in kernel for x in markers) for markers in DRIVERS.values())):
        raise ValueError('unexpected kernel')
    return dict(pair=pair, device=device, kernel_sha256=digest(kernel), addon_sha256=digest(blob),
                optional_missing=manifest['optional_missing'], hardware_verified=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('pair')
    args = parser.parse_args()
    sha = output('git', '-C', DEVICE, 'rev-parse', 'HEAD').strip()
    if not re.fullmatch(r'[a-zA-Z0-9_-]{1,40}', args.pair):
        parser.error('invalid pair')
    print(json.dumps(verify(args.directory, args.pair, sha), indent=2))
