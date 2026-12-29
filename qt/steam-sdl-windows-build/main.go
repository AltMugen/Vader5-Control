package main

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"errors"
	"flag"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strings"
)

const stockHash = "547c92083d65045f7df0415b3ba17e59df9b5a4b550cfc8410b4d1606da7e414"
const steamHash = "d6af931b0289e8c7e818a08c8a0dbbe45c96fc945e9b89a6c13d36d1bce0266d"
const clientHash = "86733271337f4da121be79dbf1112373ffe1dc96484e4f5d8882f4bdafe0a8b1"
const mergedHash = "f72f92ecb5e4e7a2ef0c15778948c58857f146adb87abd2978936cf82d28c431"
const previousMergedHash = "d23b6d2a6980dff9736ce15270bcf7df2c8aab8eb1ceb3b46b8c08318a172f9f"
const betaStockHash = "63c269bd505fc2eccbcd7c39e38ce0abf2157bd7d40c54d100ddb1c47abdd3d1"
const experimentalHash = "63d7ce3d7b82e7e81bfc096a151924c272ecff2b2b457e323a8e1fffb57a559d"
const previousV4Hash = "96310e484a8ee01f724433c2bd9c0bfea71ecde799082b8c98939cff123e1078"
const previousV2Hash = "1dee871229d82fc7916fe138aad619c6c5b45bae9fb4ee4a073ed6d6b8d2f955"
const previousExperimentalHash = "6a243d296cd2d61206e5bb421cac4a67fdfaad74e0f0f0e0c0b12eb4d3e3ad3c"
const stockRevision = "SDL-release-3.4.0-2139-gc53ff74f2"
const mergedRevision = "Vader5-SDL-3.5.0-c53ff74f2-16960-16962"
const experimentalRevision = "Vader5-SDL-3.5.0-c53ff74f2-03d2d422"
const previousV4Revision = "Vader5-SDL-3.5.0-c53ff74f2-status-fallback-audit"
const previousExperimentalRevision = "Vader5-SDL-3.5.0-c53ff74f2-16960-16962-17038-17053"
const maxRead = 64 * 1024 * 1024

type pins struct{ stock, steam, client, merged, experimental string }

var known = pins{stockHash, steamHash, clientHash, mergedHash, experimentalHash}

func sha(b []byte) string       { h := sha256.Sum256(b); return hex.EncodeToString(h[:]) }
func samePath(a, b string) bool { return strings.EqualFold(filepath.Clean(a), filepath.Clean(b)) }

// Refuse reparse/symlink paths, special files and changes during reading.
func ordinaryPath(p string) error {
	resolved, e := filepath.EvalSymlinks(p)
	if e != nil {
		return fmt.Errorf("resolve %s: %w", p, e)
	}
	if !samePath(p, resolved) {
		return fmt.Errorf("reparse or symlink refused: %s", p)
	}
	return noReparse(p)
}
func readRegular(p string) ([]byte, error) {
	if e := ordinaryPath(p); e != nil {
		return nil, e
	}
	before, e := os.Lstat(p)
	if e != nil {
		return nil, e
	}
	if !before.Mode().IsRegular() || before.Size() > maxRead {
		return nil, errors.New("not an ordinary bounded file")
	}
	f, e := os.Open(p)
	if e != nil {
		return nil, e
	}
	defer f.Close()
	info, e := f.Stat()
	if e != nil || !os.SameFile(info, before) {
		return nil, errors.New("path changed during open")
	}
	data, e := io.ReadAll(io.LimitReader(f, maxRead+1))
	if e != nil {
		return nil, e
	}
	after, e := os.Lstat(p)
	if e != nil || !os.SameFile(after, before) || after.Size() != before.Size() || !after.ModTime().Equal(before.ModTime()) || len(data) != int(before.Size()) {
		return nil, errors.New("file changed while reading")
	}
	return data, nil
}
func pe64(b []byte) bool {
	if len(b) < 64 || string(b[:2]) != "MZ" {
		return false
	}
	p := int(binary.LittleEndian.Uint32(b[60:64]))
	return p >= 64 && p <= len(b)-26 && string(b[p:p+4]) == "PE\x00\x00" && binary.LittleEndian.Uint16(b[p+4:p+6]) == 0x8664 && binary.LittleEndian.Uint16(b[p+24:p+26]) == 0x20b
}
func revision(b []byte) string {
	for _, r := range []string{stockRevision, mergedRevision, experimentalRevision, previousV4Revision, previousExperimentalRevision} {
		if strings.Contains(string(b), r+"\x00") {
			return r
		}
	}
	return "unknown"
}

