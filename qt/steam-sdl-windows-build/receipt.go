package main

import (
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
)

type receipt struct {
	Original, Patched string
	Length            int
}

func validHash(h string) bool { b, e := hex.DecodeString(h); return e == nil && len(b) == 32 }
func v4Dir(base, root, client string) string {
	return filepath.Join(filepath.Dir(boundBackupPath(base, root, client)), "v4")
}
func v4Backup(base, root, client, original string) string {
	return filepath.Join(v4Dir(base, root, client), original+".dll")
}
func writeReceipt(dir string, r receipt) error {
	if !validHash(r.Original) || !validHash(r.Patched) || r.Length <= 0 || r.Length > maxRead {
		return errors.New("invalid receipt")
	}
	path := filepath.Join(dir, "active.json")
	if _, e := readRegular(path); e != nil && !errors.Is(e, os.ErrNotExist) {
		return e
	}
	temp, e := os.CreateTemp(dir, ".receipt-*.tmp")
	if e != nil {
		return e
	}
	name := temp.Name()
	defer os.Remove(name)
	b, e := json.Marshal(r)
	if e != nil {
		temp.Close()
		return e
	}
	_, we := temp.Write(b)
	se := temp.Sync()
	ce := temp.Close()
	if e = errors.Join(we, se, ce); e != nil {
		return e
	}
	if e = os.Rename(name, path); e != nil {
		return e
	}
	got, e := readRegular(path)
	if e != nil || sha(got) != sha(b) {
		return errors.New("receipt verification failed")
	}
	return nil
}
func readReceipt(dir string) (receipt, error) {
	var r receipt
	raw, e := readRegular(filepath.Join(dir, "active.json"))
	if e != nil {
		return r, e
	}
	if len(raw) > 1024 {
		return r, errors.New("receipt too large")
	}
	if e = json.Unmarshal(raw, &r); e != nil {
		return r, e
	}
	if !validHash(r.Original) || !validHash(r.Patched) || r.Length <= 0 || r.Length > maxRead {
		return r, fmt.Errorf("invalid receipt")
	}
	return r, nil
}
