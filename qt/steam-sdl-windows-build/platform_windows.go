//go:build windows

package main

import (
	"errors"
	"fmt"
	"golang.org/x/sys/windows"
	"io"
	"os"
	"path/filepath"
	"strings"
	"unsafe"
)

func platformWindows() bool { return true }
func noReparse(path string) error {
	for p := path; ; p = filepath.Dir(p) {
		w, e := windows.UTF16PtrFromString(p)
		if e != nil {
			return e
		}
		a, e := windows.GetFileAttributes(w)
		if e != nil {
			return fmt.Errorf("attributes %s: %w", p, e)
		}
		if a&windows.FILE_ATTRIBUTE_REPARSE_POINT != 0 {
			return errors.New("reparse path refused")
		}
		if filepath.Dir(p) == p {
			break
		}
	}
	return nil
}
func ensureIdle() error {
	snap, e := windows.CreateToolhelp32Snapshot(windows.TH32CS_SNAPPROCESS, 0)
	if e != nil {
		return e
	}
	defer windows.CloseHandle(snap)
	var p windows.ProcessEntry32
	p.Size = uint32(unsafe.Sizeof(p))
	for e = windows.Process32First(snap, &p); e == nil; e = windows.Process32Next(snap, &p) {
		n := strings.ToLower(windows.UTF16ToString(p.ExeFile[:]))
		switch n {
		case "steam.exe", "steamwebhelper.exe", "steamerrorreporter.exe", "steamerrorreporter64.exe", "gameoverlayui.exe", "gameoverlayui64.exe":
			return fmt.Errorf("close Steam and its games normally: running %s", n)
		}
	}
	if !errors.Is(e, windows.ERROR_NO_MORE_FILES) {
		return e
	}
	return nil
}
func replaceDLL(dest, src, expected string) error {
	if e := ordinaryPath(dest); e != nil {
		return e
	}
	data, e := readRegular(src)
	if e != nil {
		return e
	}
	w, e := windows.UTF16PtrFromString(dest)
	if e != nil {
		return e
	}
	handle, e := windows.CreateFile(w, windows.GENERIC_READ|windows.GENERIC_WRITE, 0, nil, windows.OPEN_EXISTING, windows.FILE_ATTRIBUTE_NORMAL|windows.FILE_FLAG_OPEN_REPARSE_POINT, 0)
	if e != nil {
		return e
	}
	f := os.NewFile(uintptr(handle), dest)
	defer f.Close()
	var info windows.ByHandleFileInformation
	if e = windows.GetFileInformationByHandle(handle, &info); e != nil {
		return e
	}
	if info.FileAttributes&(windows.FILE_ATTRIBUTE_REPARSE_POINT|windows.FILE_ATTRIBUTE_DIRECTORY) != 0 {
		return errors.New("not ordinary open file")
	}
	if info.NumberOfLinks != 1 {
		return errors.New("hardlinked SDL refused")
	}
	old, e := io.ReadAll(io.LimitReader(f, maxRead+1))
	if e != nil || len(old) > maxRead || sha(old) != expected {
		return errors.New("exclusive file identity changed; no write")
	}
	writeVerify := func(content []byte) error {
		if _, e := f.Seek(0, 0); e != nil {
			return e
		}
		n, e := f.Write(content)
		if e != nil || n != len(content) {
			return errors.New("incomplete write")
		}
		if e := f.Truncate(int64(len(content))); e != nil {
			return e
		}
		if e := f.Sync(); e != nil {
			return e
		}
		if _, e := f.Seek(0, 0); e != nil {
			return e
		}
		check, e := io.ReadAll(io.LimitReader(f, maxRead+1))
		if e != nil || sha(check) != sha(content) {
			return errors.New("exclusive readback mismatch")
		}
		return nil
	}
	if e := writeVerify(data); e != nil {
		if rb := writeVerify(old); rb != nil {
			return errors.Join(e, fmt.Errorf("rollback failed; verified backup retained: %w", rb))
		}
		return fmt.Errorf("write failed; original restored: %w", e)
	}
	return nil
}
