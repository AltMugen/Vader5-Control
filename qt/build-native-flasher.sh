#!/bin/sh
# Build the pinned Go source; never obtain firmware/loader blobs or install.
# Usage: build-native-flasher.sh LINUX_SOURCE OUTPUT GO WINDOWS_SOURCE
set -eu
[ "$#" -eq 4 ] || { echo "Usage: $0 LINUX_SOURCE OUTPUT GO WINDOWS_SOURCE" >&2; exit 2; }
source_dir=$(cd "$1" && pwd)
output=$2
go_bin=${3:-go}
case "$go_bin" in */*) go_bin=$(realpath "$go_bin");; esac
commit=78a6dc1c88bf8de88ebd2236b9b540f6181d2bf4
windows_commit=25bb6ad2a2bcb1ad77f0a98f86f9605897b329de
windows_source=$(cd "$4" && pwd)
[ "$(git -C "$windows_source" rev-parse HEAD)" = "$windows_commit" ] || { echo "Wrong Windows Go source revision" >&2; exit 1; }
[ -z "$(git -C "$windows_source" status --porcelain)" ] || { echo "Windows source must be clean" >&2; exit 1; }
[ "$(git -C "$windows_source" rev-parse refs/tags/v0.4.0^{commit})" = "5be23f25553b52cdd6e9ee50d4d7c80902e5d603" ] || { echo "Wrong Windows base tag" >&2; exit 1; }
[ "$(git -C "$source_dir" rev-parse HEAD)" = "$commit" ] || { echo "Wrong Go source revision" >&2; exit 1; }
[ "$(git -C "$source_dir" rev-parse refs/tags/v0.4.0^{commit})" = "5be23f25553b52cdd6e9ee50d4d7c80902e5d603" ] || { echo "Wrong upstream v0.4.0 base tag" >&2; exit 1; }
[ -z "$(git -C "$source_dir" status --porcelain)" ] || { echo "Source must be clean" >&2; exit 1; }
[ ! -e "$output" ] || { echo "Use a new empty output path" >&2; exit 1; }
mkdir -m 700 "$output"
output=$(cd "$output" && pwd)
export GOWORK=off GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off CGO_ENABLED=0 GOARCH=amd64 GOAMD64=v1 GOFLAGS=
"$go_bin" version | grep -q '^go version go1\.27\.3 ' || { echo "Go 1.27.3 required" >&2; exit 1; }
(cd "$source_dir"
  GOOS=linux "$go_bin" build -mod=readonly -trimpath -buildvcs=true -ldflags '-X main.buildVersion=0.4.0-altmugen.2' -o "$output/flydigi-vader-5-pro-flasher-78a6dc1" .
)
(cd "$windows_source"
  GOOS=windows "$go_bin" build -mod=readonly -trimpath -buildvcs=true -ldflags '-X main.buildVersion=0.4.0-altmugen.3' -o "$output/flydigi-vader-5-pro-flasher-25bb6ad.exe" .
)
cat > "$output/SHA256SUMS.txt" <<'EOF'
d0da477611c4a094f28dc1de78b6735bd27518a9776e31a38b4ca23a291c6033  flydigi-vader-5-pro-flasher-78a6dc1
8ad99904ebc620f65d4464e68643261416f2f52fa5e66ab350aea11a0723c6be  flydigi-vader-5-pro-flasher-25bb6ad.exe
EOF
(cd "$output" && sha256sum -c SHA256SUMS.txt)
mkdir "$output/licenses"
cp "$source_dir/LICENSE" "$output/licenses/flasher-MIT.txt"
modcache=$("$go_bin" env GOMODCACHE)
goroot=$("$go_bin" env GOROOT)
cp "$modcache/github.com/ebitengine/purego@v0.11.3/LICENSE" "$output/licenses/purego-LICENSE.txt"
cp "$modcache/github.com/telesma-app/hid@v0.16.0/LICENSE" "$output/licenses/hid-LICENSE.txt"
cp "$modcache/github.com/urfave/cli/v3@v3.16.0/LICENSE" "$output/licenses/urfave-cli-LICENSE.txt"
cp "$modcache/golang.org/x/sys@v0.51.0/LICENSE" "$output/licenses/x-sys-LICENSE.txt"
cp "$modcache/golang.org/x/term@v0.49.0/LICENSE" "$output/licenses/x-term-LICENSE.txt"
cp "$goroot/LICENSE" "$output/licenses/go-LICENSE.txt"
[ ! -e "$goroot/PATENTS" ] || cp "$goroot/PATENTS" "$output/licenses/go-PATENTS.txt"
cat > "$output/NOTICE.txt" <<EOF
Flydigi Vader 5 Pro native Go flasher: Linux v0.4.0-altmugen.2, commit $commit; Windows v0.4.0-altmugen.3, commit $windows_commit
Windows-only bounded Main SET_REPORT recovery for exact legacy 7.1.5.4 / SI 3.6.0.5 / RF 1.0.4.8 and exact AltMugen Preview 5 Main SHA-256. Full spare-slot verification still required; stop on ambiguity.
Upstream: https://github.com/savely-krasovsky/flydigi-vader-5-pro-flasher
Exact BR23 flash identities 0xcd7113 and 0xcd7013 only. Default exact factory source, including the additional pinned factory 3.5.1.8 marker variant and one exact physical SI 3.5.1.7 source for upgrade to 3.6.0.5 only; opt-in narrowly validated factory SI 3.6.0.5 palette changes with exact stock reference and all other bytes checked. Typed pre-write refusal may preserve backup and verify one guarded normal return; no blind retry.
Read-only SI backup requires two matching reads and unchanged controller return.
See the upstream v0.4.0 documentation and application hardware validation notes.
Hardware observations on earlier binaries do not certify this build.
Go 1.27.3, CGO_ENABLED=0, amd64, source revision clean, -trimpath.
MIT license and dependency notices in licenses/.
No firmware images, SI loader binaries, proprietary DLLs or user backups included.
EOF
printf '%s\n' "$commit" > "$output/SOURCE-COMMIT.txt"
printf '%s\n' "$windows_commit" > "$output/SOURCE-COMMIT-WINDOWS.txt"
echo "Verified binaries and notices: $output"
