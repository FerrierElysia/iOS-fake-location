package main

import (
	"encoding/hex"
	"fmt"
	"strings"
	"testing"
	"time"
)

type client struct {
	*loopInterface
	rx chan []byte
}

func (c *client) Write(pkts [][]byte, off int) (int, error) {
	for _, p := range pkts {
		c.rx <- append([]byte(nil), p[off:]...)
	}
	return len(pkts), nil
}
func TestRoundTrip(t *testing.T) {
	raw, e := freshKeys()
	if e != nil {
		t.Fatal(e)
	}
	conf, e := profile(raw)
	if e != nil || !strings.Contains(conf, "Address = 10.7.0.2/30") || !strings.Contains(conf, "PersistentKeepalive = 5") || !strings.Contains(conf, "AllowedIPs = 10.7.0.1/32\nEndpoint = 127.0.0.1:51838") || strings.Contains(conf, "0.0.0.0/0") {
		t.Fatal("profile")
	}
	d, e := startPeer(raw)
	if e != nil {
		t.Fatal(e)
	}
	defer d.Close()
	if confirmed(d) {
		t.Fatal("premature handshake")
	}
	a, b, _ := privatePair(raw)
	enc := hex.EncodeToString
	cfg := fmt.Sprintf("private_key=%s\npublic_key=%s\nendpoint=127.0.0.1:%d\nallowed_ip=10.7.0.1/32\npersistent_keepalive_interval=5\n", enc(b.Bytes()), enc(a.PublicKey().Bytes()), localPort)
	i := &client{newLoop(), make(chan []byte, 8)}
	f, e := openDevice(i, cfg)
	if e != nil {
		t.Fatal(e)
	}
	defer f.Close()
	// No location request or data packet sent yet. The client's first keepalive must initiate a handshake.
	deadline := time.Now().Add(8 * time.Second)
	for !confirmed(d) && time.Now().Before(deadline) {
		time.Sleep(20 * time.Millisecond)
	}
	if !confirmed(d) {
		t.Fatal("automatic handshake did not complete before first application data")
	}
	t.Log("authenticated WireGuard handshake before first TCP frame")
	frame := make([]byte, 40)
	frame[0] = 0x45
	frame[3] = 40
	frame[8] = 64
	frame[9] = 6
	copy(frame[12:], []byte{10, 7, 1, 1, 10, 7, 0, 1, 0x83, 0, 0xc0, 0})
	frame[32] = 0x50
	frame[33] = 2
	beginStatus()
	i.frames <- frame
	select {
	case pkt := <-i.rx:
		if len(pkt) != 40 || pkt[14] != 0 || pkt[18] != 1 || pkt[22] != 0xc0 {
			t.Fatal("unexpected response")
		}
	case <-time.After(9 * time.Second):
		t.Fatal("no roundtrip")
	}
	// The same app can complete the migration using Beta 4 and Beta 5 profiles.
	frame[14], frame[15] = 0, 2
	for _, fl := range []byte{2, 18, 4} {
		frame[33] = fl
		i.frames <- frame
		select {
		case pkt := <-i.rx:
			if [4]byte(pkt[12:16]) != [4]byte{10, 7, 0, 1} || [4]byte(pkt[16:20]) != [4]byte{10, 7, 0, 2} || pkt[33] != fl {
				t.Fatal("on-link roundtrip")
			}
		case <-time.After(2 * time.Second):
			t.Fatal("on-link timeout")
		}
	}
	if finishStatus() != 7 || finishStatus() != 0 {
		t.Fatal("per-attempt status")
	}
	frame[15] = 3
	if reflectTCP(frame) != nil {
		t.Fatal("other address in subnet")
	}
	frame[15] = 2
	frame[19] = 7
	if reflectTCP(frame) != nil {
		t.Fatal("external destination")
	}
	frame[19] = 1
	frame[9] = 17
	if reflectTCP(frame) != nil {
		t.Fatal("non TCP")
	}
	if _, e := (&loopBind{}).ParseEndpoint("192.168.0.2:51838"); e == nil {
		t.Fatal("external endpoint")
	}
}
