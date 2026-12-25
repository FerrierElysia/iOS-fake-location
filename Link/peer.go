// Local-only transport for an authorized device session.
// The WireGuard protocol and cryptography are handled by upstream wireguard-go.
package main

import (
	"bytes"
	"crypto/ecdh"
	"crypto/rand"
	"encoding/base64"
	"encoding/hex"
	"errors"
	"fmt"
	"golang.zx2c4.com/wireguard/conn"
	"golang.zx2c4.com/wireguard/device"
	"golang.zx2c4.com/wireguard/tun"
	"net"
	"net/netip"
	"os"
	"sync"
	"sync/atomic"
)

const localPort = 51838
const mtu = 1280

// Neither side can configure a non-loopback peer.
type endpoint struct{ netip.AddrPort }

func (e endpoint) ClearSrc()           {}
func (e endpoint) SrcToString() string { return "127.0.0.1" }
func (e endpoint) DstToString() string { return e.String() }
func (e endpoint) DstToBytes() []byte  { b, _ := e.MarshalBinary(); return b }
func (e endpoint) DstIP() netip.Addr   { return e.Addr() }
func (e endpoint) SrcIP() netip.Addr   { return netip.AddrFrom4([4]byte{127, 0, 0, 1}) }

type loopBind struct {
	mu     sync.Mutex
	socket *net.UDPConn
}

func (b *loopBind) Open(port uint16) ([]conn.ReceiveFunc, uint16, error) {
	b.mu.Lock()
	defer b.mu.Unlock()
	if b.socket != nil {
		return nil, 0, errors.New("already open")
	}
	s, err := net.ListenUDP("udp4", &net.UDPAddr{IP: net.IPv4(127, 0, 0, 1), Port: int(port)})
	if err != nil {
		return nil, 0, err
	}
	b.socket = s
	receive := func(pkts [][]byte, lens []int, eps []conn.Endpoint) (int, error) {
		for {
			n, addr, err := s.ReadFromUDPAddrPort(pkts[0])
			if err != nil {
				return 0, err
			}
			if addr.Addr().IsLoopback() {
				lens[0] = n
				eps[0] = endpoint{addr}
				return 1, nil
			}
		}
	}
	return []conn.ReceiveFunc{receive}, uint16(s.LocalAddr().(*net.UDPAddr).Port), nil
}
func (b *loopBind) Close() error {
	b.mu.Lock()
	defer b.mu.Unlock()
	if b.socket == nil {
		return nil
	}
	err := b.socket.Close()
	b.socket = nil
	return err
}
func (b *loopBind) SetMark(m uint32) error {
	if m != 0 {
		return errors.New("mark not supported")
	}
	return nil
}
func (b *loopBind) Send(packets [][]byte, ep conn.Endpoint) error {
	dst, ok := ep.(endpoint)
	if !ok || !dst.Addr().IsLoopback() {
		return os.ErrPermission
	}
	b.mu.Lock()
	s := b.socket
	b.mu.Unlock()
	if s == nil {
		return net.ErrClosed
	}
	for _, p := range packets {
		if _, e := s.WriteToUDPAddrPort(p, dst.AddrPort); e != nil {
			return e
		}
	}
	return nil
}
func (b *loopBind) ParseEndpoint(s string) (conn.Endpoint, error) {
	addr, err := netip.ParseAddrPort(s)
	if err != nil || !addr.Addr().Is4() || !addr.Addr().IsLoopback() {
		return nil, os.ErrPermission
	}
	return endpoint{addr}, nil
}
func (*loopBind) BatchSize() int { return 1 }

// Diagnostic flags exist only for a single connection attempt. No packet contents,
// ports, addresses or session keys are stored. The local peer supports two profiles.
var progress atomic.Uint32

const recording uint32 = 1 << 15

func beginStatus()         { progress.Store(recording) }
func finishStatus() uint32 { return progress.Swap(0) & 7 }
func markStatus(flags byte) {
	var bit uint32
	switch {
	case flags&4 != 0:
		bit = 4
	case flags&0x12 == 0x12:
		bit = 2
	case flags&2 != 0:
		bit = 1
	default:
		return
	}
	for prev := progress.Load(); prev&recording != 0; prev = progress.Load() {
		if progress.CompareAndSwap(prev, prev|bit) {
			break
		}
	}
}

// Only TCP between our two local interface options and the dedicated device /32.
type loopInterface struct {
	frames chan []byte
	events chan tun.Event
	done   chan struct{}
	once   sync.Once
}

