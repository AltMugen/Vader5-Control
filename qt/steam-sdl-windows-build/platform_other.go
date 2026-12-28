//go:build !windows

package main

import "errors"

func platformWindows() bool                   { return false }
func noReparse(string) error                  { return nil }
func ensureIdle() error                       { return errors.New("Windows only") }
func replaceDLL(string, string, string) error { return errors.New("Windows only") }
