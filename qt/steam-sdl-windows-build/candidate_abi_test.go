package main

import (
	"bytes"
	"os"
	"path/filepath"
	"testing"
)

// Optional artifact-backed suite. Paths only point to disposable copies.
func TestCandidateABIAndMigration(t *testing.T) {
	root := os.Getenv("VADER5_TEST_SDL_ARTIFACTS")
	old := os.Getenv("VADER5_TEST_PREVIOUS_SDL")
	if root == "" || old == "" {
		t.Skip("artifact paths unset")
	}
	load := func(p string) []byte {
		b, e := os.ReadFile(p)
		if e != nil {
			t.Fatal(e)
		}
		return b
	}
	for _, x := range []struct{ name, want string }{{"SDL3-experimental.dll", "experimental"}, {"SDL3-merged.dll", "merged"}} {
		b := load(filepath.Join(root, x.name))
		d, e := abiDigest(b)
		if e != nil || d != exportDigest {
			t.Fatalf("ABI %s %s %v", x.name, d, e)
		}
		for _, n := range []int{3099800, 3200000} {
			p, e := padCandidate(b, n)
			if e != nil || len(p) != n || paddedVariant(p) != x.want {
				t.Fatalf("padding %s %d %v", x.name, n, e)
			}
			if !bytes.Equal(p[:previousBareSize], b[:previousBareSize]) {
				t.Fatal("payload changed")
			}
		}
	}
	b := load(old)
	if paddedVariant(b) != "experimental-v1" {
		t.Fatal("old release not recognized")
	}
	b = append(b, make([]byte, 1024)...)
	if paddedVariant(b) != "experimental-v1" {
		t.Fatal("old alternate length not recognized")
	}
	b[len(b)-1] = 1
	if paddedVariant(b) != "" {
		t.Fatal("nonzero tail accepted")
	}
}

func TestRealPriorReceiptRestoreAndRefresh(t *testing.T) {
	root := os.Getenv("VADER5_TEST_SDL_ARTIFACTS")
	old := os.Getenv("VADER5_TEST_PREVIOUS_SDL")
	refs := os.Getenv("VADER5_TEST_REFERENCE_ROOT")
	if root == "" || old == "" || refs == "" {
		t.Skip("artifact paths unset")
	}
	for _, kind := range []string{"reference-stable64", "reference-beta64"} {
		t.Run(kind, func(t *testing.T) {
			tmp := t.TempDir()
			steam := filepath.Join(tmp, "steam")
			priv := filepath.Join(tmp, "private")
			os.Mkdir(steam, 0700)
			os.Mkdir(priv, 0700)
			mustRead := func(p string) []byte {
				b, e := os.ReadFile(p)
				if e != nil {
					t.Fatal(e)
				}
				return b
			}
			mustWrite := func(p string, b []byte) {
				if e := os.WriteFile(p, b, 0600); e != nil {
					t.Fatal(e)
				}
			}
			for _, name := range []string{"steam.exe", "steamclient64.dll", "SDL3.dll"} {
				mustWrite(filepath.Join(steam, name), mustRead(filepath.Join(refs, kind, name)))
			}
			original := mustRead(filepath.Join(steam, "SDL3.dll"))
			prev := mustRead(old)
			st, e := inspect(steam, known)
			if e != nil || st.state != "stock" {
				t.Fatalf("stock inspect: %+v %v", st.state, e)
			}
			origPins := known
			origPins.stock = st.hash
			backup, e := makeBackup(priv, steam, st.clientIdentity, original, origPins)
			if e != nil {
				t.Fatal(e)
			}
			if e = writeReceipt(filepath.Dir(backup), receipt{Original: sha(original), Patched: sha(prev), Length: len(original)}); e != nil {
				t.Fatal(e)
			}
			mustWrite(filepath.Join(steam, "SDL3.dll"), prev)
			r := runner{pins: known, bundle: root, private: priv, idle: func() error { return nil }, replace: func(dest, src, expected string) error { return os.Rename(src, dest) }}
			if st, e = inspect(steam, known); e != nil || st.state != "experimental-v1" {
				t.Fatalf("old inspect %s %v", st.state, e)
			}
			if e = r.change(steam, "restore", ""); e != nil {
				t.Fatal(e)
			}
			if !bytes.Equal(mustRead(filepath.Join(steam, "SDL3.dll")), original) {
				t.Fatal("wrong original restored")
			}
			if e = r.change(steam, "apply", "experimental"); e != nil {
				t.Fatal(e)
			}
			if st, e = inspect(steam, known); e != nil || st.state != "experimental" {
				t.Fatalf("new inspect %s %v", st.state, e)
			}
			if e = r.change(steam, "restore", ""); e != nil {
				t.Fatal(e)
			}
			if !bytes.Equal(mustRead(filepath.Join(steam, "SDL3.dll")), original) {
				t.Fatal("new rollback mismatch")
			}
		})
	}
}
