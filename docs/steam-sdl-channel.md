# Independent temporary Steam SDL patch channel

One application release must embed the publisher public key and this channel
implementation. After that, no application release is needed for routine
Linux/Windows patch payload changes or retirement of the Overview card.

The single permanent prerelease `steam-sdl-channel` contains the signed
catalog and versioned immutable ZIP assets. The channel is live only after that
prerelease and its verified initial assets are published; until then the embedded
patch remains available. It is not a normal application release.

## Trust and policy

- Catalog URL is fixed to this project's own GitHub release:
  `https://github.com/AltMugen/Vader5-Control/releases/download/steam-sdl-channel/catalog.json`.
- One RSA-3072 public key is embedded in the application. The RSA/SHA-256
  PKCS#1 v1.5 signature authenticates the **entire** manifest, not just a
  downloaded hash. GitHub/TLS transport does not define content trust.
- The owner-only private signing key is stored outside Git (on the maintainer's
  workstation, `~/.config/vader5-publisher/steam-sdl-signing/private.pem`).
  Do not upload it, include it in builds, or copy it to a public CI secret.
  Keep a secure independent backup. Replacing/rotating the embedded key
  requires a new application release.
- The catalog contains a global increasing `sequence` and independent
  `linux-x86_64` and `windows-x64` policies. A platform version cannot
  decrease or be reused for different package contents. Retirement may retain
  the last version. Stored signed catalog history prevents stale/replayed
  catalog downgrades; old authenticated payloads remain for rollback.
- Asset paths are derived, not supplied by the catalog. Inventory includes exact
  size and SHA-256 for the ZIP and every allowed file. No archive extraction
  paths, arbitrary URLs or commands are accepted. Both adapters retain their
  existing Steam eligibility, process, stock SHA, ABI and recovery receipt
  checks. Windows downloads include the matching qualified guard executable.
- Automatic update setting also checks the small signed catalog at startup.
  A manual Check in Overview or the application's existing Check updates
  button fetches the applicable verified bundle into private local cache.
  Neither checking nor downloading changes Steam. Apply is explicit.
- Offline: the embedded patch is the fallback before a newer signed policy is
  known. After a newer policy is known, the application will not install an
  older candidate merely because the download failed. Cached signed assets
  remain usable offline. A corrupt/tampered known cache disables installation; a manual check can repair a damaged package from a newly authenticated identical asset. Do not remove the cache while a remote patch remains installed: a previous Windows guard may be required for offline restoration.
- Retirement is per platform. The install/update control disappears; an
  installed or uncertain patch remains visible so restoration isn't stranded.
  Once restored (or no patch is present), the Overview card is hidden. A
  subsequent signed active policy can bring it back. A manual app update check
  still checks the patch catalog even when the Overview card is hidden.
  Retirement does **not** forcibly alter any user's Steam installation.

## Maintainer: release a patch independently

1. Build/qualify the new SDL plus existing platform runner exactly as usual.
   For Windows, include all three pinned files (`steam-sdl-fix.exe`,
   `SDL3-experimental.dll`, `SDL3-merged.dll`). Requalify export ABI against
   relevant Steam builds and the old installed patch restore test. For Linux,
   include `manifest.json`, `libSDL3.so.0`, `steam-sdl-loader.so`,
   `steam-sdl-loader.c`, `SDL-LICENSE.txt`, and `BUILD-SOURCE.txt`.
   Confirm compatible Linux stock revision and native ABI before publishing.
2. Choose a **new numeric version** (bundled version is 1). Generate a ZIP and
   signed-inventory fragment in a scratch directory with these commands:

   ```sh
   # example Windows patch v2
   python3 tools/steam-sdl-publish.py pack --platform windows-x64 --version 2 \
     --bundle-dir /path/to/qualified/windows-bundle \
     --output /path/to/scratch/steam-sdl-windows-x64-v2.zip \
     > /path/to/scratch/windows-entry.json

   # example Linux patch v2
   python3 tools/steam-sdl-publish.py pack --platform linux-x86_64 --version 2 \
     --bundle-dir /path/to/qualified/linux-bundle \
     --affected SDL-release-3.4.0-2139-gc53ff74f2 \
     --output /path/to/scratch/steam-sdl-linux-x86_64-v2.zip \
     > /path/to/scratch/linux-entry.json
   ```

3. Prepare the payload JSON:
   ```json
   {
     "schema": 1,
     "sequence": 1,
     "platforms": {
       "linux-x86_64": {"version": 1, "status": "retired"},
       "windows-x64": {"version": 1, "status": "retired"}
     }
   }
   ```
   Replace the active platform objects with their generated entry objects. For
   later changes, preserve the unaffected platform object, increase
   `sequence` globally and bump only the updated platform's `version`.
   To retain the last package for restoration but hide the patch, replace the
   target platform policy with e.g. `{"version":2,"status":"retired"}`.
   Reactivation should use a new version, not reuse an old version after
   intervening retirement. Keep previous signed catalogs in maintainer backup.
4. Sign and verify **locally**, before touching GitHub:
   ```sh
   python3 tools/steam-sdl-publish.py sign \
     --manifest /path/to/scratch/payload.json \
     --private-key "$HOME/.config/vader5-publisher/steam-sdl-signing/private.pem" \
     --output /path/to/scratch/catalog.json
   python3 tools/steam-sdl-publish.py verify /path/to/scratch/catalog.json
   ```
   On subsequent releases include `--previous /path/to/last-signed/catalog.json`.
   A failed signature, wrong key or downgrade prevents the output.
5. On explicit publication approval, use the **one permanent prerelease**
   tagged `steam-sdl-channel`. Upload the new immutable versioned ZIP asset,
   e.g. `steam-sdl-windows-x64-v2.zip` or `steam-sdl-linux-x86_64-v2.zip`.
   Every version has its own filename in this same release; never overwrite,
   recycle, or remove old versioned ZIPs while users may need restoration.
   The asset URL is derived from the permanent channel tag and its filename.
6. Only after verifying those asset hashes, replace **only** the signed
   `catalog.json` asset in the same prerelease. Do not mark this prerelease
   as a stable app release: the existing app update checker ignores prereleases.
   Subsequent patch updates require only the new platform ZIP and the signed
   catalog, never new tags/releases or a GUI app release. Retirement changes
   only `catalog.json`; all versioned ZIPs remain available.

The script prepares only local output; it performs no publication. For a first
public app release featuring this mechanism, coordinate publication of the
initial signed catalog and both qualified packages after physical testing.

## One-command retirement (no binaries rebuilt)

Given the last valid signed catalog, generate a new signed one (new output
directory, old catalog preserved):

```sh
python3 tools/steam-sdl-publish.py retire \
  --previous /path/to/last-signed/catalog.json \
  --platform all \
  --private-key "$HOME/.config/vader5-publisher/steam-sdl-signing/private.pem" \
  --output /path/to/retired/catalog.json
python3 tools/steam-sdl-publish.py verify /path/to/retired/catalog.json
```

Use `--platform linux-x86_64` or `--platform windows-x64` to retire only
one platform. It increments the sequence, preserves each platform's version,
and emits the signed catalog; nothing is uploaded. Publish only the new
`catalog.json` after the owner approves.
