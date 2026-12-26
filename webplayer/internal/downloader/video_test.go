package downloader

import (
	"ashokshau/tg-web/internal/config"
	"ashokshau/tg-web/internal/utils"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
)

func TestVideoSourceValidation(t *testing.T) {
	const id = "dQw4w9WgXcQ"
	for _, raw := range []string{"https://www.youtube.com/watch?v=" + id, "https://youtu.be/" + id, "https://music.youtube.com/watch?v=" + id, "https://www.youtube.com/shorts/" + id, "https://www.youtube.com/live/" + id} {
		if err := ValidateVideoSource(utils.YouTube, raw, id); err != nil {
			t.Errorf("%s: %v", raw, err)
		}
	}
	for _, tc := range []struct{ platform, url, id string }{
		{utils.Spotify, "https://open.spotify.com/track/abc", id},
		{utils.DirectLink, "https://example.com/video.mp4", id},
		{utils.YouTube, "https://youtube.com.evil/watch?v=" + id, id},
		{utils.YouTube, "https://youtube.com@evil.test/watch?v=" + id, id},
		{utils.YouTube, "https://youtube.com:444/watch?v=" + id, id},
		{utils.YouTube, "file:///etc/passwd", id},
		{utils.YouTube, "https://www.youtube.com/watch?v=aaaaaaaaaaa", id},
		{utils.YouTube, "https://www.youtube.com/playlist?list=abc", id},
		{utils.YouTube, "https://www.youtube.com/watch?v=" + id, "../invalid"},
	} {
		if err := ValidateVideoSource(tc.platform, tc.url, tc.id); err == nil {
			t.Errorf("accepted unsupported source: %+v", tc)
		}
	}
}

func TestVideoDownloadRejectsUnsupportedBeforeNetwork(t *testing.T) {
	track := &utils.PlayerCache{TrackID: "source", URL: "https://example.com/video.mp4", Platform: utils.DirectLink, IsVideo: true}
	if path, err := DlCachedTrack(track, nil, nil); err == nil || path != "" || !strings.Contains(err.Error(), "Video") {
		t.Fatalf("path=%q err=%v", path, err)
	}
}

