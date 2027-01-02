"""Assemble first-install inputs locally. Device writes require interactive confirmation."""
import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import struct
import subprocess
import sys
import tempfile

from verify import DEVICE, verify

GIB = 1 << 30
WINDOWS = ('OS', 'SystemOS', 'App')


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def targets(mode):
    require(mode in ('single', 'dual'), 'unknown mode')
    return ('boot_b', 'vendor_boot_b', 'macos') if mode == 'dual' else ('boot_a', 'vendor_boot_a', 'userdata')


def capacity(size, gib, root):
    require(gib > 0 and size % 4096 == 0 and size >= gib * GIB + max(20 * GIB, root + 2 * GIB),
            'insufficient room for root, Data and logs')


def check_root(p):
    with p.open('rb') as f:
        h = f.read(4096)
        require(h[:8] == b'SHNGROOT' and hashlib.sha256(h[:4064]).digest() == h[4064:], 'bad root header')
        require(struct.unpack_from('<IIQ', h, 8) == (2, 6, p.stat().st_size), 'bad root layout')
        end = 4096
        for i, name in enumerate((*WINDOWS, *(w+'.vroot' for w in WINDOWS))):
            label, off, size, block, flags, digest = struct.unpack_from('<32sQQII32s', h, 24+i*128)
            require(label.rstrip(b'\0').decode() == name and off >= end and size > 0 and
                    (block, flags) == ((512, 1) if i < 3 else (4096, 3)), name)
            end = off + size
            f.seek(off)
            result = hashlib.sha256()
            while size:
                data = f.read(min(size, 4 << 20))
                require(data, 'short read '+name)
                result.update(data)
                size -= len(data)
            require(result.digest() == digest, 'bad digest '+name)
            if i < 3:
                record = DEVICE / 'scripts/policies/26C5035r' / name / 'verification.json'
                require(result.hexdigest() == json.loads(record.read_text())['image_sha256'], 'wrong OS '+name)


def head(repo):
    return subprocess.check_output(['git', '-C', repo, 'rev-parse', 'HEAD'], text=True).strip()


def table_from_blocks(blocks, target, header):
    whole = hashlib.sha256()
    table = hashlib.sha256()
    pending = b''
    with target.open('xb') as output:
        for block in blocks:
            whole.update(block)
            chunk = pending + block
            limit = len(chunk) // 4096 * 4096
            data = b''.join(hashlib.sha256(chunk[i:i+4096]).digest() for i in range(0, limit, 4096))
            table.update(data)
            output.write(data)
            pending = chunk[limit:]
    require(not pending and whole.digest() == header[56:88], 'unexpected root image')
    require(table.digest() == header[88:120], 'table does not match signed header')


def tables(core, out, tree, supplied):
    if not supplied:
        sys.path.insert(0, str(core/'scripts'))
        from unixnu import cli, userdata
        args = cli.parser().parse_args(['build', 'userdata', '-D', str(DEVICE), '--out', str(out)])
        ctx = cli.Context(args)
        images = userdata.Ipsw(ctx)
        components = {w['name']: w['component'] for w in ctx.board['userdata']['windows']}
    for name in WINDOWS:
        dest = tree/'scripts/policies/26C5035r'/name
        header = (DEVICE/'scripts/policies/26C5035r'/name/'manifest.header.bin').read_bytes()
        table = dest/'hashes.bin'
        if not table.exists():
            if supplied:
                shutil.copyfile(supplied/name/'hashes.bin', table)
            else:
                image = images.disk_image(components[name])
                with contextlib.closing(userdata.disk_blocks(image, userdata.image_size(image))) as blocks:
                    table_from_blocks(blocks, table, header)
        require(sha(table) == header[88:120].hex(), 'wrong table '+name)


