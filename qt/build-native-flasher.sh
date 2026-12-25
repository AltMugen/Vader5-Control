#!/bin/sh
# Build the pinned Go source; never obtain firmware/loader blobs or install.
# Usage: build-native-flasher.sh /path/to/clean/si-pr /new/output-dir [/path/to/go]
set -eu
[ "$#" -ge 2 ] || { echo "Usage: $0 SOURCE OUTPUT [GO]" >&2; exit 2; }
source_dir=$(cd "$1" && pwd)
output=$2
go_bin=${3:-go}
case "$go_bin" in */*) go_bin=$(realpath "$go_bin");; esac
commit=fdb4b1305d88d2626f2b84dde9647a5e47b72616
[ "$(git -C "$source_dir" rev-parse HEAD)" = "$commit" ] || { echo "Wrong Go source revision" >&2; exit 1; }
[ -z "$(git -C "$source_dir" status --porcelain)" ] || { echo "Source must be clean" >&2; exit 1; }
[ ! -e "$output" ] || { echo "Use a new empty output path" >&2; exit 1; }
mkdir -m 700 "$output"
output=$(cd "$output" && pwd)
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off CGO_ENABLED=0 GOARCH=amd64 GOAMD64=v1 GOFLAGS=
"$go_bin" version | grep -q '^go version go1\.27\.3 ' || { echo "Go 1.27.3 required" >&2; exit 1; }
(cd "$source_dir"
  GOOS=linux "$go_bin" build -mod=readonly -trimpath -buildvcs=true -ldflags '-X main.buildVersion=fdb4b13' -o "$output/flydigi-vader-5-pro-flasher-fdb4b13" .
  GOOS=windows "$go_bin" build -mod=readonly -trimpath -buildvcs=true -ldflags '-X main.buildVersion=fdb4b13' -o "$output/flydigi-vader-5-pro-flasher-fdb4b13.exe" .
)
cat > "$output/SHA256SUMS.txt" <<'EOF'
55fe53ac8a023915e6a3635f488120a3a324165a86daa1e3670749015fa848dd  flydigi-vader-5-pro-flasher-fdb4b13
acf5bd4445ce90855aa3f117cf9d6217c55d266b7f9d107f02658e053d67ac41  flydigi-vader-5-pro-flasher-fdb4b13.exe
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
Read-only SI backup uses two matching full reads and unchanged controller return checks. Windows requires elevated administrator process before mode entry. Read-only backup on one custom Main 7.2.2.8 / SI 3.6.0.5 / RF 1.0.4.8 Windows controller was verified. Same-version restoration of factory SI 3.6.0.5 from a verified palette-only source succeeded with predecessor 9178594 on one physical Windows controller, with a full 512 KiB backup, byte-for-byte target and unchanged 290816-byte tail verification and normal return. Windows SI transitions between versions, RF and receiver writes remain untested. Main GUI write, spare-slot readback and normal return were verified on one physical Windows controller; RF and receiver writes not tested.
fdb4b13 adds bounded pre-write Windows BR23 storage/loader readiness retries; no erase/program/reset retry. Readiness policy verified by mocks; see release notes for actual hardware validation.
Go 1.27.3, CGO_ENABLED=0, amd64, source revision clean, -trimpath.
MIT license and dependency notices in licenses/.
No firmware images, SI loader binaries, proprietary DLLs or user backups included.
EOF
printf '%s\n' "$commit" > "$output/SOURCE-COMMIT.txt"
echo "Verified binaries and notices: $output"
