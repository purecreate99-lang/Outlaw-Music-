/*
 * TgMusicBot - Telegram Music Bot
 * Copyright (c) 2025-2026 Ashok Shau
 *
 * Licensed under GNU GPL v3
 * See https://github.com/AshokShau/TgMusicBot
 */

package config

import (
	"errors"
	"fmt"
	"os"
	"slices"
	"strings"

	_ "github.com/joho/godotenv/autoload"
)

const (
	defaultDBName         = "OutlawWebPlayer"
	defaultAPIURL         = "https://api.onegrab.fun"
	defaultDownloadsDir   = "downloads_web"
	defaultSupportGroup   = "https://t.me/+mA58H71DNg0zNzhh"
	defaultSupportChannel = "https://t.me/YuniteCrew"
	defaultStartImage     = "https://carder.top/imagens/1796996256305-283690530.jpg"
	defaultMaxFileSize    = int64(500 * 1024 * 1024)
	defaultSongDuration   = int32(3600)
)

var (
	ApiId      = getEnvInt32("API_ID", 0)
	ApiHash    = os.Getenv("API_HASH")
	Token      = getEnvFirst("WEB_BOT_TOKEN", "TOKEN", "BOT_TOKEN")
	DlBotToken = os.Getenv("DL_BOT_TOKEN")

	MongoUri = getEnvFirst("MONGO_URI", "MONGO_DB_URI")
	DbName   = getEnv("WEB_DB_NAME", defaultDBName)

	ApiUrl = getEnv("API_URL", defaultAPIURL)
	ApiKey = os.Getenv("API_KEY")

	OwnerId  = getEnvInt64("OWNER_ID", 8791251843)
	LoggerId = getEnvInt64("LOGGER_ID", -1004454997629)

	Proxy             = os.Getenv("PROXY")
	MaxFileSize       = getEnvInt64("MAX_FILE_SIZE", defaultMaxFileSize)
	SongDurationLimit = getEnvInt32("SONG_DURATION_LIMIT", defaultSongDuration)
	DownloadsDir      = getEnv("WEB_DOWNLOADS_DIR", defaultDownloadsDir)

	SupportGroup     = getEnv("SUPPORT_CHAT", getEnv("SUPPORT_GROUP", defaultSupportGroup))
	SupportChannel   = getEnv("SUPPORT_CHANNEL", defaultSupportChannel)
	StartImg         = getEnv("START_IMG", defaultStartImage)
	PrivacyPolicyURL = getEnv("PRIVACY_POLICY_URL", "https://sync.onegrab.fun/privacy")

	Port = getEnv("WEB_PORT", getEnv("PORT", "6060"))

	DEVS        []int64
	CookiesPath []string
	cookiesUrl  = processCookieURLs(os.Getenv("COOKIES_URL"))
)

func LoadEnv() error {
	loadDevelopers()

	if OwnerId != 0 && !slices.Contains(DEVS, OwnerId) {
		DEVS = append(DEVS, OwnerId)
	}

	if err := validate(); err != nil {
		return fmt.Errorf("config is invalid: %w", err)
	}

	if err := os.MkdirAll(DownloadsDir, 0o755); err != nil {
		return errors.New("failed to create downloads directory")
	}

	if len(cookiesUrl) == 0 {
		return nil
	}

	if err := os.MkdirAll(cookiesDr, 0o750); err != nil {
		return errors.New("failed to create cookies directory")
	}

	go saveAllCookies(cookiesUrl)
	return nil
}

func validate() error {
	required := []struct {
		name  string
		valid bool
	}{
		{"API_ID", ApiId > 0},
		{"API_HASH", ApiHash != ""},
		{"TOKEN", Token != ""},
		{"MONGO_URI", MongoUri != ""},
		{"OWNER_ID", OwnerId > 0},
	}

	var missing []string

	for _, field := range required {
		if !field.valid {
			missing = append(missing, field.name)
		}
	}

	if len(missing) > 0 {
		return fmt.Errorf(
			"missing required configuration: %s",
			strings.Join(missing, ", "),
		)
	}

	if MaxFileSize <= 0 {
		return fmt.Errorf("MAX_FILE_SIZE must be greater than 0")
	}

	if SongDurationLimit <= 0 {
		return fmt.Errorf("SONG_DURATION_LIMIT must be greater than 0")
	}

	return nil
}
