package downloader

import (
	"ashokshau/tg-web/internal/config"
	"context"
	"errors"
	"fmt"
	"io"
	"log/slog"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"time"
)

const (
	shrutiDefaultURL = "https://api.shrutibots.in"
	shrutiTimeout    = 4 * time.Minute
)

// The API may take a while to prepare a video before it answers.
var shrutiClient = &http.Client{Transport: func() *http.Transport {
	t := http.DefaultTransport.(*http.Transport).Clone()
	t.ResponseHeaderTimeout = 60 * time.Second
	return t
}()}

type shrutiEndpoint struct{ url, key string }

// shrutiEndpoints reads the same variables the music bot uses.
func shrutiEndpoints() []shrutiEndpoint {
	split := func(s string) (out []string) {
		for _, v := range strings.Split(s, ",") {
			if v = strings.TrimSpace(v); v != "" {
				out = append(out, v)
			}
		}
		return out
	}
	urls, keys := split(os.Getenv("SHRUTI_API_URLS")), split(os.Getenv("SHRUTI_API_KEYS"))
	var list []shrutiEndpoint
	for i, u := range urls {
		if len(keys) > 0 {
			list = append(list, shrutiEndpoint{u, keys[min(i, len(keys)-1)]})
		}
	}
	if key := strings.TrimSpace(os.Getenv("SHRUTI_API_KEY")); len(list) == 0 && key != "" {
		u := strings.TrimSpace(os.Getenv("SHRUTI_API_URL"))
		if u == "" {
			u = shrutiDefaultURL
		}
		list = append(list, shrutiEndpoint{u, key})
	}
	return list
}

// downloadShrutiVideo tries each configured Shruti API until one returns a real video.
func downloadShrutiVideo(videoID string) (string, error) {
	endpoints := shrutiEndpoints()
	if len(endpoints) == 0 {
		return "", errors.New("SHRUTI_API_KEY is not configured")
	}
	target := filepath.Join(config.DownloadsDir, videoID+"-video.mp4")
	var last error
	for i, e := range endpoints {
		if last = fetchShruti(e, videoID, target); last == nil {
			return target, nil
		}
		slog.Warn("Shruti video download failed", "api", i+1, "video_id", videoID, "error", last)
	}
	return "", last
}

func fetchShruti(e shrutiEndpoint, videoID, target string) error {
	ctx, cancel := context.WithTimeout(context.Background(), shrutiTimeout)
	defer cancel()

	query := url.Values{"url": {videoID}, "type": {"video"}, "api_key": {e.key}}
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, strings.TrimRight(e.url, "/")+"/download?"+query.Encode(), nil)
	if err != nil {
		return errors.New("invalid Shruti API URL")
	}
	resp, err := shrutiClient.Do(req)
	if err != nil {
		// url.Error contains the full URL with the key, so keep only the cause.
		var urlErr *url.Error
		if errors.As(err, &urlErr) {
			return urlErr.Err
		}
		return errors.New("request failed")
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return fmt.Errorf("unexpected status: %s", resp.Status)
	}

	tmp, err := os.CreateTemp(filepath.Dir(target), videoID+"-*.part")
	if err != nil {
		return err
	}
	defer os.Remove(tmp.Name()) // no-op after a successful rename

	written, err := io.Copy(tmp, io.LimitReader(resp.Body, config.MaxFileSize+1))
	if closeErr := tmp.Close(); err == nil {
		err = closeErr
	}
	switch {
	case err != nil:
		return err
	case written > config.MaxFileSize:
		return errors.New("video is larger than MAX_FILE_SIZE")
	}
	if err := ValidateVideoFile(tmp.Name()); err != nil {
		return err
	}
	return os.Rename(tmp.Name(), target)
}
