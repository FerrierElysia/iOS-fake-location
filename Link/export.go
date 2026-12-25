//go:build ios

package main

import "C"
import (
	"golang.zx2c4.com/wireguard/device"
	"sync"
	"unsafe"
)

var guard sync.Mutex
var peer *device.Device

//export FLNewKeys
func FLNewKeys(dst unsafe.Pointer) C.int {
	if dst == nil {
		return 0
	}
	keys, e := freshKeys()
	if e != nil {
		return 0
	}
	defer clear(keys)
	copy(unsafe.Slice((*byte)(dst), 64), keys)
	return 1
}

//export FLProfile
func FLProfile(src, dst unsafe.Pointer) C.int {
	if src == nil || dst == nil {
		return 0
	}
	s, e := profile(unsafe.Slice((*byte)(src), 64))
	if e != nil || len(s) > 512 {
		return 0
	}
	return C.int(copy(unsafe.Slice((*byte)(dst), 512), s))
}

//export FLStart
func FLStart(src unsafe.Pointer) C.int {
	guard.Lock()
	defer guard.Unlock()
	if src == nil {
		return 0
	}
	if peer != nil {
		return 1
	}
	d, e := startPeer(unsafe.Slice((*byte)(src), 64))
	if e != nil {
		return 0
	}
	peer = d
	return 1
}

//export FLBeginStatus
func FLBeginStatus() { beginStatus() }

//export FLFinishStatus
func FLFinishStatus() C.int { return C.int(finishStatus()) }

//export FLReady
func FLReady() C.int {
	if !guard.TryLock() {
		return 0
	}
	defer guard.Unlock()
	if confirmed(peer) {
		return 1
	}
	return 0
}

//export FLStop
func FLStop() {
	guard.Lock()
	defer guard.Unlock()
	if peer != nil {
		peer.Close()
		peer = nil
	}
}
func main() {}