def assemble(a):
    pair = a.pair.resolve()
    report = json.loads((pair/'report.json').read_text())
    require(verify(pair, report['pair'], head(DEVICE)) == report, 'pair mismatch')
    manifest = json.loads((pair/'manifest.json').read_text())
    core = a.core.resolve()
    require(head(core) == manifest['core'], 'core revision mismatch')
    capacity(a.size, a.gib, 0)
    for path, magic in [(a.boot, b'ANDROID!'), (a.seed, b'DBRDISK1'), (a.stock, b'VNDRBOOT')]:
        with path.open('rb') as f:
            require(f.read(8) == magic, str(path))
    for path in (a.boot, a.seed):
        require(sha(path) == Path(str(path)+'.sha256').read_text().split()[0], 'checksum mismatch '+str(path))
    reader = core/'drivers/DarwinBoot/Test/packed_ramdisk.py'
    logical, _ = runpy.run_path(str(reader))['regions'](a.seed.read_bytes())
    require(logical == a.gib * GIB, 'seed size does not match requested Data volume')
    trust = a.trust.read_bytes()
    require(trust, 'empty trust cache')
    for item in manifest['files']:
        if 'CDHash' in item:
            require(bytes.fromhex(item['CDHash']) in trust, 'missing CDHash '+item['path'])
    require(os.environ.get('UNIXNU_UNIQUE_CHIP_ID'), 'set UNIXNU_UNIQUE_CHIP_ID locally')
    require(not a.work.resolve().is_relative_to(DEVICE), 'keep images outside checkout')
    a.work.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix=a.mode+'-', dir=a.work.resolve()))
    print(out, flush=True)
    base = out/'uke/macos-27.3-uke/uke-macos'
    tree = base/'tree'

    def build(step, *args):
        subprocess.run([core/'unixnu', step, '-D', DEVICE, '--out', out, *args], cwd=core, check=True)

    build('tree')
    require(tree.is_dir(), 'unexpected core layout')
    tables(core, out, tree, a.tables)
    subprocess.run([sys.executable, DEVICE/'scripts/assemble-root-policy-bundle.py', '--tree', tree], check=True)
    build('userdata')
    root = base/'userdata/userdata-root.img'
    check_root(root)
    capacity(a.size, a.gib, root.stat().st_size)
    extra = ['--kernel-arg', 'ufs-part=macos', '--kernel-arg', 'ota-dualboot=1'] if a.mode == 'dual' else []
    images = {'boot': a.boot.resolve(), 'root': root}
    for phase in ('normal', 'initial'):
        build('payload', '--kernel', pair/'kernel.macho', '--gpu-addon', pair/'gpuaddon.bin',
              '--data-ramdisk', a.seed.resolve(), '--trust-cache', a.trust.resolve(), *extra,
              *(['--kernel-arg', 'data-reset=1'] if phase == 'initial' else []))
        payload = base/'payload/payload.img'
        metadata = payload.with_suffix('.json')
        details = json.loads(metadata.read_text())
        flags = details['kernel_args'].split()
        require(('data-reset=1' in flags) == (phase == 'initial') and
                ('ufs-part=macos' in flags) == (a.mode == 'dual') and
                ('ota-dualboot=1' in flags) == (a.mode == 'dual'), 'unexpected boot arguments')
        require(details['kernel_sha256'] == report['kernel_sha256'] and
                details['gpu_addon_sha256'] == report['addon_sha256'] and
                details['data_ramdisk_sha256'] == sha(a.seed) and details['payload_sha256'] == sha(payload)
                and details['trust_cache_sha256'] == sha(a.trust), 'payload input mismatch')
        metadata.rename(metadata.with_name(phase+'.json'))
        vendor = out/(phase+'.img')
        build('vendor_boot', '--stock', a.stock.resolve(), '--ramdisk', payload, '--output', vendor, '--verify-against')
        with vendor.open('rb') as stream:
            header = stream.read(4096)
            require(vendor.stat().st_size <= 96 << 20 and header[:8] == b'VNDRBOOT'
                    and struct.unpack_from('<II', header, 8) == (4, 4096), 'invalid vendor image')
            length = struct.unpack_from('<I', header, 24)[0]
            require(length == payload.stat().st_size and
                    hashlib.sha256(stream.read(length)).hexdigest() == details['payload_sha256'], 'wrong vendor ramdisk')
        images[phase] = vendor
        payload.rename(payload.with_name(phase+'.fat'))
    require(sha(images['normal']) != sha(images['initial']), 'identical payloads')
    result = dict(mode=a.mode, partition_bytes=a.size, data_gib=a.gib, pair=report,
                  images={k: dict(path=str(v), sha256=sha(v)) for k, v in images.items()}, boot_verified=False)
    path = out/'local.json'
    path.write_text(json.dumps(result, indent=2))
    print(path)


