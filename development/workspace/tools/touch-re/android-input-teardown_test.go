package main

import (
	"errors"
	"reflect"
	"testing"
)

func TestPhaseOrder(t *testing.T) {
	var got []string
	err := teardownPhases(func(s string) error { got = append(got, "hold:"+s); return nil },
		func(s string) error { got = append(got, "close:"+s); return nil })
	want := []string{"hold:both-open", "close:evdev", "hold:hidraw-only", "close:hidraw", "hold:all-closed-process-alive"}
	if err != nil || !reflect.DeepEqual(got, want) {
		t.Fatalf("got %v, %v", got, err)
	}
}

func TestPhaseFailureStopsSequence(t *testing.T) {
	for failAt := 0; failAt < 5; failAt++ {
		calls := 0
		failure := errors.New("test")
		step := func(string) error {
			calls++
			if calls == failAt+1 {
				return failure
			}
			return nil
		}
		if err := teardownPhases(step, step); err != failure || calls != failAt+1 {
			t.Fatalf("step %d: %v calls=%d", failAt, err, calls)
		}
	}
}
