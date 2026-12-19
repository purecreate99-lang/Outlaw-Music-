// Package style converts the web player's plain messages into the look of the
// music bot: small-caps text, "➲ / ‣ / »" bullets and blockquote cards.
package style

import (
	"strings"
	"unicode"
)

var smallCaps = map[rune]rune{
	'a': 'ᴀ', 'b': 'ʙ', 'c': 'ᴄ', 'd': 'ᴅ', 'e': 'ᴇ', 'f': 'ғ', 'g': 'ɢ',
	'h': 'ʜ', 'i': 'ɪ', 'j': 'ᴊ', 'k': 'ᴋ', 'l': 'ʟ', 'm': 'ᴍ', 'n': 'ɴ',
	'o': 'ᴏ', 'p': 'ᴘ', 'q': 'ǫ', 'r': 'ʀ', 's': 's', 't': 'ᴛ', 'u': 'ᴜ',
	'v': 'ᴠ', 'w': 'ᴡ', 'x': 'x', 'y': 'ʏ', 'z': 'ᴢ',
}

// SC turns the static words of a message into small caps. It never touches
// HTML tags, HTML entities, fmt verbs (%s, %d, %.1f ...), /commands, URLs or the
// content of <code>/<a> elements, so the result is still a valid format string
// and commands stay tappable.
func SC(s string) string {
	var b strings.Builder
	rs := []rune(s)
	protect := 0 // depth inside <code> / <a>
	for i := 0; i < len(rs); i++ {
		r := rs[i]
		switch {
		case r == '<':
			j := i
			for j < len(rs) && rs[j] != '>' {
				j++
			}
			if j >= len(rs) {
				b.WriteRune(r)
				continue
			}
			tag := strings.ToLower(string(rs[i+1 : j]))
			switch {
			case strings.HasPrefix(tag, "code"), strings.HasPrefix(tag, "a "), tag == "a", strings.HasPrefix(tag, "pre"):
				protect++
			case strings.HasPrefix(tag, "/code"), tag == "/a", strings.HasPrefix(tag, "/pre"):
				if protect > 0 {
					protect--
				}
			}
			b.WriteString(string(rs[i : j+1]))
			i = j
		case r == '&':
			j := i
			for j < len(rs) && rs[j] != ';' && j-i < 8 {
				j++
			}
			if j < len(rs) && rs[j] == ';' {
				b.WriteString(string(rs[i : j+1]))
				i = j
			} else {
				b.WriteRune(r)
			}
		case r == '%':
			j := i + 1
			for j < len(rs) && (rs[j] == '.' || rs[j] == '-' || rs[j] == '+' || rs[j] == '#' || rs[j] == ' ' || unicode.IsDigit(rs[j])) {
				j++
			}
			if j < len(rs) {
				j++ // the verb letter or a second '%'
			}
			b.WriteString(string(rs[i:j]))
			i = j - 1
		case r == '/' && protect == 0 && i+1 < len(rs) && unicode.IsLetter(rs[i+1]):
			j := i + 1
			for j < len(rs) && (unicode.IsLetter(rs[j]) || unicode.IsDigit(rs[j]) || rs[j] == '_' || rs[j] == '/' || rs[j] == '.' || rs[j] == ':') {
				j++
			}
			b.WriteString(string(rs[i:j]))
			i = j - 1
		case protect == 0 && r < 128 && unicode.IsLetter(r):
			lower := unicode.ToLower(r)
			if sc, ok := smallCaps[lower]; ok {
				// Keep the first letter of a word in a larger form like the bot does.
				if unicode.IsUpper(r) && (i == 0 || !unicode.IsLetter(rs[i-1])) {
					b.WriteRune(r)
				} else {
					b.WriteRune(sc)
				}
			} else {
				b.WriteRune(r)
			}
		default:
			b.WriteRune(r)
		}
	}
	return b.String()
}

// SCf is SC for strings that are used as fmt format strings (verbs are kept).
func SCf(format string) string { return SC(format) }
