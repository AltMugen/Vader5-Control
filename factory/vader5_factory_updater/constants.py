"""Pinned official inputs, target versions and phase definitions.

All proprietary binaries and images stay outside tracked sources. The constants
here are hashes and public provenance only.
"""

DEVICE_TYPE = 130
VENDOR_ID = 0x37D7
PRODUCT_ID = 0x2401

# Device identity transitions observed during the official Vader 5 Pro update.
SWITCH_VID_PID = (0x057E, 0x2009)       # intermediate enumeration
BOOTLOADER_VID_PID = (0x4C4A, 0x2342)   # BR23 UBOOT1.00 mass storage

MAIN_TARGET = 0x7228      # 7.2.2.8
SI_TARGET = 0x3605        # 3.6.0.5
RF_TARGET = 0x1048        # 1.0.4.8
DONGLE_TARGET = 0x0485    # 0.4.8.5

MAIN_LEGACY = 0x7154      # 7.1.5.4
SI_LEGACY = frozenset((0x3517, 0x3518))  # 3.5.1.7 / 3.5.1.8

FEATURE_GPA6_VADER = 0x27
PROTOCOL_VERSIONS_GPA6 = (22, 110, 10)

SPACE_STATION_VERSION = '4.2.2.3'
SPACE_STATION_URL = (
    'https://tencent-android.cdn.flydigi.com/PC/SpaceStation4.0/'
    'Flydigi%20Space%20Station_setup_4.2.2.3.exe'
)
SPACE_STATION_MIRROR_URL = (
    'https://andriod-1300023079.cos.ap-shanghai.myqcloud.com/PC/'
    'SpaceStation4.0/Flydigi%20Space%20Station_setup_4.2.2.3.exe'
)
SPACE_STATION_SHA256 = 'cee0ffe9ae6101256003995b424acf51b9518aa90736258872a0d710f0172e9f'

INNOEXTRACT_VERSION = '1.13.0'
INNOEXTRACT_ASSETS = {
    'linux': (
        'https://github.com/crazy-max/innoextract/releases/download/v1.13.0/'
        'innoextract-linux-amd64',
        'c898db2ecc282ff8d943e9868d03dd6f1fc6069ddd40430341b211f93826b360',
    ),
    'windows': (
        'https://github.com/crazy-max/innoextract/releases/download/v1.13.0/'
        'innoextract-windows-amd64.exe',
        '5700fb1e82e6812bb341b964470537161e07a127d29eecfe176f5198cf215a59',
    ),
}

# Official Component images from docs/flashing.md of the public firmware tree.
OFFICIAL_IMAGES = {
    'main': {
        'url': 'https://api-web.cdn.flydigi.com/devicefirmwares/2026/12/02/'
               'OTA_F5_MH2113_Refactor_V7228_1130.bin',
        'sha256': '16f5c6e953fa14758bc337e9f61c5ecad75dd7a01918b7a72a66763d82a542db',
        'size': 218504,
        'kit_path': 'bin/controller/f5/5.0/main_chip_V7228.bin',
    },
    'rf': {
        'url': 'https://api-web.cdn.flydigi.com/devicefirmwares/2026/12/02/'
               'OTA_F5_8208_V1048_1130.bin',
        'sha256': 'b8dae900e58b69fc6b0329bba89041042520d7aaf27860d44ca42e08a14d3eec',
        'size': 27380,
        'kit_path': 'bin/controller/f5/5.0/rf_chip_V1048.bin',
    },
    'dongle': {
        'url': 'https://api-web.cdn.flydigi.com/devicefirmwares/2026/12/02/'
               'OTA_F5_Dongle_V0485_1130.bin',
        'sha256': '3116de578957f4745b794a75a412ab9ef6d098e3da4d639889bedc4e9edd2519',
        'size': 27028,
        'kit_path': 'bin/controller/f5/5.0/dongle_chip_V0485.bin',
    },
}

# Files taken from the SHA-256 verified official installer 4.2.2.3.
OFFICIAL_FILES = {
    'FirmwareConsole.exe': {
        'sha256': '76ececaa988c5493d38d045e366e7d327112c9f29d8be717a6b2be1ead70c971',
        'source': 'app/firmware/FirmwareConsole.exe',
    },
    'jl_firmware_upgrade_x64.dll': {
        'sha256': 'b29e78f9f9445251f5a59fd873fc00a5f058e73920575706080ece313553bdb1',
        'source': 'app/firmware/jl_firmware_upgrade_x64.dll',
    },
    'hidapi.dll': {
        'sha256': 'd4c05ba2138cb5259a7f796464b5eaa63b9f8f67bb5cb003f96989244ee01583',
        'source': 'app/firmware/hidapi.dll',
    },
    'bin/controller/f5/5.0/si_chip_V3605.ufw': {
        'sha256': '4634d9594dbea7ed1bd981a791489e8c4352279842f86e84f60c336662eccb53',
        'source': 'app/firmware/bin/controller/f5/5.0/si_chip_V3605.ufw',
    },
    'bin/controller/f5/4.0/si_chip_V3518.ufw': {
        'sha256': 'b9463b4cd73bd364144fb98997816bb52f134b8da03df2115d47f106de910005',
        'source': 'app/firmware/bin/controller/f5/4.0/si_chip_V3518.ufw',
    },
}

# Official FirmwareConsole arguments use ChipModule / ChipType numeric enums.
# ChipModule: Main 0, Rf 1, Si 2, Screen 4, Trigger 5, Dongle 6.
# ChipType: Telink 2, Megahunt 5, Jieli 9 (from Space Station 4.2.2.3).
PHASES = (
    {
        'name': 'si',
        'label': 'SI/JL 3.6.0.5',
        'chip_module': 2,
        'chip_type': 9,
        'asset': 'bin/controller/f5/5.0/si_chip_V3605.ufw',
        'target': SI_TARGET,
        'transition': 'br23',
    },
    {
        'name': 'rf',
        'label': 'RF 1.0.4.8',
        'chip_module': 1,
        'chip_type': 2,
        'asset': 'bin/controller/f5/5.0/rf_chip_V1048.bin',
        'target': RF_TARGET,
        'transition': 'controller',
    },
    {
        'name': 'main',
        'label': 'Main 7.2.2.8',
        'chip_module': 0,
        'chip_type': 5,
        'asset': 'bin/controller/f5/5.0/main_chip_V7228.bin',
        'target': MAIN_TARGET,
        'transition': 'controller',
    },
)

RECEIVER_PHASE = {
    'name': 'receiver',
    'label': 'Receiver 0.4.8.5',
    'chip_module': 6,
    'chip_type': 2,
    'asset': 'bin/controller/f5/5.0/dongle_chip_V0485.bin',
    'target': DONGLE_TARGET,
    'transition': 'controller',
}


def version_string(value):
    if not value:
        return None
    return '.'.join(str((value >> shift) & 15) for shift in (12, 8, 4, 0))


def version_valid(value):
    return bool(value) and all(((value >> shift) & 15) <= 9 for shift in (0, 4, 8, 12))
