package internal

import (
	"encoding/json"
	"os/exec"
	"testing"

	"maunium.net/go/mautrix/event"
)

func TestVoiceWaveform(t *testing.T) {
	pcm := make([]byte, 400)
	pcm[3] = 0x80 // -32768 in the second sample of the first bin
	pcm[399] = 0x7f
	peaks := voiceWaveform(pcm)
	if len(peaks) != 100 || peaks[0] != 1024 || peaks[1] != 0 || peaks[99] != 1016 {
		t.Fatalf("unexpected peaks: %v", peaks)
	}
}

func TestVoiceMetadata(t *testing.T) {
	if _, err := exec.LookPath("ffmpeg"); err != nil {
		t.Skip("ffmpeg required to generate an Opus fixture")
	}
	ogg, err := exec.Command("ffmpeg", "-v", "error", "-f", "lavfi", "-i",
		"sine=frequency=440:duration=1", "-c:a", "libopus", "-f", "ogg", "pipe:1").Output()
	if err != nil {
		t.Fatal(err)
	}
	content := &event.MessageEventContent{MsgType: event.MsgAudio, Info: &event.FileInfo{}}
	setVoiceMetadata(content, ogg)
	data, err := json.Marshal(&event.Content{Parsed: content})
	if err != nil {
		t.Fatal(err)
	}
	var wire struct {
		Voice   *struct{}           `json:"org.matrix.msc3245.voice"`
		Audio   *event.MSC1767Audio `json:"org.matrix.msc1767.audio"`
		Info    event.FileInfo      `json:"info"`
		MsgType string              `json:"msgtype"`
	}
	if err = json.Unmarshal(data, &wire); err != nil {
		t.Fatal(err)
	}
	if wire.Voice == nil || wire.Audio == nil || wire.MsgType != "m.audio" ||
		wire.Info.MimeType != "audio/ogg" || wire.Info.Duration != wire.Audio.Duration ||
		wire.Audio.Duration < 990 || wire.Audio.Duration > 1010 ||
		len(wire.Audio.Waveform) != 100 || wire.Audio.Waveform[0] == 0 {
		t.Fatalf("unexpected voice event: %s", data)
	}
}

func TestVoiceAnalysisFailureKeepsMarker(t *testing.T) {
	t.Setenv("PATH", t.TempDir())
	content := &event.MessageEventContent{Info: &event.FileInfo{}}
	setVoiceMetadata(content, nil)
	if content.MSC3245Voice == nil || content.MSC1767Audio != nil {
		t.Fatal("expected a voice marker without fabricated audio metadata")
	}
}
