package main

import (
	"bytes"
	"flag"
	"path/filepath"
	"testing"

	"github.com/stretchr/testify/assert"
)

func TestRunRejectsWhatItCannotBrowse(t *testing.T) {
	missing := filepath.Join(t.TempDir(), "missing")

	assert.ErrorContains(t, run([]string{"extra"}, &bytes.Buffer{}), "unexpected arguments")
	assert.ErrorContains(t, run([]string{"--results", missing}, &bytes.Buffer{}), "not found")
	assert.ErrorContains(t, run([]string{"--results", "main.go"}, &bytes.Buffer{}), "not found")
}

func TestHelpListsTheOptions(t *testing.T) {
	var output bytes.Buffer

	assert.ErrorIs(t, run([]string{"-h"}, &output), flag.ErrHelp)
	assert.Contains(t, output.String(), "browser [--results PATH]")
}
