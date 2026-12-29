package main

import (
	"bytes"
	"debug/pe"
	"encoding/binary"
	"fmt"
	"strings"
)

const exportDigest = "91f91864ff820172f96a96d5af1e0427881e207d64abd1cf8610b70d0e4f6a29"
const previousBareSize = 2531106
const bareSize = 2532130
const bareExperimentalHash = "bf78b082a383c0a919a6223d984a9eec32844b00550df00bb1ce28bd85dee0ea"
const previousBareExperimentalHash = "3b43a5a07b79ed056243c87dc3357abfec835bf1e2cf2373e8a94aa1c85aa0a3"
const bareMergedHash = "2a58e254a8238b060217ece8ac89b3fb3b9c70243155d5ac04119bef693c13f9"

// Accept exact exported ABI, not a version label or an arbitrary PE file.
// Never execute untrusted original code. Require every ordinal to be named.
func abiDigest(b []byte) (string, error) {
	fail := func() (string, error) { return "", fmt.Errorf("invalid or incompatible PE exports") }
	if !pe64(b) {
		return fail()
	}
	f, e := pe.NewFile(bytes.NewReader(b))
	if e != nil {
		return "", e
	}
	defer f.Close()
	h, ok := f.OptionalHeader.(*pe.OptionalHeader64)
	if !ok || h.NumberOfRvaAndSizes < 1 {
		return fail()
	}
	rva := func(v, n uint32) ([]byte, bool) {
		for _, s := range f.Sections {
			if v < s.VirtualAddress {
				continue
			}
			off := uint64(v) - uint64(s.VirtualAddress)
			if off+uint64(n) > uint64(s.Size) {
				continue
			}
			start := uint64(s.Offset) + off
			end := start + uint64(n)
			if end > uint64(len(b)) {
				return nil, false
			}
			return b[start:end], true
		}
		return nil, false
	}
	cstr := func(v uint32) (string, bool) {
		for n := uint32(1); n <= 512; n++ {
			x, ok := rva(v, n)
			if !ok {
				return "", false
			}
			if x[n-1] == 0 {
				if n <= 1 {
					return "", false
				}
				for _, c := range x[:n-1] {
					if c < 0x21 || c > 0x7e {
						return "", false
					}
				}
				return string(x[:n-1]), true
			}
		}
		return "", false
	}
	u := binary.LittleEndian.Uint32
	exp, ok := rva(h.DataDirectory[0].VirtualAddress, 40)
	if !ok || h.DataDirectory[0].Size < 40 {
		return fail()
	}
	name, ok := cstr(u(exp[12:16]))
	if !ok || !strings.EqualFold(name, "SDL3.dll") {
		return fail()
	}
	base, nf, nn := u(exp[16:20]), u(exp[20:24]), u(exp[24:28])
	if nf == 0 || nf != nn || nf > 16384 || base > 65535 || base+nf > 65536 {
		return fail()
	}
	funcs, ok := rva(u(exp[28:32]), 4*nf)
	if !ok {
		return fail()
	}
	names, ok := rva(u(exp[32:36]), 4*nn)
	if !ok {
		return fail()
	}
	ords, ok := rva(u(exp[36:40]), 2*nn)
	if !ok {
		return fail()
	}
	entries := make([]string, nf)
	used := map[string]bool{}
	for i := uint32(0); i < nn; i++ {
		o := uint32(binary.LittleEndian.Uint16(ords[i*2 : i*2+2]))
		if o >= nf || entries[o] != "" || u(funcs[o*4:o*4+4]) == 0 {
			return fail()
		}
		sym, ok := cstr(u(names[i*4 : i*4+4]))
		if !ok || used[sym] {
			return fail()
		}
		used[sym] = true
		entries[o] = sym
	}
	var out strings.Builder
	for i, n := range entries {
		if n == "" {
			return fail()
		}
		fmt.Fprintf(&out, "%d:%s\n", base+uint32(i), n)
	}
	return sha([]byte(out.String())), nil
}
func compatibleStock(b []byte) bool {
	if len(b) < bareSize || bytes.Contains(b, []byte("Vader5-SDL-")) {
		return false
	}
	d, e := abiDigest(b)
	return e == nil && d == exportDigest
}
func paddedVariant(b []byte) string {
	// Recognize prior releases even when their exact padding length differs.
	candidates := []struct {
		size        int
		hash, state string
	}{
		{bareSize, bareExperimentalHash, "experimental"},
		{previousBareSize, bareMergedHash, "merged"},
		{previousBareSize, previousBareExperimentalHash, "experimental-v1"},
	}
	for _, c := range candidates {
		if len(b) < c.size {
			continue
		}
		if bytes.Count(b[c.size:], []byte{0}) != len(b)-c.size {
			continue
		}
		if sha(b[:c.size]) == c.hash {
			return c.state
		}
	}
	return ""
}
func padCandidate(b []byte, n int) ([]byte, error) {
	size := bareSize
	if len(b) >= previousBareSize && sha(b[:previousBareSize]) == bareMergedHash {
		size = previousBareSize
	}
	if n < size || len(b) < size || n > maxRead {
		return nil, fmt.Errorf("candidate is larger than original")
	}
	out := make([]byte, n)
	copy(out, b[:size])
	return out, nil
}