func newLoop() *loopInterface {
	return &loopInterface{frames: make(chan []byte, 128), events: make(chan tun.Event), done: make(chan struct{})}
}
func (*loopInterface) File() *os.File             { return nil }
func (*loopInterface) MTU() (int, error)          { return mtu, nil }
func (*loopInterface) Name() (string, error)      { return "FakeLoc loopback", nil }
func (i *loopInterface) Events() <-chan tun.Event { return i.events }
func (*loopInterface) BatchSize() int             { return 1 }
func (i *loopInterface) Close() error {
	i.once.Do(func() { close(i.done); close(i.events) })
	return nil
}
func (i *loopInterface) Read(bufs [][]byte, lens []int, offset int) (int, error) {
	select {
	case <-i.done:
		return 0, os.ErrClosed
	case f := <-i.frames:
		lens[0] = copy(bufs[0][offset:], f)
		return 1, nil
	}
}
func reflectTCP(p []byte) []byte {
	if len(p) < 40 || len(p) > mtu || p[0] != 0x45 || p[9] != 6 || p[6]&0x3f != 0 || p[7] != 0 || int(p[2])<<8|int(p[3]) != len(p) {
		return nil
	}
	src := [4]byte(p[12:16])
	if (src != [4]byte{10, 7, 1, 1} && src != [4]byte{10, 7, 0, 2}) || [4]byte(p[16:20]) != [4]byte{10, 7, 0, 1} {
		return nil
	}
	f := append([]byte(nil), p...)
	// The address pair is unchanged as a sum for both IPv4 and TCP checksums.
	copy(f[12:16], p[16:20])
	copy(f[16:20], p[12:16])
	return f
}
func (i *loopInterface) Write(bufs [][]byte, offset int) (int, error) {
	for j, b := range bufs {
		if offset > len(b) {
			continue
		}
		f := reflectTCP(b[offset:])
		if f == nil {
			continue
		}
		select {
		case <-i.done:
			return j, os.ErrClosed
		case i.frames <- f:
			markStatus(f[33])
		default:
		}
	}
	return len(bufs), nil
}
func freshKeys() ([]byte, error) {
	a, e := ecdh.X25519().GenerateKey(rand.Reader)
	if e != nil {
		return nil, e
	}
	b, e := ecdh.X25519().GenerateKey(rand.Reader)
	if e != nil {
		return nil, e
	}
	return append(a.Bytes(), b.Bytes()...), nil
}
func privatePair(raw []byte) (*ecdh.PrivateKey, *ecdh.PrivateKey, error) {
	if len(raw) != 64 {
		return nil, nil, errors.New("invalid record")
	}
	a, e := ecdh.X25519().NewPrivateKey(raw[:32])
	if e != nil {
		return nil, nil, e
	}
	b, e := ecdh.X25519().NewPrivateKey(raw[32:])
	return a, b, e
}
func profile(raw []byte) (string, error) {
	a, b, e := privatePair(raw)
	if e != nil {
		return "", e
	}
	enc := base64.StdEncoding.EncodeToString
	return fmt.Sprintf("[Interface]\nPrivateKey = %s\nAddress = 10.7.0.2/30\nMTU = %d\n\n[Peer]\nPublicKey = %s\nAllowedIPs = 10.7.0.1/32\nEndpoint = 127.0.0.1:%d\nPersistentKeepalive = 5\n", enc(b.Bytes()), mtu, enc(a.PublicKey().Bytes()), localPort), nil
}

// Expose only a boolean from the official device status. Never log key material.
type linkStatus struct{ ready bool }

func (s *linkStatus) Write(b []byte) (int, error) {
	const tag = "last_handshake_time_sec="
	if p := bytes.Index(b, []byte(tag)); p >= 0 && p+len(tag) < len(b) {
		t := b[p+len(tag)]
		s.ready = t >= '1' && t <= '9'
	}
	return len(b), nil
}
func confirmed(d *device.Device) bool {
	var status linkStatus
	return d != nil && d.IpcGetOperation(&status) == nil && status.ready
}
func openDevice(i tun.Device, config string) (*device.Device, error) {
	d := device.NewDevice(i, &loopBind{}, device.NewLogger(device.LogLevelSilent, ""))
	if err := d.IpcSet(config); err != nil {
		d.Close()
		return nil, err
	}
	if err := d.Up(); err != nil {
		d.Close()
		return nil, err
	}
	return d, nil
}
func startPeer(raw []byte) (*device.Device, error) {
	a, b, e := privatePair(raw)
	if e != nil {
		return nil, e
	}
	enc := hex.EncodeToString
	cfg := fmt.Sprintf("private_key=%s\nlisten_port=%d\npublic_key=%s\nallowed_ip=10.7.1.1/32\nallowed_ip=10.7.0.2/32\n", enc(a.Bytes()), localPort, enc(b.PublicKey().Bytes()))
	return openDevice(newLoop(), cfg)
}
