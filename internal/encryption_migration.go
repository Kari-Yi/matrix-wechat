package internal

import (
	"context"
	"fmt"

	"maunium.net/go/mautrix"
	"maunium.net/go/mautrix/appservice"
	"maunium.net/go/mautrix/event"
	"maunium.net/go/mautrix/id"
)

func (br *WechatBridge) MigrateExistingRoomsToEncryption() {
	br.ZLog.Info().Msg("Migrating existing WeChat rooms to encryption")
	migrated, alreadyEncrypted, failed := 0, 0, 0

	for _, portal := range br.GetAllPortals() {
		if portal == nil || portal.MXID == "" {
			continue
		}
		changed, err := br.encryptExistingPortal(portal)
		if err != nil {
			failed++
			portal.log.Error().Err(err).Msg("Failed to migrate portal to encryption")
		} else if changed {
			migrated++
		} else {
			alreadyEncrypted++
		}
	}

	for _, user := range br.GetAllUsers() {
		if user == nil || user.ManagementRoom == "" {
			continue
		}
		changed, err := br.ensureRoomEncrypted(br.Bot, user.ManagementRoom)
		if err != nil {
			failed++
			user.log.Error().Err(err).Msg("Failed to migrate management room to encryption")
		} else if changed {
			migrated++
		} else {
			alreadyEncrypted++
		}
	}

	br.ZLog.Info().Int("migrated", migrated).
		Int("already_encrypted", alreadyEncrypted).Int("failed", failed).
		Msg("Finished migrating existing WeChat rooms to encryption")
}

func (br *WechatBridge) encryptExistingPortal(portal *Portal) (bool, error) {
	portal.roomCreateLock.Lock()
	defer portal.roomCreateLock.Unlock()

	intent := portal.MainIntent()
	if portal.IsPrivateChat() {
		// Encrypted private portals need the bridge bot for crypto operations.
		_, inviteErr := intent.InviteUser(context.TODO(), portal.MXID,
			&mautrix.ReqInviteUser{UserID: br.Bot.UserID})
		joinErr := br.Bot.EnsureJoined(context.TODO(), portal.MXID)
		if joinErr != nil {
			return false, fmt.Errorf("failed to join bridge bot (invite: %v): %w", inviteErr, joinErr)
		}
		br.AS.StateStore.SetMembership(context.TODO(), portal.MXID, br.Bot.UserID, event.MembershipJoin)
	}

	changed, err := br.ensureRoomEncrypted(intent, portal.MXID)
	if err != nil {
		return false, err
	}
	if !portal.Encrypted {
		portal.Encrypted = true
		portal.Update(nil)
	}
	return changed, nil
}

func (br *WechatBridge) ensureRoomEncrypted(intent *appservice.IntentAPI, roomID id.RoomID) (bool, error) {
	var existing event.EncryptionEventContent
	if err := intent.StateEvent(context.TODO(), roomID, event.StateEncryption, "", &existing); err == nil {
		if existing.Algorithm != id.AlgorithmMegolmV1 {
			return false, fmt.Errorf("room uses unsupported encryption algorithm %q", existing.Algorithm)
		}
		return false, nil
	}

	_, err := intent.SendStateEvent(context.TODO(), roomID, event.StateEncryption, "",
		getEncryptionEventContent(br))
	if err != nil {
		return false, fmt.Errorf("failed to send encryption state: %w", err)
	}
	return true, nil
}
