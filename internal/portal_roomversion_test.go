package internal

import "testing"

func TestIsGroupID(t *testing.T) {
	if !isGroupID("12345678@chatroom") {
		t.Error("expected @chatroom ID to be a group")
	}
	if isGroupID("wxid_0qwcj7ny6v5t12") {
		t.Error("expected wxid to be a contact")
	}
}

func TestRoomVersionPrivilegesCreators(t *testing.T) {
	cases := map[string]bool{
		"":                    false,
		"1":                   false,
		"10":                  false,
		"11":                  false,
		"12":                  true,
		"13":                  true,
		"org.matrix.hydra.11": true,
		"org.matrix.msc1767":  false,
	}
	for version, want := range cases {
		if got := roomVersionPrivilegesCreators(version); got != want {
			t.Errorf("roomVersionPrivilegesCreators(%q) = %v, want %v", version, got, want)
		}
	}
}