func TestValidateRealVideoArtifact(t *testing.T) {
	for _, name := range []string{"ffmpeg", "ffprobe"} {
		if _, err := exec.LookPath(name); err != nil {
			t.Skipf("%s required: %v", name, err)
		}
	}
	dir := t.TempDir()
	video, audio := filepath.Join(dir, "video.mp4"), filepath.Join(dir, "audio.m4a")
	for _, tc := range []struct {
		path string
		args []string
	}{
		{video, []string{"-f", "lavfi", "-i", "color=c=black:s=64x64:r=10", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", "0.3", "-c:v", "libx264", "-threads", "1", "-pix_fmt", "yuv420p", "-c:a", "aac", "-movflags", "+faststart"}},
		{audio, []string{"-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", "0.3", "-c:a", "aac"}},
	} {
		args := append([]string{"-v", "error", "-y"}, tc.args...)
		args = append(args, tc.path)
		if out, err := exec.Command("ffmpeg", args...).CombinedOutput(); err != nil {
			t.Fatalf("ffmpeg: %v: %s", err, out)
		}
	}
	if err := ValidateVideoFile(video); err != nil {
		t.Fatalf("real video rejected: %v", err)
	}
	if err := ValidateVideoFile(audio); err == nil {
		t.Fatal("audio-only MP4 accepted as video")
	}
	empty := filepath.Join(dir, "empty.mp4")
	if err := os.WriteFile(empty, nil, 0600); err != nil {
		t.Fatal(err)
	}
	for _, path := range []string{"", empty, "https://example.com/file.mp4"} {
		if err := ValidateVideoFile(path); err == nil {
			t.Errorf("invalid artifact accepted: %q", path)
		}
	}
}

func TestYtdlpVideoFormatAndCacheNamespace(t *testing.T) {
	yt := newYouTubeData("https://m.youtube.com/watch?v=dQw4w9WgXcQ")
	if !yt.isValid() {
		t.Fatal("validated mobile YouTube source unsupported by downloader")
	}
	audio, _ := yt.buildYtdlpParams("dQw4w9WgXcQ", false)
	video, _ := yt.buildYtdlpParams("dQw4w9WgXcQ", true)
	value := func(args []string, flag string) string {
		for i, arg := range args {
			if arg == flag && i+1 < len(args) {
				return args[i+1]
			}
		}
		return ""
	}
	if !strings.Contains(value(audio, "-o"), "-audio.") || !strings.Contains(value(video, "-o"), "-video.") || value(audio, "-o") == value(video, "-o") {
		t.Fatalf("cache/intermediate output collision: %v %v", audio, video)
	}
	format := value(video, "-f")
	for _, part := range []string{"bestvideo[vcodec^=avc1]", "vcodec^=avc1", "height<=480", "bestaudio[ext=m4a]", "acodec!=none"} {
		if !strings.Contains(format, part) {
			t.Errorf("video selector missing %q: %s", part, format)
		}
	}
	if value(video, "--merge-output-format") != "mp4" {
		t.Fatal("video not merged as MP4")
	}
	if !strings.Contains(strings.Join(video, " "), "--no-playlist") {
		t.Fatal("single video download can expand playlist")
	}
	if _, err := NewDlWrapper("https://www.youtube.com/watch?v=dQw4w9WgXcQ").DownloadTrack(nil, true); err == nil {
		t.Fatal("nil track metadata accepted")
	}
}

func TestPrepareWebVideoConvertsToFaststartH264(t *testing.T) {
	for _, name := range []string{"ffmpeg", "ffprobe"} {
		if _, err := exec.LookPath(name); err != nil {
			t.Skipf("%s required: %v", name, err)
		}
	}
	dir := t.TempDir()
	previous := config.DownloadsDir
	config.DownloadsDir = filepath.Join(dir, "downloads")
	defer func() { config.DownloadsDir = previous }()

	// MPEG-4 Part 2 + Vorbis in Matroska is not playable in browsers/Telegram WebViews.
	source := filepath.Join(dir, "source.mkv")
	args := []string{"-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=160x120:r=10", "-f", "lavfi", "-i", "sine=frequency=440",
		"-t", "0.5", "-c:v", "mpeg4", "-c:a", "libvorbis", source}
	if out, err := exec.Command("ffmpeg", args...).CombinedOutput(); err != nil {
		t.Skipf("ffmpeg cannot build test media: %v: %s", err, out)
	}
	prepared, err := PrepareWebVideo(source)
	if err != nil {
		t.Fatalf("prepare: %v", err)
	}
	if !strings.HasSuffix(prepared, ".web.mp4") {
		t.Fatalf("unexpected output %q", prepared)
	}
	streams, err := probeStreams(prepared)
	if err != nil {
		t.Fatal(err)
	}
	var video, audio string
	for _, st := range streams {
		if st.CodecType == "video" {
			video = st.CodecName + "/" + st.PixFmt
		} else if st.CodecType == "audio" {
			audio = st.CodecName
		}
	}
	if video != "h264/yuv420p" || audio != "aac" {
		t.Fatalf("not web safe: video=%q audio=%q", video, audio)
	}
	head, err := os.ReadFile(prepared)
	if err != nil {
		t.Fatal(err)
	}
	if len(head) > 8192 {
		head = head[:8192]
	}
	moov, mdat := strings.Index(string(head), "moov"), strings.Index(string(head), "mdat")
	if moov < 0 || (mdat >= 0 && moov > mdat) {
		t.Fatal("MP4 index is not at the front (faststart missing)")
	}
	if again, err := PrepareWebVideo(prepared); err != nil || again != prepared {
		t.Fatalf("preparing an already prepared file must be a no-op: %q %v", again, err)
	}
}
