package wechat

import (
	"errors"
	"sync"

	"github.com/rs/zerolog"
)

type WechatClient struct {
	mxid string

	log zerolog.Logger

	processFunc func(*Event)
	requestFunc func(*WechatClient, *Request) (any, error)

	connKey     string
	connKeyLock sync.RWMutex
}

func newWechatClient(mxid string, f func(*WechatClient, *Request) (any, error), log zerolog.Logger) *WechatClient {
	return &WechatClient{
		mxid:        mxid,
		requestFunc: f,
		log:         log.With().Str("client", mxid).Logger(),
	}
}

func (wc *WechatClient) SetProcessFunc(f func(*Event)) {
	wc.processFunc = f
}

func (wc *WechatClient) Connect() error {
	_, err := wc.requestFunc(wc, &Request{
		Type: ReqConnect,
	})
	return err
}

func (wc *WechatClient) Disconnect() error {
	_, err := wc.requestFunc(wc, &Request{
		Type: ReqDisconnect,
	})
	return err
}

func (wc *WechatClient) LoginWithQRCode() ([]byte, error) {
	if data, err := wc.requestFunc(wc, &Request{
		Type: ReqLoginQR,
	}); err != nil {
		wc.log.Warn().Msgf("Failed to login with QR code: %v", err)
		return nil, err
	} else {
		return data.([]byte), nil
	}
}

func (wc *WechatClient) IsLoggedIn() bool {
	loggedIn, _ := wc.LoginStatus()
	return loggedIn
}

// LoginStatus distinguishes a confirmed logout from an unreachable agent.
func (wc *WechatClient) LoginStatus() (bool, error) {
	data, err := wc.requestFunc(wc, &Request{Type: ReqIsLogin})
	if err != nil {
		wc.log.Warn().Msgf("Failed to get login status: %v", err)
		return false, err
	}
	loggedIn, ok := data.(bool)
	if !ok {
		return false, errors.New("invalid WeChat login status")
	}
	return loggedIn, nil
}

func (wc *WechatClient) GetSelf() *UserInfo {
	if data, err := wc.requestFunc(wc, &Request{
		Type: ReqGetSelf,
	}); err != nil {
		wc.log.Warn().Msgf("Failed to get self info: %v", err)
		return nil
	} else {
		return data.(*UserInfo)
	}
}

func (wc *WechatClient) GetUserInfo(wxid string) *UserInfo {
	if data, err := wc.requestFunc(wc, &Request{
		Type: ReqGetUserInfo,
		Data: []string{wxid},
	}); err != nil {
		wc.log.Warn().Msgf("Failed to get user info: %v", err)
		return nil
	} else {
		return data.(*UserInfo)
	}
}

func (wc *WechatClient) GetGroupInfo(wxid string) *GroupInfo {
	if data, err := wc.requestFunc(wc, &Request{
		Type: ReqGetGroupInfo,
		Data: []string{wxid},
	}); err != nil {
		wc.log.Warn().Msgf("Failed to get group info: %v", err)
		return nil
	} else {
		return data.(*GroupInfo)
	}
}

func (wc *WechatClient) GetGroupMembers(wxid string) []string {
	if data, err := wc.requestFunc(wc, &Request{
		Type: ReqGetGroupMembers,
		Data: []string{wxid},
	}); err != nil {
		wc.log.Warn().Msgf("Failed to get group members: %v", err)
		return nil
	} else {
		return data.([]string)
	}
}

func (wc *WechatClient) GetGroupMemberNickname(group, wxid string) string {
	if data, err := wc.requestFunc(wc, &Request{
		Type: ReqGetGroupMemberNickname,
		Data: []string{group, wxid},
	}); err != nil {
		wc.log.Warn().Msgf("Failed to get group member nickname: %v", err)
		return ""
	} else {
		return data.(string)
	}
}

func (wc *WechatClient) GetFriendList() []*UserInfo {
	if data, err := wc.requestFunc(wc, &Request{
		Type: ReqGetFriendList,
	}); err != nil {
		wc.log.Warn().Msgf("Failed to get friend list: %v", err)
		return nil
	} else {
		return data.([]*UserInfo)
	}
}

func (wc *WechatClient) GetGroupList() []*GroupInfo {
	if data, err := wc.requestFunc(wc, &Request{
		Type: ReqGetGroupList,
	}); err != nil {
		wc.log.Warn().Msgf("Failed to get group list: %v", err)
		return nil
	} else {
		return data.([]*GroupInfo)
	}
}

func (wc *WechatClient) SendEvent(event *Event) (*Event, error) {
	if data, err := wc.requestFunc(wc, &Request{
		Type: ReqEvent,
		Data: event,
	}); err != nil {
		wc.log.Warn().Msgf("Failed to send event: %v", err)
		return nil, err
	} else {
		return data.(*Event), nil
	}
}

func (wc *WechatClient) getConnKey() string {
	wc.connKeyLock.RLock()
	defer wc.connKeyLock.RUnlock()

	return wc.connKey
}

func (wc *WechatClient) setConnKey(key string) {
	wc.connKeyLock.Lock()
	defer wc.connKeyLock.Unlock()

	wc.connKey = key
}
