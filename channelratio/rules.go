// SPDX-License-Identifier: MIT
// Package channelratio selects absolute rates by effective routing group and channel.
package channelratio

import (
	"encoding/json"
	"fmt"
	"io"
	"math"
	"os"
	"strconv"
	"strings"
	"sync/atomic"
	"unicode/utf8"
)

const Env = "NEW_API_CHANNEL_RATIOS"
const Option = "ChannelGroupRatio"

// Rules is immutable after parsing. The zero value leaves all host pricing intact.
type Rules struct {
	groups map[string]map[int]float64
}

func (r *Rules) Lookup(group string, channel int) (float64, bool) {
	if r == nil {
		return 0, false
	}
	rate, ok := r.groups[group][channel]
	return rate, ok
}

var current atomic.Pointer[Rules]

// Load runs after the host has loaded its environment, before accepting requests.
func Load() error {
	if err := Replace(DefaultJSON()); err != nil {
		return fmt.Errorf("%s: %w", Env, err)
	}
	return nil
}

// DefaultJSON seeds the settings page until an administrator saves the option.
func DefaultJSON() string {
	if raw := strings.TrimSpace(os.Getenv(Env)); raw != "" {
		return raw
	}
	return "{}"
}

// Replace publishes one validated snapshot to all subsequent lookups.
func Replace(raw string) error {
	rules, err := ParseOption(raw)
	if err != nil {
		return err
	}
	current.Store(&rules)
	return nil
}

// ParseOption rejects an empty database payload. An explicit {} disables all rules.
func ParseOption(raw string) (Rules, error) {
	if strings.TrimSpace(raw) == "" {
		return Rules{}, fmt.Errorf("expected JSON object, use {} to clear the overrides")
	}
	return Parse(raw)
}

func Lookup(group string, channel int) (float64, bool) {
	return current.Load().Lookup(group, channel)
}

// Parse uses tokens so duplicate keys cannot silently replace a price.
func Parse(raw string) (Rules, error) {
	if strings.TrimSpace(raw) == "" {
		return Rules{}, nil
	}
	if !utf8.ValidString(raw) {
		return Rules{}, fmt.Errorf("invalid UTF-8")
	}
	d := json.NewDecoder(strings.NewReader(raw))
	d.UseNumber()
	groups := make(map[string]map[int]float64)
	err := object(d, func(group string) error {
		if group == "" || strings.TrimSpace(group) != group {
			return fmt.Errorf("expected a nonempty group without surrounding whitespace")
		}
		if _, duplicate := groups[group]; duplicate {
			return fmt.Errorf("duplicate group %q", group)
		}
		channels := make(map[int]float64)
		groups[group] = channels
		return object(d, func(key string) error {
			id, err := strconv.Atoi(key)
			if err != nil || id <= 0 || strconv.Itoa(id) != key {
				return fmt.Errorf("group %q: invalid channel ID %q", group, key)
			}
			if _, duplicate := channels[id]; duplicate {
				return fmt.Errorf("group %q: duplicate channel %d", group, id)
			}
			token, err := d.Token()
			n, ok := token.(json.Number)
			if err != nil || !ok {
				return fmt.Errorf("group %q channel %d: expected a number", group, id)
			}
			rate, err := n.Float64()
			if err != nil || rate <= 0 || math.IsInf(rate, 0) || math.IsNaN(rate) {
				return fmt.Errorf("group %q channel %d: rate must be finite and positive", group, id)
			}
			channels[id] = rate
			return nil
		})
	})
	if err != nil {
		return Rules{}, err
	}
	if _, err := d.Token(); err != io.EOF {
		return Rules{}, fmt.Errorf("unexpected data after configuration")
	}
	return Rules{groups: groups}, nil
}

func object(d *json.Decoder, entry func(string) error) error {
	if t, err := d.Token(); err != nil || t != json.Delim('{') {
		return fmt.Errorf("expected JSON object at byte %d", d.InputOffset())
	}
	for d.More() {
		t, err := d.Token()
		key, ok := t.(string)
		if err != nil || !ok {
			return fmt.Errorf("expected JSON key at byte %d", d.InputOffset())
		}
		if err := entry(key); err != nil {
			return err
		}
	}
	if t, err := d.Token(); err != nil || t != json.Delim('}') {
		return fmt.Errorf("expected end of object at byte %d", d.InputOffset())
	}
	return nil
}
