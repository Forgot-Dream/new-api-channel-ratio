// SPDX-License-Identifier: MIT
package channelratio

import "testing"

func TestExactLookup(t *testing.T) {
	r, err := Parse(`{"default":{"101":0.13,"202":0.16},"测试":{"101":0.5}}`)
	if err != nil {
		t.Fatal(err)
	}
	for _, tc := range []struct {
		group string
		id    int
		want  float64
	}{
		{"default", 101, .13}, {"default", 202, .16}, {"测试", 101, .5},
		{"Default", 101, 0}, {"测试", 202, 0}, {"", 202, 0}, {"default", 0, 0},
	} {
		rate, ok := r.Lookup(tc.group, tc.id)
		if rate != tc.want || ok != (tc.want > 0) {
			t.Errorf("%s/%d: got %v, %v", tc.group, tc.id, rate, ok)
		}
	}
}

func TestDecode(t *testing.T) {
	for _, input := range []string{"", "  ", "{}", `{"g":{}}`} {
		if _, err := Parse(input); err != nil {
			t.Error(err)
		}
	}
	for _, input := range []string{
		"null", "{", "[]", "{} {}", "\xff", `{"g":{"1":1}} x`, `{"g":{},"g":{}}`,
		`{"":{}}`, `{" g":{}}`, `{"g":null}`, `{"g":[]}`, `{"g":{"1":1,"1":2}}`,
		`{"g":{"01":1}}`, `{"g":{"0":1}}`, `{"g":{"*":1}}`, `{"g":{"-2":1}}`,
		`{"g":{"1":0}}`, `{"g":{"1":-1}}`, `{"g":{"1":null}}`, `{"g":{"1":"0.2"}}`,
		`{"g":{"1":1e400}}`, `{"g":{"1":1e-500}}`, `{"g":{"1":true}}`, `{"g":{"1":1}`,
	} {
		if _, err := Parse(input); err == nil {
			t.Errorf("unexpectedly accepted %q", input)
		}
	}
}

func TestLoadRejectsPartialConfiguration(t *testing.T) {
	t.Setenv(Env, `{"a":{"3":2}}`)
	if err := Load(); err != nil {
		t.Fatal(err)
	}
	t.Setenv(Env, `{"a":{"3":0.5},"b":{"1":null}}`)
	if Load() == nil {
		t.Fatal("invalid configuration accepted")
	}
	if v, ok := Lookup("a", 3); !ok || v != 2 {
		t.Fatal("changed despite parse failure")
	}
	t.Setenv(Env, "")
	if err := Load(); err != nil {
		t.Fatal(err)
	}
	if _, ok := Lookup("a", 3); ok {
		t.Fatal("unexpected override after reset")
	}
}
