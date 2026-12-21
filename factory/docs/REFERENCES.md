# Public references and hashes

- Space Station 4.2.2.3:
  `https://tencent-android.cdn.flydigi.com/PC/SpaceStation4.0/Flydigi%20Space%20Station_setup_4.2.2.3.exe`
  SHA-256 `cee0ffe9ae6101256003995b424acf51b9518aa90736258872a0d710f0172e9f`.
- crazy-max/innoextract v1.13.0:
  `innoextract-linux-amd64` SHA-256
  `c898db2ecc282ff8d943e9868d03dd6f1fc6069ddd40430341b211f93826b360`.
- Official images and hashes from the public firmware tree `docs/flashing.md`:
  Main 7.2.2.8 `16f5c6e953fa14758bc337e9f61c5ecad75dd7a01918b7a72a66763d82a542db`,
  RF 1.0.4.8 `b8dae900e58b69fc6b0329bba89041042520d7aaf27860d44ca42e08a14d3eec`,
  Dongle 0.4.8.5 `3116de578957f4745b794a75a412ab9ef6d098e3da4d639889bedc4e9edd2519`.
- SI 3.6.0.5 and legacy 3.5.1.8 are inside Space Station 4.2.2.3; SHA-256 are
  pinned in `vader5_factory_updater/constants.py`.
- Vader 5 Pro GPU/GPA6 and legacy protocol facts were implemented from public
  docs in `openflydigi` (`docs/protocol/gpa6.md`, `docs/protocol/settings.md`,
  `docs/research/vader5.md`) and the public `flydigi-vader-5-pro-fw`
  reconstruction. No proprietary binary or dump is stored in this repository.
- `reference/linux-si/` supplied the initial SCSI bridge shape; the production
  bridge generalizes sysfs discovery, `/dev/sgN` selection, session token/port
  and strict CDB guards.
