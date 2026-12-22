#!/bin/sh
# Build the pinned Go source; never obtain firmware/loader blobs or install.
# Usage: build-native-flasher.sh /path/to/clean/si-pr /new/output-dir [/path/to/go]
set -eu
[ "$#" -ge 2 ] || { echo "Usage: $0 SOURCE OUTPUT [GO]" >&2; exit 2; }
source_dir=$(cd "$1" && pwd)
output=$2
go_bin=${3:-go}
case "$go_bin" in */*) go_bin=$(realpath "$go_bin");; esac
commit=3f534d92f81ff5879fe16a3204779f914d3aa0df
[ "$(git -C "$source_dir" rev-parse HEAD)" = "$commit" ] || { echo "Wrong Go source revision" >&2; exit 1; }
[ -z "$(git -C "$source_dir" status --porcelain)" ] || { echo "Source must be clean" >&2; exit 1; }
[ ! -e "$output" ] || { echo "Use a new empty output path" >&2; exit 1; }
mkdir -m 700 "$output"
output=$(cd "$output" && pwd)
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off CGO_ENABLED=0 GOARCH=amd64 GOAMD64=v1 GOFLAGS=
"$go_bin" version | grep -q '^go version go1\.27\.3 ' || { echo "Go 1.27.3 required" >&2; exit 1; }
(cd "$source_dir"
  GOOS=linux "$go_bin" build -mod=readonly -trimpath -buildvcs=true -ldflags '-X main.buildVersion=3f534d9' -o "$output/flydigi-vader-5-pro-flasher-3f534d9" .
  GOOS=windows "$go_bin" build -mod=readonly -trimpath -buildvcs=true -ldflags '-X main.buildVersion=3f534d9' -o "$output/flydigi-vader-5-pro-flasher-3f534d9.exe" .
)
cat > "$output/SHA256SUMS.txt" <<'EOF'
fe8c46d290aff56715bfc948d553b19431250e2408803fa6f691d8e017bc6e22  flydigi-vader-5-pro-flasher-3f534d9
5b8f6419af4f189d17d0a28980ede7858c0519335285b05aab18cc29a4835123  flydigi-vader-5-pro-flasher-3f534d9.exe
EOF
(cd "$output" && sha256sum -c SHA256SUMS.txt)
mkdir "$output/licenses"
cp "$source_dir/LICENSE" "$output/licenses/flasher-MIT.txt"
modcache=$("$go_bin" env GOMODCACHE)
goroot=$("$go_bin" env GOROOT)
cp "$modcache/github.com/telesma-app/hid@v0.15.1/LICENSE" "$output/licenses/hid-LICENSE.txt"
cp "$modcache/github.com/urfave/cli/v3@v3.16.0/LICENSE" "$output/licenses/urfave-cli-LICENSE.txt"
cp "$modcache/golang.org/x/sys@v0.51.0/LICENSE" "$output/licenses/x-sys-LICENSE.txt"
cp "$modcache/golang.org/x/term@v0.49.0/LICENSE" "$output/licenses/x-term-LICENSE.txt"
cp "$goroot/LICENSE" "$output/licenses/go-LICENSE.txt"
[ ! -e "$goroot/PATENTS" ] || cp "$goroot/PATENTS" "$output/licenses/go-PATENTS.txt"
cat > "$output/NOTICE.txt" <<EOF
Flydigi Vader 5 Pro native Go flasher, commit $commit
Upstream: https://github.com/savely-krasovsky/flydigi-vader-5-pro-flasher
Native SI experimental extension; both directions hardware-tested on one Linux controller. Windows executable and simulated transfers tested in Wine; no Windows hardware validation.
Go 1.27.3, CGO_ENABLED=0, amd64, source revision clean, -trimpath.
MIT license and dependency notices in licenses/.
No firmware images, SI loader binaries, proprietary DLLs or user backups included.
EOF
echo "Verified binaries and notices: $output"