def flash(a):
    state = json.loads(a.report.read_text())
    require(state['pair']['device'] == head(DEVICE), 'checkout changed since assembly')
    boot, vendor, root = targets(state['mode'])
    paths = {}
    for key in ('boot', 'initial', 'normal', 'root'):
        entry = state['images'][key]
        p = Path(entry['path'])
        require(p.is_file() and sha(p) == entry['sha256'], 'changed image '+key)
        paths[key] = p
    capacity(state['partition_bytes'], state['data_gib'], paths['root'].stat().st_size)
    require(re.fullmatch(r'[A-Za-z0-9._-]+', a.serial), 'bad serial')
    cmd = ['fastboot', '-s', a.serial]

    def get(key):
        log = subprocess.check_output(cmd + ['getvar', key], text=True, stderr=subprocess.STDOUT)
        values = re.findall(r'^(?:\(bootloader\) )?' + re.escape(key) + r':\s*(\S+)\s*$', log, re.M)
        require(len(values) == 1, 'cannot verify '+key)
        return values[0]

    require(get('product') == 'uke' and get('unlocked') == 'yes', 'expected unlocked uke')
    require(get('current-slot') == ('a' if a.phase == 'initial' else boot[-1]), 'unexpected active slot')
    require(int(get('partition-size:'+root), 0) == state['partition_bytes'], 'partition changed')
    writes = [(vendor, paths[a.phase])]
    if a.phase == 'initial':
        writes = [(boot, paths['boot']), *writes, (root, paths['root'])]
    for target, path in writes:
        require(path.stat().st_size <= int(get('partition-size:'+target), 0), 'oversize '+target)
        print(target, path)
    if not a.apply:
        return
    phrase = 'WRITE ' + a.serial + ' ' + ' '.join(t for t, _ in writes)
    print('Backups required. These partitions will be overwritten. Initial installation destroys target data.')
    require(input('Type '+phrase+' to confirm: ') == phrase, 'cancelled')
    marker = a.report.with_suffix('.initial-started')
    if a.phase == 'initial':
        with marker.open('x') as f:
            f.write('Initial write started. Inspect device before attempting recovery.\n')
    for target, path in writes:
        subprocess.run([*cmd, 'flash', target, path], check=True)
    subprocess.run([*cmd, '--set-active='+boot[-1]], check=True)
    subprocess.run([*cmd, 'reboot'], check=True)
    print('Boot unverified. Confirm desktop on device.')


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True)
    p = sub.add_parser('assemble')
    p.set_defaults(func=assemble)
    for key in ('core', 'work', 'pair', 'boot', 'seed', 'stock', 'trust'):
        p.add_argument('--'+key, required=True, type=Path)
    p.add_argument('--tables', type=Path)
    p.add_argument('--mode', choices=['single', 'dual'], required=True)
    for key in ('size', 'gib'):
        p.add_argument('--'+key, required=True, type=int)
    p = sub.add_parser('flash')
    p.set_defaults(func=flash)
    p.add_argument('report', type=Path)
    p.add_argument('--phase', choices=['normal', 'initial'], required=True)
    p.add_argument('--serial', required=True)
    p.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    args.func(args)
