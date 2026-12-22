package internal

import (
	"bytes"
	"context"
	"encoding/binary"
	"os/exec"
	"time"

	"maunium.net/go/mautrix/event"
)

func setVoiceMetadata(content *event.MessageEventContent, ogg []byte) {
	content.MSC3245Voice = &event.MSC3245Voice{}
	content.Info.MimeType = "audio/ogg"

	// Analyse before uploadMedia encrypts the attachment in place. Limit
	// decoding to five minutes plus one second to detect truncated analysis.
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	cmd := exec.CommandContext(ctx, "ffmpeg", "-v", "error", "-f", "ogg", "-i", "pipe:0",
		"-t", "301", "-vn", "-ac", "1", "-ar", "8000", "-f", "s16le", "pipe:1")
	cmd.Stdin = bytes.NewReader(ogg)
	pcm, err := cmd.Output()
	if err != nil || len(pcm) < 16 || len(pcm) > 300*16000 {
		// Still deliver the voice note if analysis is unavailable.
		return
	}
	content.Info.Duration = len(pcm) / 16
	content.MSC1767Audio = &event.MSC1767Audio{
		Duration: content.Info.Duration,
		Waveform: voiceWaveform(pcm),
	}
}

// Downsample signed 16-bit mono PCM to at most 100 peaks in the Matrix range.
func voiceWaveform(pcm []byte) []int {
	samples := len(pcm) / 2
	peaks := make([]int, min(samples, 100))
	for i := 0; i < samples; i++ {
		value := int(int16(binary.LittleEndian.Uint16(pcm[2*i:])))
		if value < 0 {
			value = -value
		}
		bin := i * len(peaks) / samples
		peaks[bin] = max(peaks[bin], value/32)
	}
	return peaks
}
