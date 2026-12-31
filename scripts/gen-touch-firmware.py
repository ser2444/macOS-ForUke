#!/usr/bin/env python3
"""Emit build/native-touch/NvtFirmware.c from the touch firmware kept outside Git (.cache/firmware/novatek).

The generated source embeds vendor firmware bytes, so it lives only under build/ and is never committed. With no
firmware present it emits an empty object and the touch probe stops before the download stage.

Panel variant: stock uke ships two o82 panels -- CSOT (42 02 0b) and Tianma (36 02 0a) -- and the two
Novatek NT36532 firmware bundles are not interchangeable. This fork builds the Tianma (TM) variant by
default; set UKE_TOUCH_PANEL=csot to build the CSOT one instead.
"""
import hashlib
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# o82 is this panel (DT msm_drm.dsi_display0=qcom,mdss_dsi_o82_…); the CSOT/TM variants come from the stock ODM image
# (new-port/out/dna/odm/firmware). The TM alternative novatek_nt36532_o82_fw_tm.bin sits next to it.
PANEL = (os.environ.get('UKE_TOUCH_PANEL') or 'tm').strip().lower()
FIRMWARE = {
    'csot': 'novatek_nt36532_o82_fw_csot.bin',
    'tm': 'novatek_nt36532_o82_fw_tm.bin',
}
DEFAULT = ROOT / '.cache/firmware/novatek' / FIRMWARE.get(PANEL, FIRMWARE['csot'])
OUT = ROOT / 'build/native-touch'


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT
    data = path.read_bytes() if path.is_file() else b''
    OUT.mkdir(parents=True, exist_ok=True)
    import os
    placement = '__attribute__((section("__DATA,__firmware"))) ' if os.environ.get('UNIXNU_XNU_TARGET') == 'macosx' else ''
    lines = ['/* Generated; contains vendor firmware, do not commit. */', '#include <stdint.h>']
    if data:
        lines.append(f'const uint32_t native_touch_firmware_size = {len(data)};')
        body = ','.join(str(b) for b in data)
        lines.append(f'{placement}const uint8_t native_touch_firmware[{len(data)}] = {{{body}}};')
    else:
        slot_bytes = 245760
        sentinel = b'UKEFW_TCH_SLOT0\x00'
        lines.append('const uint32_t native_touch_firmware_size = 0;')
        head = ','.join(str(b) for b in sentinel)
        lines.append(f'{placement}const uint8_t native_touch_firmware[{slot_bytes}] = {{{head}}};')
    (OUT / 'NvtFirmware.c').write_text('\n'.join(lines) + '\n')
    digest = hashlib.sha256(data).hexdigest() if data else '-'
    print(f'touch firmware object: panel={PANEL} file={path.name} bytes={len(data)} sha256 {digest}')


if __name__ == '__main__':
    main()