type status struct {
	root, path, hash, rev, state string
	clientIdentity               string
	legacyClient                 bool
	raw                          []byte
	qualified                    bool
}

func inspect(root string, p pins) (status, error) {
	var s status
	root, e := filepath.Abs(root)
	if e != nil {
		return s, e
	}
	if e = ordinaryPath(root); e != nil {
		return s, e
	}
	info, e := os.Stat(root)
	if e != nil || !info.IsDir() {
		return s, errors.New("Steam root is not an ordinary directory")
	}
	s.root = root
	s.path = filepath.Join(root, "SDL3.dll")
	exe, e := readRegular(filepath.Join(root, "steam.exe"))
	if e != nil {
		return s, e
	}
	client, e := readRegular(filepath.Join(root, "steamclient64.dll"))
	if e != nil {
		return s, e
	}
	s.raw, e = readRegular(s.path)
	if e != nil {
		return s, e
	}
	s.hash = sha(s.raw)
	s.rev = revision(s.raw)
	s.state = "unknown"
	if !pe64(exe) || !pe64(client) || !pe64(s.raw) {
		return s, errors.New("not an x64 Steam installation")
	}
	s.clientIdentity = sha([]byte(sha(exe) + sha(client)))
	s.legacyClient = sha(exe) == p.steam && sha(client) == p.client
	s.qualified = true // all three PE files are x64; SDL identity, not client build, gates writes
	switch s.hash {
	case p.stock, betaStockHash:
		s.state = "stock"
	case p.merged:
		s.state = "merged"
	case p.experimental:
		s.state = "experimental"
	case previousV4Hash, previousExperimentalHash, previousV2Hash, previousMergedHash:
		s.state = "experimental-v1"
	default:
		if v := paddedVariant(s.raw); v != "" {
			s.state = v
		} else if compatibleStock(s.raw) {
			s.state = "stock-compatible"
		}
	}
	return s, nil
}
func (s status) trusted() error {
	if !s.qualified || s.state == "unknown" {
		return errors.New("incompatible Windows SDL exports or unknown patch: no changes")
	}
	return nil
}
func show(s status) {
	fmt.Printf("Steam root: %s\nSDL3 SHA-256: %s\nRevision: %s\nState: %s\nWin64 SDL export ABI qualified: %t\n", s.root, s.hash, s.rev, s.state, s.qualified && s.state != "unknown")
}
func backupPath(base, root string) string {
	h := sha([]byte(strings.ToLower(root)))
	return filepath.Join(base, "Vader5-Control", "steam-sdl-win64", h[:24], "SDL3-original.dll")
}
func boundBackupPath(base, root, clientIdentity string) string {
	return filepath.Join(filepath.Dir(backupPath(base, root)), clientIdentity, "SDL3-original.dll")
}
func makeBackup(base, root, clientIdentity string, stock []byte, p pins) (string, error) {
	path := v4Backup(base, root, clientIdentity, p.stock)
	// Ensure the existing private root is not a symlink / reparse.
	if e := ordinaryPath(base); e != nil {
		return "", e
	}
	parent := filepath.Dir(path)
	// Create each directory independently, validating its type and path.
	rel, e := filepath.Rel(base, parent)
	if e != nil {
		return "", e
	}
	dir := base
	for _, part := range strings.Split(rel, string(filepath.Separator)) {
		if part == "" || part == ".." || part == "." {
			return "", errors.New("bad backup path")
		}
		dir = filepath.Join(dir, part)
		e = os.Mkdir(dir, 0700)
		if e != nil && !os.IsExist(e) {
			return "", e
		}
		if e = ordinaryPath(dir); e != nil {
			return "", e
		}
		i, e := os.Stat(dir)
		if e != nil || !i.IsDir() {
			return "", errors.New("unsafe backup directory")
		}
	}
	existing, e := readRegular(path)
	if e == nil {
		if sha(existing) != p.stock {
			return "", errors.New("existing backup unknown; refused")
		}
		return path, nil
	}
	if !errors.Is(e, os.ErrNotExist) {
		return "", e
	}
	if sha(stock) != p.stock {
		return "", errors.New("original DLL mismatch")
	}
	f, e := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	if e != nil {
		return "", e
	}
	_, w := f.Write(stock)
	sync := f.Sync()
	closeErr := f.Close()
	if e = errors.Join(w, sync, closeErr); e != nil {
		return "", e
	}
	check, e := readRegular(path)
	if e != nil || sha(check) != p.stock {
		return "", errors.New("backup readback mismatch")
	}
	return path, nil
}

