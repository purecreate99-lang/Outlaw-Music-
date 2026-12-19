package config

import (
	"log/slog"
	"os"
	"path/filepath"
)

// loadLocalCookies makes the music bot's own cookie files (./cookies/*.txt, or the
// file in COOKIES_FILE) usable by the web player's yt-dlp. They are copied, because
// the downloader deletes a cookie file once YouTube rejects it.
func loadLocalCookies() {
	var sources []string
	if p := os.Getenv("COOKIES_FILE"); p != "" {
		sources = append(sources, p)
	}
	if matches, err := filepath.Glob(filepath.Join("cookies", "*.txt")); err == nil {
		sources = append(sources, matches...)
	}
	if len(sources) == 0 {
		return
	}
	if err := os.MkdirAll(cookiesDr, 0o750); err != nil {
		slog.Warn("cannot create cookies directory", "error", err)
		return
	}
	for _, src := range sources {
		data, err := os.ReadFile(src)
		if err != nil || len(data) == 0 {
			continue
		}
		dst := filepath.Join(cookiesDr, "local_"+filepath.Base(src))
		if err := os.WriteFile(dst, data, 0o600); err != nil {
			slog.Warn("cannot copy cookie file", "error", err)
			continue
		}
		CookiesPath = append(CookiesPath, dst)
	}
	slog.Info("local cookies loaded", "files", len(CookiesPath))
}
