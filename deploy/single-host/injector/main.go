//go:build windows

// The injector keeps sdk.dll loaded in a native Windows process under Wine.
// The Python agent connects to the RPC listener that the SDK creates.
package main

import (
	"fmt"
	"os"
	"os/signal"
	"strconv"
	"syscall"
)

func fail(format string, args ...any) {
	fmt.Fprintf(os.Stderr, format+"\n", args...)
	os.Exit(1)
}

func main() {
	port := 10086
	if len(os.Args) > 1 {
		value, err := strconv.Atoi(os.Args[1])
		if err != nil || value < 1 || value > 65535 {
			fail("invalid RPC port %q", os.Args[1])
		}
		port = value
	}
	debug := uintptr(0)
	if len(os.Args) > 2 {
		value, err := strconv.ParseBool(os.Args[2])
		if err != nil {
			fail("invalid debug flag %q", os.Args[2])
		}
		if value {
			debug = 1
		}
	}

	dll, err := syscall.LoadDLL("sdk.dll")
	if err != nil {
		fail("load sdk.dll: %v", err)
	}
	defer dll.Release()
	initSDK, err := dll.FindProc("WxInitSDK")
	if err != nil {
		fail("find WxInitSDK: %v", err)
	}
	result, _, callErr := initSDK.Call(debug, uintptr(port))
	if result != 0 {
		fail("WxInitSDK failed with status %d: %v", result, callErr)
	}
	fmt.Printf("WCF injector ready on port %d\n", port)

	stop := make(chan os.Signal, 1)
	signal.Notify(stop, os.Interrupt, syscall.SIGTERM)
	<-stop
	if destroySDK, findErr := dll.FindProc("WxDestroySDK"); findErr == nil {
		_, _, _ = destroySDK.Call()
	}
}