type runner struct {
	pins            pins
	bundle, private string
	idle            func() error
	replace         func(string, string, string) error
}

func (r runner) change(root, action, variant string) error {
	current, e := inspect(root, r.pins)
	if e != nil {
		return e
	}
	if e = current.trusted(); e != nil {
		return e
	}
	if e = r.idle(); e != nil {
		return e
	}
	var data []byte
	switch action {
	case "apply":
		if current.state != "stock" && current.state != "stock-compatible" {
			return errors.New("restore known original before applying or switching variant")
		}
		expected := r.pins.merged
		name := "SDL3-merged.dll"
		if variant == "experimental" {
			expected = r.pins.experimental
			name = "SDL3-experimental.dll"
		} else if variant != "merged" {
			return errors.New("variant must be merged or experimental")
		}
		data, e = readRegular(filepath.Join(r.bundle, name))
		if e != nil {
			return e
		}
		if !pe64(data) || sha(data) != expected {
			return fmt.Errorf("candidate hash/ABI not qualified: file=%s hash=%s expected=%s pe64=%t", filepath.Join(r.bundle, name), sha(data), expected, pe64(data))
		}
		if r.pins.stock == stockHash {
			if current.state == "stock-compatible" && !compatibleStock(current.raw) {
				return errors.New("original SDL ABI changed")
			}
			data, e = padCandidate(data, len(current.raw))
			if e != nil {
				return e
			}
		} else if len(data) != len(current.raw) {
			return errors.New("candidate length differs from original")
		}
		selected := r.pins
		selected.stock = current.hash
		path, e := makeBackup(r.private, current.root, current.clientIdentity, current.raw, selected)
		if e != nil {
			return e
		}
		if e = writeReceipt(filepath.Dir(path), receipt{Original: current.hash, Patched: sha(data), Length: len(current.raw)}); e != nil {
			return e
		}
		fmt.Println("Verified original backup:", path)
	case "restore":
		if current.state == "stock" || current.state == "stock-compatible" {
			fmt.Println("Already stock; no changes")
			return nil
		}
		rec, re := readReceipt(v4Dir(r.private, current.root, current.clientIdentity))
		if re == nil {
			if rec.Patched != current.hash || rec.Length != len(current.raw) {
				return errors.New("receipt does not match installed patch")
			}
			data, e = readRegular(v4Backup(r.private, current.root, current.clientIdentity, rec.Original))
			if e != nil {
				return e
			}
			if sha(data) != rec.Original || len(data) != rec.Length || !pe64(data) {
				return errors.New("exact original backup mismatch")
			}
		} else if errors.Is(re, os.ErrNotExist) {
			path := boundBackupPath(r.private, current.root, current.clientIdentity)
			if current.state == "experimental-v1" && current.legacyClient {
				path = backupPath(r.private, current.root)
			}
			data, e = readRegular(path)
			if e != nil {
				return e
			}
			if (sha(data) != r.pins.stock && sha(data) != betaStockHash) || !pe64(data) {
				return errors.New("original backup hash not qualified")
			}
		} else {
			return re
		}
	default:
		return errors.New("unknown action")
	}
	// Stage and verify the replacement before exclusive in-place writing, after
	// repeating all process, root and exact stock/client/patch identity checks.
	f, e := os.CreateTemp(current.root, ".vader5-sdl-*.tmp")
	if e != nil {
		return e
	}
	tmp := f.Name()
	defer os.Remove(tmp)
	_, w := f.Write(data)
	sync := f.Sync()
	cl := f.Close()
	if e = errors.Join(w, sync, cl); e != nil {
		return e
	}
	staged, e := readRegular(tmp)
	if e != nil || sha(staged) != sha(data) {
		return errors.New("staged hash mismatch")
	}
	if e = r.idle(); e != nil {
		return e
	}
	now, e := inspect(root, r.pins)
	if e != nil {
		return e
	}
	if e = now.trusted(); e != nil || now.hash != current.hash || now.clientIdentity != current.clientIdentity || !samePath(now.root, current.root) {
		return errors.New("Steam changed during preparation; no replacement")
	}
	if e = r.replace(current.path, tmp, current.hash); e != nil {
		return fmt.Errorf("replacement failed; original backup retained; do not retry blindly: %w", e)
	}
	out, e := readRegular(current.path)
	if e != nil || sha(out) != sha(data) {
		return errors.New("post-replace check failed; keep backup and inspect, no blind retry")
	}
	fmt.Println("Verified DLL replacement:", sha(out))
	return nil
}
func main() {
	if len(os.Args) < 2 {
		fmt.Println("Usage: steam-sdl-fix inspect|apply|restore -steam-root PATH [-variant merged|experimental] [-confirm ...]")
		return
	}
	action := os.Args[1]
	fs := flag.NewFlagSet(action, flag.ExitOnError)
	root := fs.String("steam-root", "", "Steam root (containing steam.exe)")
	variant := fs.String("variant", "merged", "merged or experimental")
	confirm := fs.String("confirm", "", "explicit operation confirmation")
	fs.Parse(os.Args[2:])
	if *root == "" {
		fmt.Fprintln(os.Stderr, "explicit -steam-root required")
		os.Exit(2)
	}
	if action == "inspect" {
		s, e := inspect(*root, known)
		if e != nil {
			fmt.Fprintln(os.Stderr, e)
			os.Exit(1)
		}
		show(s)
		if e = s.trusted(); e != nil {
			fmt.Fprintln(os.Stderr, e)
			os.Exit(1)
		}
		return
	}
	if !platformWindows() {
		fmt.Fprintln(os.Stderr, "Windows only")
		os.Exit(1)
	}
	required := "APPLY-STEAM-SDL"
	if action == "restore" {
		required = "RESTORE-STEAM-SDL"
	} else if action != "apply" {
		fmt.Fprintln(os.Stderr, "unknown action")
		os.Exit(2)
	}
	if *confirm != required {
		fmt.Fprintln(os.Stderr, "No changes. Explicit confirmation required:", required)
		os.Exit(2)
	}
	exe, e := os.Executable()
	if e != nil {
		fmt.Fprintln(os.Stderr, e)
		os.Exit(1)
	}
	private := os.Getenv("LOCALAPPDATA")
	if private == "" || !filepath.IsAbs(private) {
		fmt.Fprintln(os.Stderr, "LOCALAPPDATA unavailable")
		os.Exit(1)
	}
	r := runner{known, filepath.Dir(exe), private, ensureIdle, replaceDLL}
	if e = r.change(*root, action, *variant); e != nil {
		fmt.Fprintln(os.Stderr, e)
		os.Exit(1)
	}
}
