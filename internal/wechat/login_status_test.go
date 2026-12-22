package wechat

import (
	"context"
	"errors"
	"testing"

	"github.com/rs/zerolog"
)

func TestLoginStatusDistinguishesTimeoutFromLogout(t *testing.T) {
	var failure error = context.DeadlineExceeded
	client := newWechatClient("test", func(_ *WechatClient, req *Request) (any, error) {
		if req.Type != ReqIsLogin {
			t.Fatalf("unexpected request: %v", req.Type)
		}
		return false, failure
	}, zerolog.Nop())
	if _, err := client.LoginStatus(); !errors.Is(err, context.DeadlineExceeded) {
		t.Fatalf("lost timeout: %v", err)
	}
	failure = nil
	if online, err := client.LoginStatus(); err != nil || online {
		t.Fatalf("expected confirmed logout, got %v, %v", online, err)
	}
}
