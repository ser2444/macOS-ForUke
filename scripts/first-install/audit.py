"""First-install release gates on the final kernel collection, not the bootstrap."""
import hashlib
import json
import os
import struct
import sys
from pathlib import Path

DEVICE = Path(__file__).resolve().parents[2]
PROBE = b'/Library/GPUBundles/NativeAdrenoMetalV2.bundle/Contents/Info.plist'
DRIVERS = {
    'storage': (b'ShengUfs', b'UKE UFS'),
    'gpu': (b'Adreno740', b'NativeAdreno'),
    'display': (b'AppleARMBacklight', b'UkeDpu9'),
    'usb': (b'QcomDwc3', b'[usb] uke stage='),
    'wifi': (b'UKE WIFI AHB',),
    'bluetooth': (b'UKE BT', b'QcaBluetooth', b'/private/var/ngpu/firmware/qca'),
    'audio': (b'ShengAudio', b'UKE AUDIO'),
    'keyboard auth': (b'devauth',),
}
TOUCH_FIRMWARE = {
    'csot': 'novatek/novatek_nt36532_o82_fw_csot.bin',
    'tm': 'novatek/novatek_nt36532_o82_fw_tm.bin',
}
# Keep in sync with scripts/gen-touch-firmware.py (same UKE_TOUCH_PANEL default).
TOUCH_PANEL = (os.environ.get('UKE_TOUCH_PANEL') or 'tm').strip().lower()
BLOBS = ['uke-gpu/gen71100_gmu.bin', 'uke-gpu/gen71100_sqe.fw', 'uke-gpu/gen71100_zap.mbn',
         'nanosic/MCU_Upgrade.bin', 'sensors/uke-sensors.pack', 'uke-video-4.0.4/vpu30_2v.mbn',
         TOUCH_FIRMWARE.get(TOUCH_PANEL, TOUCH_FIRMWARE['tm'])]


def audit(data, firmware):
    if data[:8] != bytes.fromhex('cffaedfe0c000001') or struct.unpack_from('<I', data, 12)[0] != 12:
        raise ValueError('Expected ARM64 MH_FILESET')
    missing = [key for key, markers in DRIVERS.items() if not any(s in data for s in markers)]
    if PROBE not in data:
        missing.append('Metal V2 boot probe')
    for name in BLOBS:
        blob = (firmware / name).read_bytes()
        if not blob or blob not in data:
            missing.append(name)
    if missing:
        raise ValueError('Missing final image evidence: ' + ', '.join(missing))
    print('kernel.macho sha256', hashlib.sha256(data).hexdigest())


if __name__ == '__main__':
    kernel = Path(sys.argv[1])
    record = json.loads(kernel.with_suffix('.json').read_text())
    if record['missing'] or record['stubbed']:
        raise ValueError('Incomplete prelink closure')
    build = kernel.parents[1] / 'tree/build'
    for rel in ('qca-bluetooth/libQcaBluetooth.a', 'qcom-dwc3/libQcomDwc3.a',
                'native-legacy-display/adsp-battery/UkeAudioProbe.o',
                'native-legacy-display/adsp-battery/UkeSensorRpc.o',
                'native-legacy-display/wcn6750-wifi/WifiProbe.o',
                'native-legacy-display/hid-touch/KeyboardProbe.o',
                'native-legacy-display/hid-touch/TouchProbe.o'):
        if (build / rel).stat().st_size == 0:
            raise ValueError(f'empty driver input: {rel}')
    audit(kernel.read_bytes(), DEVICE / '.cache/firmware')
