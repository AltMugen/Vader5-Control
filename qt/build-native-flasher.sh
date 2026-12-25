#!/bin/sh
# Build the pinned Go source; never obtain firmware/loader blobs or install.
# Usage: build-native-flasher.sh /path/to/clean/si-pr /new/output-dir [/path/to/go]
set -eu
[ "$#" -ge 2 ] || { echo "Usage: $0 SOURCE OUTPUT [GO]" >&2; exit 2; }
source_dir=$(cd "$1" && pwd)
output=$2
go_bin=${3:-go}
case "$go_bin" in */*) go_bin=$(realpath "$go_bin");; esac
commit=91785945a855d38e1fbadb9d11b31260d97af783
[ "$(git -C "$source_dir" rev-parse HEAD)" = "$commit" ] || { echo "Wrong Go source revision" >&2; exit 1; }
[ -z "$(git -C "$source_dir" status --porcelain)" ] || { echo "Source must be clean" >&2; exit 1; }
[ ! -e "$output" ] || { echo "Use a new empty output path" >&2; exit 1; }
mkdir -m 700 "$output"
output=$(cd "$output" && pwd)
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off CGO_ENABLED=0 GOARCH=amd64 GOAMD64=v1 GOFLAGS=
"$go_bin" version | grep -q '^go version go1\.27\.3 ' || { echo "Go 1.27.3 required" >&2; exit 1; }
(cd "$source_dir"
  GOOS=linux "$go_bin" build -mod=readonly -trimpath -buildvcs=true -ldflags '-X main.buildVersion=9178594' -o "$output/flydigi-vader-5-pro-flasher-9178594" .
  GOOS=windows "$go_bin" build -mod=readonly -trimpath -buildvcs=true -ldflags '-X main.buildVersion=9178594' -o "$output/flydigi-vader-5-pro-flasher-9178594.exe" .
)
cat > "$output/SHA256SUMS.txt" <<'EOF'
5135810b6238358c162d8db4c476fa777ed1c1be596f03ded86e44b7daae77d4  flydigi-vader-5-pro-flasher-9178594
00b3f16dbab1001252cc0424f692fbb54f419f5b0c8f1277168292c22c796fa8  flydigi-vader-5-pro-flasher-9178594.exe
EOF
(cd "$output" && sha256sum -c SHA256SUMS.txt)
mkdir "$output/licenses"
cp "$source_dir/LICENSE" "$output/licenses/flasher-MIT.txt"
modcache=$("$go_bin" env GOMODCACHE)
goroot=$("$go_bin" env GOROOT)
cp "$modcache/github.com/ebitengine/purego@v0.11.3/LICENSE" "$output/licenses/purego-LICENSE.txt"
cp "$modcache/github.com/telesma-app/hid@v0.15.1/LICENSE" "$output/licenses/hid-LICENSE.txt"
cp "$modcache/github.com/urfave/cli/v3@v3.16.0/LICENSE" "$output/licenses/urfave-cli-LICENSE.txt"
cp "$modcache/golang.org/x/sys@v0.51.0/LICENSE" "$output/licenses/x-sys-LICENSE.txt"
cp "$modcache/golang.org/x/term@v0.49.0/LICENSE" "$output/licenses/x-term-LICENSE.txt"
cp "$goroot/LICENSE" "$output/licenses/go-LICENSE.txt"
[ ! -e "$goroot/PATENTS" ] || cp "$goroot/PATENTS" "$output/licenses/go-PATENTS.txt"
cat > "$output/NOTICE.txt" <<EOF
Flydigi Vader 5 Pro native Go flasher, commit $commit
Upstream: https://github.com/savely-krasovsky/flydigi-vader-5-pro-flasher
Exact BR23 flash identities 0xcd7113 and 0xcd7013 only. Default exact factory source; opt-in narrowly validated factory SI 3.6.0.5 palette changes with exact stock reference and all other bytes checked. Typed pre-write refusal may preserve backup and verify one guarded normal return; no blind retry.
Read-only SI backup uses two matching full reads and unchanged controller return checks. Windows requires elevated administrator process before mode entry. Read-only backup on one custom Main 7.2.2.8 / SI 3.6.0.5 / RF 1.0.4.8 Windows controller was verified. Same-version restoration of factory SI 3.6.0.5 from a verified palette-only source succeeded on one physical Windows controller, with a full 512 KiB backup, byte-for-byte target and unchanged 290816-byte tail verification and normal return. Windows SI transitions between versions, RF and receiver writes remain untested. Main GUI write, spare-slot readback and normal return were verified on one physical Windows controller; RF and receiver writes not tested.
Go 1.27.3, CGO_ENABLED=0, amd64, source revision clean, -trimpath.
MIT license and dependency notices in licenses/.
No firmware images, SI loader binaries, proprietary DLLs or user backups included.
EOF
printf '%s\n' "$commit" > "$output/SOURCE-COMMIT.txt"
echo "Verified binaries and notices: $output"
