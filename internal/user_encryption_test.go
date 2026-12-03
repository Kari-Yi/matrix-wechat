package internal

import (
	"testing"

	"github.com/duo/matrix-wechat/internal/config"

	"maunium.net/go/mautrix/event"
	"maunium.net/go/mautrix/id"
)

func TestManagementRoomInitialStateWithoutEncryption(t *testing.T) {
	br := &WechatBridge{Config: &config.Config{}}
	if state := managementRoomInitialState(br); len(state) != 0 {
		t.Fatalf("expected no initial state, got %d events", len(state))
	}
}

func TestManagementRoomInitialStateWithEncryption(t *testing.T) {
	br := &WechatBridge{Config: &config.Config{}}
	br.Config.Bridge.Encryption.Allow = true
	br.Config.Bridge.Encryption.Default = true

	state := managementRoomInitialState(br)
	if len(state) != 1 {
		t.Fatalf("expected one initial state event, got %d", len(state))
	}
	if state[0].Type != event.StateEncryption {
		t.Fatalf("expected %s, got %s", event.StateEncryption, state[0].Type)
	}
	content, ok := state[0].Content.Parsed.(*event.EncryptionEventContent)
	if !ok {
		t.Fatalf("unexpected encryption content type %T", state[0].Content.Parsed)
	}
	if content.Algorithm != id.AlgorithmMegolmV1 {
		t.Fatalf("expected %s, got %s", id.AlgorithmMegolmV1, content.Algorithm)
	}
}
