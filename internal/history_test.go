package internal

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"github.com/duo/matrix-wechat/internal/database"
	"github.com/duo/matrix-wechat/internal/types"
	"github.com/duo/matrix-wechat/internal/wechat"
	"github.com/gorilla/websocket"
	"github.com/rs/zerolog"
)

func TestHistoryConfirmation(t *testing.T) {
	svc := wechat.NewWechatService("", "test", zerolog.Nop())
	events := make(chan *wechat.Event, 2)
	svc.NewClient("@test:example.org").SetProcessFunc(func(e *wechat.Event) { events <- e })
	server := httptest.NewServer(svc)
	defer server.Close()
	conn, _, err := websocket.DefaultDialer.Dial("ws"+strings.TrimPrefix(server.URL, "http"),
		http.Header{"Authorization": {"Basic test"}})
	if err != nil {
		t.Fatal(err)
	}
	defer conn.Close()
	for _, n := range []int64{0, 42, 43} {
		payload := &wechat.Event{ID: "123", From: wechat.User{ID: "peer"}, Type: wechat.EventText}
		if n == 43 {
			payload.Type = wechat.EventPhoto
			payload.Data = []*wechat.BlobData{{Name: "photo", Binary: []byte("test")}}
		}
		req := wechat.Message{ID: n, MXID: "@test:example.org", Type: wechat.MsgRequest,
			Data: &wechat.Request{Type: wechat.ReqEvent, Data: payload}}
		if err := conn.WriteJSON(req); err != nil {
			t.Fatal(err)
		}
		var e *wechat.Event
		select {
		case e = <-events:
		case <-time.After(3 * time.Second):
			t.Fatal("event missing")
		}
		if (e.Confirm == nil) != (n == 0) {
			t.Fatal("only history requests should have a callback")
		}
		if n == 0 {
			continue
		}
		stored := database.Message{MsgID: e.ID, MXID: "$event", Sent: true,
			Type: database.MsgNormal, Sender: types.NewUserUID("peer")}
		confirmHistory(e, &stored)
		conn.SetReadDeadline(time.Now().Add(3 * time.Second))
		var reply wechat.Message
		if err := conn.ReadJSON(&reply); err != nil {
			t.Fatal(err)
		}
		if reply.ID != n || reply.MXID != req.MXID || reply.Type != wechat.MsgResponse ||
			reply.Data.(*wechat.Response).Data.(*wechat.Event).ID != e.ID ||
			reply.Data.(*wechat.Response).Data.(*wechat.Event).Data != nil {
			t.Fatalf("unexpected receipt: %+v", reply)
		}
	}
}

func TestHistoryRejectsUnconfirmedMappings(t *testing.T) {
	e := &wechat.Event{ID: "123", From: wechat.User{ID: "peer"},
		Confirm: func() { t.Error("unexpected receipt") }}
	confirmHistory(e, nil)
	for _, change := range []func(*database.Message){
		func(m *database.Message) { m.MXID = "" },
		func(m *database.Message) { m.Sent = false },
		func(m *database.Message) { m.Error = database.MsgErrDecryptionFailed },
		func(m *database.Message) { m.Type = database.MsgFake },
		func(m *database.Message) { m.MsgID = "other" },
		func(m *database.Message) { m.Sender = types.NewUserUID("other") },
	} {
		m := database.Message{MsgID: e.ID, MXID: "$event", Sent: true,
			Type: database.MsgNormal, Sender: types.NewUserUID("peer")}
		change(&m)
		confirmHistory(e, &m)
	}
}
