package downloader

import (
	"ashokshau/tg-web/internal/config"
	"ashokshau/tg-web/internal/utils"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/url"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"strings"
	"time"
)

const UnsupportedVideoSource = "Video playback supports YouTube links/searches and Telegram video or video-note replies only. Audio-only platforms are not supported for video."

var videoIDPattern = regexp.MustCompile(`^[A-Za-z0-9_-]{11}$`)

// IsYouTubeURL checks the parsed authority, not a substring or a client-supplied platform.
func IsYouTubeURL(raw string) bool {
	u, err := url.Parse(raw)
	if err != nil || (u.Scheme != "https" && u.Scheme != "http") || u.User != nil || u.Port() != "" {
		return false
	}
	switch strings.ToLower(u.Hostname()) {
	case "youtube.com", "www.youtube.com", "music.youtube.com", "m.youtube.com", "youtu.be", "www.youtu.be":
		return true
	}
	return false
}

// ValidateVideoSource is used before queueing and again at the download boundary.
// Telegram files are accepted only by the trusted native-message command path.
func ValidateVideoSource(platform, rawURL, id string) error {
	if platform != utils.YouTube || !videoIDPattern.MatchString(id) || !IsYouTubeURL(rawURL) {
		return errors.New(UnsupportedVideoSource)
	}
	u, _ := url.Parse(rawURL)
	var sourceID string
	if strings.EqualFold(u.Hostname(), "youtu.be") || strings.EqualFold(u.Hostname(), "www.youtu.be") {
		sourceID = strings.TrimPrefix(u.Path, "/")
	} else if u.Path == "/watch" {
		sourceID = u.Query().Get("v")
	} else {
		parts := strings.Split(strings.Trim(u.Path, "/"), "/")
		if len(parts) == 2 && (parts[0] == "shorts" || parts[0] == "embed" || parts[0] == "live") {
			sourceID = parts[1]
		}
	}
	if sourceID != id {
		return errors.New("Video source URL does not match the requested YouTube video ID.")
	}
	return nil
}

// ValidateVideoFile rejects audio-only/empty downloader results instead of advertising
// them as playable video. Probe only local files; never let ffprobe fetch URLs.
func ValidateVideoFile(path string) error {
	if path == "" || strings.Contains(path, "://") {
		return errors.New("video download did not produce a local media file")
	}
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	out, err := exec.CommandContext(ctx, "ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe", "-select_streams", "v:0", "-show_entries", "stream=codec_type", "-of", "csv=p=0", path).Output()
	if err != nil {
		return fmt.Errorf("verify downloaded video: %w", err)
	}
	if strings.TrimSpace(string(out)) != "video" {
		return errors.New("downloaded media has no video stream")
	}
	return nil
}

type probedStream struct {
	CodecType string `json:"codec_type"`
	CodecName string `json:"codec_name"`
	PixFmt    string `json:"pix_fmt"`
}

// probeStreams reads the stream layout of a local file only.
func probeStreams(path string) ([]probedStream, error) {
	ctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
	defer cancel()
	out, err := exec.CommandContext(ctx, "ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe",
		"-show_entries", "stream=codec_type,codec_name,pix_fmt", "-of", "json", path).Output()
	if err != nil {
		return nil, fmt.Errorf("probe media: %w", err)
	}
	var parsed struct {
		Streams []probedStream `json:"streams"`
	}
	if err := json.Unmarshal(out, &parsed); err != nil {
		return nil, fmt.Errorf("probe media: %w", err)
	}
	return parsed.Streams, nil
}

// PrepareWebVideo turns a downloaded video into something every browser and
// Telegram WebView can stream: H.264 + AAC in an MP4 whose index (moov atom) is at
// the front so playback can start and seek over HTTP range requests. Files that are
// already H.264/AAC are only re-wrapped (fast); VP9/AV1/HEVC/MKV/WebM are converted.
// The result is written into the downloads directory, never next to the source file.
func PrepareWebVideo(path string) (string, error) {
	if err := ValidateVideoFile(path); err != nil {
		return "", err
	}
	if strings.HasSuffix(strings.ToLower(path), ".web.mp4") {
		return path, nil
	}
	streams, err := probeStreams(path)
	if err != nil {
		return "", err
	}
	var vcodec, pixFmt, acodec string
	for _, st := range streams {
		switch {
		case st.CodecType == "video" && vcodec == "":
			vcodec, pixFmt = st.CodecName, st.PixFmt
		case st.CodecType == "audio" && acodec == "":
			acodec = st.CodecName
		}
	}
	videoOK := vcodec == "h264" && pixFmt == "yuv420p"
	audioOK := acodec == "" || acodec == "aac"

	if err := os.MkdirAll(config.DownloadsDir, 0o755); err != nil {
		return "", fmt.Errorf("prepare video: %w", err)
	}
	base := strings.TrimSuffix(filepath.Base(path), filepath.Ext(path))
	final := filepath.Join(config.DownloadsDir, base+".web.mp4")
	partial := filepath.Join(config.DownloadsDir, base+".web.partial")

	args := []string{"-v", "error", "-y", "-i", path, "-map", "0:v:0", "-map", "0:a:0?", "-sn", "-dn"}
	if videoOK {
		args = append(args, "-c:v", "copy")
	} else {
		args = append(args, "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
			"-vf", "scale='trunc(min(1280,iw)/2)*2':-2")
	}
	if audioOK {
		args = append(args, "-c:a", "copy")
	} else {
		args = append(args, "-c:a", "aac", "-b:a", "128k")
	}
	args = append(args, "-movflags", "+faststart", "-f", "mp4", partial)

	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Minute)
	defer cancel()
	if out, err := exec.CommandContext(ctx, "ffmpeg", args...).CombinedOutput(); err != nil {
		_ = os.Remove(partial)
		return "", fmt.Errorf("convert video for web playback: %w: %s", err, strings.TrimSpace(string(out)))
	}
	if err := os.Rename(partial, final); err != nil {
		_ = os.Remove(partial)
		return "", fmt.Errorf("finish video conversion: %w", err)
	}
	if err := ValidateVideoFile(final); err != nil {
		_ = os.Remove(final)
		return "", err
	}
	// The original is only a download intermediate when it lives in our downloads folder.
	// Telegram-downloaded files belong to TDLib's own cache and must stay untouched.
	if absSrc, e1 := filepath.Abs(path); e1 == nil {
		if absDir, e2 := filepath.Abs(config.DownloadsDir); e2 == nil && filepath.Dir(absSrc) == absDir && absSrc != final {
			_ = os.Remove(path)
		}
	}
	return final, nil
}
