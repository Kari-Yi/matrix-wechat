package internal

import (
	"bytes"
	"encoding/base64"
	"testing"
)

func TestGetAvatarBytesDecodesDataURI(t *testing.T) {
	want := []byte("group-avatar")
	source := "data:image/png;base64," + base64.StdEncoding.EncodeToString(want)

	got, err := getAvatarBytes(source)
	if err != nil {
		t.Fatalf("getAvatarBytes returned an error: %v", err)
	}
	if !bytes.Equal(got, want) {
		t.Fatalf("getAvatarBytes returned %q, want %q", got, want)
	}
}

func TestGetAvatarBytesRejectsInvalidDataURI(t *testing.T) {
	if _, err := getAvatarBytes("data:image/png,not-base64"); err == nil {
		t.Fatal("getAvatarBytes accepted a non-base64 data URI")
	}
}
