// Staged, no-drawing input teardown diagnostic. No captured input is retained.
// No grab, feature writes, service restart, power control or reboot operation.
package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"os/signal"
	"runtime"
	"strings"
	"syscall"
	"time"
	"unsafe"
)

// Injected operations permit lifecycle-order tests without opening real devices.
func teardownPhases(hold func(string) error, closeDevice func(string) error) error {
	if err := hold("both-open"); err != nil {
		return err
	}
	if err := closeDevice("evdev"); err != nil {
		return err
	}
	if err := hold("hidraw-only"); err != nil {
		return err
	}
	if err := closeDevice("hidraw"); err != nil {
		return err
	}
	return hold("all-closed-process-alive")
}

func main() {
	execute := flag.Bool("execute", false, "explicitly authorize opening input devices")
	event := flag.String("event", "", "exact previously verified /dev/input/eventN")
	seconds := flag.Int("phase-seconds", 180, "duration of EACH of three phases (10..300)")
	flag.Parse()
	if !*execute || !strings.HasPrefix(*event, "/dev/input/event") || *seconds < 10 || *seconds > 300 {
		fmt.Fprintln(os.Stderr, "Requires --execute --event /dev/input/eventN --phase-seconds 10..300")
		os.Exit(2)
	}
	if err := runTeardown(*event, time.Duration(*seconds)*time.Second); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}

func runTeardown(event string, duration time.Duration) error {
	if runtime.GOARCH != "arm64" {
		return fmt.Errorf("requires ARM64 Android")
	}
	enc := json.NewEncoder(os.Stdout)
	emit := func(stage string, extra any) error {
		var ts syscall.Timespec
		_, _, errno := syscall.Syscall(syscall.SYS_CLOCK_GETTIME, 1, uintptr(unsafe.Pointer(&ts)), 0)
		if errno != 0 {
			return errno
		}
		return enc.Encode(map[string]any{"stage": stage, "mono_ns": ts.Sec*1e9 + ts.Nsec,
			"wall_utc": time.Now().UTC().Format(time.RFC3339Nano), "detail": extra})
	}
	data, err := os.ReadFile("/sys/class/hidraw/hidraw0/device/uevent")
	if err != nil {
		return err
	}
	if !strings.Contains(string(data), "HID_ID=001C:0000045E:00000C1D") {
		return fmt.Errorf("unexpected digitizer")
	}
	fds := map[string]int{}
	closeDevice := func(name string) error {
		fd, ok := fds[name]
		if !ok {
			return fmt.Errorf("device already closed: %s", name)
		}
		if err := emit("before-close", name); err != nil {
			return err
		}
		delete(fds, name) // Linux close releases fd even for most error returns; never retry.
		err := syscall.Close(fd)
		if err != nil {
			return fmt.Errorf("close %s: %w", name, err)
		}
		return emit("after-close", name)
	}
	defer func() {
		for _, name := range []string{"evdev", "hidraw"} {
			if _, ok := fds[name]; ok {
				_ = emit("abort-cleanup", name)
				_ = closeDevice(name)
			}
		}
	}()
	for _, item := range []struct{ name, path string }{{"hidraw", "/dev/hidraw0"}, {"evdev", event}} {
		if err := emit("before-open", map[string]string{"device": item.name, "path": item.path}); err != nil {
			return err
		}
		fd, err := syscall.Open(item.path, syscall.O_RDONLY|syscall.O_NONBLOCK|syscall.O_CLOEXEC, 0)
		if err != nil {
			return err
		}
		fds[item.name] = fd
		if err := emit("after-open", item.name); err != nil {
			return err
		}
	}
	name := make([]byte, 256)
	_, _, errno := syscall.Syscall(syscall.SYS_IOCTL, uintptr(fds["evdev"]), 0x81004506, uintptr(unsafe.Pointer(&name[0])))
	runtime.KeepAlive(name)
	if errno != 0 {
		return errno
	}
	if strings.TrimRight(string(name), "\x00") != "surface_touchscreen" {
		return fmt.Errorf("unexpected evdev name")
	}
	stop := make(chan os.Signal, 1)
	signal.Notify(stop, os.Interrupt, syscall.SIGTERM)
	defer signal.Stop(stop)
	hold := func(phase string) error {
		if err := emit("phase-start", phase); err != nil {
			return err
		}
		deadline, nextHeartbeat := time.Now().Add(duration), time.Now()
		reads := map[string]int{"evdev": 0, "hidraw": 0}
		buf := make([]byte, 65536)
		for time.Now().Before(deadline) {
			select {
			case <-stop:
				return fmt.Errorf("interrupted during %s", phase)
			default:
			}
			for _, device := range []string{"hidraw", "evdev"} {
				fd, ok := fds[device]
				if !ok {
					continue
				}
				b := buf
				if device == "evdev" {
					b = b[:24*128]
				}
				n, err := syscall.Read(fd, b)
				if err == syscall.EAGAIN || err == syscall.EINTR {
					continue
				}
				if err != nil {
					return fmt.Errorf("read %s: %w", device, err)
				}
				if n == 0 {
					return fmt.Errorf("EOF from %s", device)
				}
				reads[device]++ // Deliberately retain no pen/touch/key payload.
			}
			if !time.Now().Before(nextHeartbeat) {
				if err := emit("heartbeat", map[string]any{"phase": phase, "reads": reads}); err != nil {
					return err
				}
				nextHeartbeat = time.Now().Add(5 * time.Second)
			}
			time.Sleep(time.Millisecond)
		}
		return emit("phase-end", phase)
	}
	if err := teardownPhases(hold, closeDevice); err != nil {
		return err
	}
	return emit("before-process-exit", "success; input handles already closed")
}
