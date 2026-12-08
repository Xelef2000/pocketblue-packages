// Read-only paired D6 / stock Android evdev recorder. No grab, feature report,
// controller mode change, or injected input. Build with GOOS=linux GOARCH=arm64
// CGO_ENABLED=0. Captures are private and must never include password entry.
package main

import (
	"encoding/binary"
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"os/signal"
	"path/filepath"
	"runtime"
	"strings"
	"syscall"
	"time"
	"unsafe"
)

func must(err error) {
	if err != nil {
		panic(err)
	}
}
func ioctl(fd int, cmd uintptr, b []byte) error {
	_, _, e := syscall.Syscall(syscall.SYS_IOCTL, uintptr(fd), cmd, uintptr(unsafe.Pointer(&b[0])))
	runtime.KeepAlive(b)
	if e != 0 {
		return e
	}
	return nil
}
func mono() int64 {
	var ts syscall.Timespec
	_, _, e := syscall.Syscall(syscall.SYS_CLOCK_GETTIME, 1, uintptr(unsafe.Pointer(&ts)), 0)
	if e != 0 {
		panic(e)
	}
	return ts.Sec*1e9 + ts.Nsec
}
func main() {
	probe := flag.Bool("probe", false, "validate access/metadata only; do not read input reports")
	requireIdle := flag.Bool("require-idle", false, "refuse capture if any tracking slot is active at metadata snapshot")
	seconds := flag.Int("seconds", 60, "bounded duration (1..300)")
	output := flag.String("output", "", "new private JSONL file (required except probe)")
	flag.Parse()
	if runtime.GOARCH != "arm64" && runtime.GOARCH != "amd64" {
		panic("requires 64-bit Linux input_event ABI")
	}
	if *seconds < 1 || *seconds > 300 {
		panic("invalid duration")
	}
	var event string
	names, err := filepath.Glob("/dev/input/event*")
	must(err)
	for _, p := range names {
		fd, err := syscall.Open(p, syscall.O_RDONLY|syscall.O_NONBLOCK, 0)
		if err != nil {
			continue
		}
		b := make([]byte, 256)
		err = ioctl(fd, 0x81004506, b) // EVIOCGNAME; Android restricts sysfs names.
		syscall.Close(fd)
		if err != nil {
			continue
		}
		if strings.TrimRight(string(b), "\x00") == "surface_touchscreen" {
			if event != "" {
				panic("multiple stock touchscreens")
			}
			event = p
		}
	}
	if event == "" {
		panic("stock touchscreen not found")
	}
	b, err := os.ReadFile("/sys/class/hidraw/hidraw0/device/uevent")
	must(err)
	if !strings.Contains(string(b), "HID_ID=001C:0000045E:00000C1D") {
		panic("unexpected digitizer")
	}
	hid, err := syscall.Open("/dev/hidraw0", syscall.O_RDONLY|syscall.O_NONBLOCK, 0)
	must(err)
	defer syscall.Close(hid)
	ev, err := syscall.Open(event, syscall.O_RDONLY|syscall.O_NONBLOCK, 0)
	must(err)
	defer syscall.Close(ev)
	clock := []byte{1, 0, 0, 0} // EVIOCSCLOCKID: per-reader CLOCK_MONOTONIC
	must(ioctl(ev, 0x400445a0, clock))
	abs := map[string][]int32{}
	for _, code := range []int{0x2f, 0x30, 0x31, 0x34, 0x35, 0x36, 0x37, 0x39, 0x3a} {
		buf := make([]byte, 24)
		must(ioctl(ev, uintptr(0x80184540+code), buf))
		v := make([]int32, 6)
		for i := range v {
			v[i] = int32(binary.LittleEndian.Uint32(buf[i*4:]))
		}
		abs[fmt.Sprint(code)] = v
	}
	count := int(abs["47"][2]) + 1
	if count < 1 || count > 256 {
		panic("unexpected slot count")
	}
	slots := map[string][]int32{}
	for _, code := range []int{0x30, 0x31, 0x34, 0x35, 0x36, 0x39, 0x3a, 0x37} {
		buf := make([]byte, 4*(count+1))
		binary.LittleEndian.PutUint32(buf, uint32(code))
		must(ioctl(ev, uintptr(0x8000450a|len(buf)<<16), buf))
		v := make([]int32, count)
		for i := range v {
			v[i] = int32(binary.LittleEndian.Uint32(buf[4*(i+1):]))
		}
		slots[fmt.Sprint(code)] = v
	}
	if *requireIdle {
		for _, id := range slots["57"] {
			if id >= 0 {
				panic("active tracking slot: lift all fingers and move the pen away, then retry")
			}
		}
	}
	meta := map[string]any{"kind": "metadata", "version": 2, "require_idle": *requireIdle, "event": event, "hid": "/dev/hidraw0", "clock": "CLOCK_MONOTONIC", "mono_ns": mono(), "wall_utc": time.Now().UTC().Format(time.RFC3339Nano), "abs": abs, "slots": slots, "event_bytes": 24, "raw_drop_detection": "hidraw does not expose overruns; assess report sequence externally", "probe": *probe}
	if *probe {
		must(json.NewEncoder(os.Stdout).Encode(meta))
		return
	}
	if *output == "" {
		panic("--output required")
	}
	f, err := os.OpenFile(*output, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	must(err)
	defer f.Close()
	enc := json.NewEncoder(f)
	must(enc.Encode(meta))
	must(f.Sync())
	stop := make(chan os.Signal, 1)
	signal.Notify(stop, os.Interrupt, syscall.SIGTERM)
	defer signal.Stop(stop)
	fmt.Println("READY: recording raw HID and stock evdev; no passwords")
	deadline := time.Now().Add(time.Duration(*seconds) * time.Second)
	counts := map[string]int{"hid": 0, "event": 0, "syn_dropped": 0}
	reason := "duration"
	for time.Now().Before(deadline) {
		select {
		case <-stop:
			reason = "signal"
			goto finished
		default:
		}
		var set syscall.FdSet
		for _, fd := range []int{hid, ev} {
			if fd >= len(set.Bits)*64 {
				panic("fd too large")
			}
			set.Bits[fd/64] |= 1 << uint(fd%64)
		}
		max := hid
		if ev > max {
			max = ev
		}
		tv := syscall.Timeval{Usec: 100000}
		_, err := syscall.Select(max+1, &set, nil, nil, &tv)
		if err == syscall.EINTR {
			continue
		}
		must(err)
		for _, fd := range []int{hid, ev} {
			if set.Bits[fd/64]&(1<<uint(fd%64)) == 0 {
				continue
			}
			buf := make([]byte, 65536)
			if fd == ev {
				buf = buf[:24*128]
			}
			n, err := syscall.Read(fd, buf)
			stamp := mono()
			if err == syscall.EAGAIN {
				continue
			}
			must(err)
			if n == 0 {
				panic("device EOF")
			}
			buf = buf[:n]
			if fd == hid {
				counts["hid"]++
				must(enc.Encode(map[string]any{"kind": "hid", "read_mono_ns": stamp, "seq": counts["hid"], "bytes": buf}))
			} else {
				if n%24 != 0 {
					panic("partial input_event")
				}
				for off := 0; off < n; off += 24 {
					r := buf[off : off+24]
					typ := binary.LittleEndian.Uint16(r[16:])
					code := binary.LittleEndian.Uint16(r[18:])
					if typ == 0 && code == 3 {
						counts["syn_dropped"]++
					}
					counts["event"]++
					must(enc.Encode(map[string]any{"kind": "event", "read_mono_ns": stamp, "kernel_mono_ns": int64(binary.LittleEndian.Uint64(r))*1e9 + int64(binary.LittleEndian.Uint64(r[8:]))*1000, "type": typ, "code": code, "value": int32(binary.LittleEndian.Uint32(r[20:]))}))
				}
			}
		}
	}
finished:
	must(enc.Encode(map[string]any{"kind": "end", "mono_ns": mono(), "counts": counts, "reason": reason}))
	must(f.Sync())
	fmt.Println("DONE", counts)
}
