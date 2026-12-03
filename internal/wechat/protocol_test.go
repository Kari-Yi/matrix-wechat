package wechat

import (
	"encoding/json"
	"fmt"
	"testing"

	"maunium.net/go/mautrix/event"
)

func TestMatrixStickerKeepsNativeEventType(t *testing.T) {
	if got := ToEventTypeForMatrix(event.EventSticker, event.MsgImage); got != EventSticker {
		t.Fatalf("expected native sticker event, got %s", got)
	}
	if got := ToEventTypeForMatrix(event.EventMessage, event.MsgImage); got != EventPhoto {
		t.Fatalf("expected regular photo event, got %s", got)
	}
}

func TestMediaAcknowledgementWithoutPayload(t *testing.T) {
	for _, eventType := range []EventType{EventPhoto, EventSticker, EventAudio, EventVideo, EventFile, EventLocation, EventApp} {
		t.Run(fmt.Sprint(eventType), func(t *testing.T) {
			wire := fmt.Sprintf(`{"id":7,"mxid":"@test:example.org","type":1,"data":{"type":0,"data":{"id":"sent","timestamp":1,"from":{"id":""},"chat":{"id":"peer","type":0},"type":%d}}}`, eventType)
			var message Message
			if err := json.Unmarshal([]byte(wire), &message); err != nil {
				t.Fatal(err)
			}
			event := message.Data.(*Response).Data.(*Event)
			if event.ID != "sent" || event.Type != eventType || event.Data != nil {
				t.Fatalf("unexpected acknowledgement: %#v", event)
			}
		})
	}
}

func TestPhotoPayloadStillDecoded(t *testing.T) {
	var event Event
	if err := json.Unmarshal([]byte(`{"type":1,"data":[{"name":"test","binary":"aGk="}]}`), &event); err != nil {
		t.Fatal(err)
	}
	photos := event.Data.([]*BlobData)
	if len(photos) != 1 || string(photos[0].Binary) != "hi" {
		t.Fatalf("unexpected photos: %#v", photos)
	}
	if err := json.Unmarshal([]byte(`{"type":1,"data":"invalid"}`), &event); err == nil {
		t.Fatal("invalid photo payload was accepted")
	}
}
