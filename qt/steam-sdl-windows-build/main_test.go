package main

import (
	"encoding/binary"
	"errors"
	"os"
	"path/filepath"
	"testing"
)

func fakePE(tag byte) []byte {
	b := make([]byte, 128)
	copy(b, "MZ")
	binary.LittleEndian.PutUint32(b[60:], 64)
	copy(b[64:], "PE\x00\x00")
	binary.LittleEndian.PutUint16(b[68:], 0x8664)
	binary.LittleEndian.PutUint16(b[88:], 0x20b)
	b[120] = tag
	return b
}
func fixture(t *testing.T) (runner, string, []byte, []byte) {
	t.Helper()
	q := t.TempDir()
	root := filepath.Join(q, "steam")
	bundle := filepath.Join(q, "bundle")
	priv := filepath.Join(q, "private")
	for _, p := range []string{root, bundle, priv} {
		if e := os.Mkdir(p, 0700); e != nil {
			t.Fatal(e)
		}
	}
	s, a, b, m, x := fakePE(1), fakePE(2), fakePE(3), fakePE(4), fakePE(5)
	p := pins{sha(s), sha(a), sha(b), sha(m), sha(x)}
	for name, data := range map[string][]byte{filepath.Join(root, "SDL3.dll"): s, filepath.Join(root, "steam.exe"): a, filepath.Join(root, "steamclient64.dll"): b, filepath.Join(bundle, "SDL3-merged.dll"): m, filepath.Join(bundle, "SDL3-experimental.dll"): x} {
		if e := os.WriteFile(name, data, 0600); e != nil {
			t.Fatal(e)
		}
	}
	return runner{pins: p, bundle: bundle, private: priv, idle: func() error { return nil }, replace: func(dest, src, expected string) error { return os.Rename(src, dest) }}, root, s, x
}
func TestApplyRestore(t *testing.T) {
	r, root, s, m := fixture(t)
	if e := r.change(root, "apply", "experimental"); e != nil {
		t.Fatal(e)
	}
	f, e := os.ReadFile(filepath.Join(root, "SDL3.dll"))
	if e != nil || sha(f) != sha(m) {
		t.Fatal("not patched")
	}
	if e = r.change(root, "apply", "merged"); e == nil {
		t.Fatal("overlaid another patch")
	}
	if e = r.change(root, "restore", ""); e != nil {
		t.Fatal(e)
	}
	f, e = os.ReadFile(filepath.Join(root, "SDL3.dll"))
	if e != nil || sha(f) != sha(s) {
		t.Fatal("not restored")
	}
	if e = r.change(root, "restore", ""); e != nil {
		t.Fatal(e)
	}
}
func TestRefusals(t *testing.T) {
	for _, kind := range []string{"unknown stock", "wrong bitness", "unknown candidate", "running steam", "changed on recheck", "wrong backup", "replace failure"} {
		t.Run(kind, func(t *testing.T) {
			r, root, s, _ := fixture(t)
			p := filepath.Join(root, "SDL3.dll")
			expected := sha(s)
			switch kind {
			case "unknown client":
				os.WriteFile(filepath.Join(root, "steamclient64.dll"), fakePE(9), 0600)
			case "unknown stock":
				x := fakePE(9)
				os.WriteFile(p, x, 0600)
				expected = sha(x)
			case "wrong bitness":
				x := fakePE(1)
				binary.LittleEndian.PutUint16(x[68:], 0x14c)
				os.WriteFile(p, x, 0600)
				expected = sha(x)
			case "unknown candidate":
				os.WriteFile(filepath.Join(r.bundle, "SDL3-experimental.dll"), fakePE(9), 0600)
			case "running steam":
				r.idle = func() error { return errors.New("steam running") }
			case "changed on recheck":
				calls := 0
				r.idle = func() error {
					calls++
					if calls == 2 {
						x := fakePE(9)
						os.WriteFile(p, x, 0600)
						expected = sha(x)
					}
					return nil
				}
			case "wrong backup":
				st, _ := inspect(root, r.pins)
				bp := v4Backup(r.private, root, st.clientIdentity, st.hash)
				os.MkdirAll(filepath.Dir(bp), 0700)
				os.WriteFile(bp, fakePE(9), 0600)
			case "replace failure":
				r.replace = func(string, string, string) error { return errors.New("locked") }
			}
			if e := r.change(root, "apply", "experimental"); e == nil {
				t.Fatal("unexpected success")
			}
			got, e := os.ReadFile(p)
			if e != nil || sha(got) != expected {
				t.Fatal("wrong file after refusal")
			}
		})
	}
}
func TestRestoreRefusesUpdatedClientAndUnknownDLL(t *testing.T) {
	r, root, _, m := fixture(t)
	if e := r.change(root, "apply", "experimental"); e != nil {
		t.Fatal(e)
	}
	os.WriteFile(filepath.Join(root, "steamclient64.dll"), fakePE(9), 0600)
	if e := r.change(root, "restore", ""); e == nil {
		t.Fatal("restore over changed client")
	}
	got, _ := os.ReadFile(filepath.Join(root, "SDL3.dll"))
	if sha(got) != sha(m) {
		t.Fatal("changed overridden DLL")
	}
}

func TestKnownSDLOnDifferentClient(t *testing.T) {
	r, root, s, _ := fixture(t)
	os.WriteFile(filepath.Join(root, "steamclient64.dll"), fakePE(9), 0600)
	if e := r.change(root, "apply", "experimental"); e != nil {
		t.Fatal(e)
	}
	if e := r.change(root, "restore", ""); e != nil {
		t.Fatal(e)
	}
	got, _ := os.ReadFile(filepath.Join(root, "SDL3.dll"))
	if sha(got) != sha(s) {
		t.Fatal("wrong original")
	}
}
