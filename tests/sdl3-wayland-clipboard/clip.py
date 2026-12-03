"""One SDL3 Wayland clipboard scenario against sway in a container.

usage: clip.py <libSDL3.so> <container> <scenario>

Prints a PASS/FAIL line per check and a final "RESULT <scenario> PASS|FAIL";
exits 1 on a failed check. run.sh starts the container and runs every scenario.
"""

import ctypes
import subprocess
import sys
import time

LIB, CONTAINER, MODE = sys.argv[1:4]
EXEC = ["docker", "exec", "-e", "XDG_RUNTIME_DIR=/run/w", "-e", "WAYLAND_DISPLAY=wayland-1", CONTAINER]

sdl = ctypes.CDLL(LIB)
sdl.SDL_Init.restype = ctypes.c_bool
sdl.SDL_CreateWindow.restype = ctypes.c_void_p
sdl.SDL_GetWindowSurface.restype = ctypes.c_void_p
sdl.SDL_GetWindowSurface.argtypes = [ctypes.c_void_p]
sdl.SDL_UpdateWindowSurface.argtypes = [ctypes.c_void_p]
sdl.SDL_GetClipboardText.restype = ctypes.c_void_p
sdl.SDL_SetClipboardText.argtypes = [ctypes.c_char_p]
sdl.SDL_SetClipboardText.restype = ctypes.c_bool

if MODE == "kbd-set-before-key":
    # The desktop copy predates the window, as when the game starts.
    subprocess.run(EXEC + ["wl-copy", "EXT1"], capture_output=True)

# The headless seat has no keyboard. "kbd-*" scenarios hold a virtual one for the
# whole run, like a desktop seat; the others run without one, like a headless test
# client that only gets input from a plugin.
holder = subprocess.Popen(EXEC + ["wtype", "-s", "120000"]) if MODE.startswith("kbd-") else None
time.sleep(0.5)

assert sdl.SDL_Init(0x20)  # SDL_INIT_VIDEO
window = sdl.SDL_CreateWindow(b"clip", 200, 200, 0)
sdl.SDL_GetWindowSurface(window)
sdl.SDL_UpdateWindowSurface(window)
event = ctypes.create_string_buffer(256)


def pump(seconds=0.7):
    end = time.time() + seconds
    while time.time() < end:
        while sdl.SDL_PollEvent(event):
            pass
        sdl.SDL_UpdateWindowSurface(window)
        time.sleep(0.02)


def other_app(*args):
    subprocess.run(EXEC + list(args), capture_output=True)
    pump()


def key():
    # A second virtual keyboard, held long enough for SDL to bind it when the
    # seat has none.
    p = subprocess.Popen(EXEC + ["wtype", "-s", "800", "a", "-s", "300"])
    while p.poll() is None:
        pump(0.05)
    pump()


def desktop():
    # wl-paste may read from this process, so keep pumping while it runs.
    p = subprocess.Popen(EXEC + ["wl-paste", "-n"], stdout=subprocess.PIPE, text=True)
    end = time.time() + 5
    while p.poll() is None and time.time() < end:
        pump(0.1)
    return p.communicate()[0] if p.poll() is not None else "<timeout>"


def sdl_reads():
    p = sdl.SDL_GetClipboardText()
    return ctypes.string_at(p).decode() if p else None


def sdl_copies(text):
    sdl.SDL_SetClipboardText(text.encode())
    pump()


fails = 0


def check(what, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(f"  {'PASS' if ok else 'FAIL'} {what}: {got!r}" + ("" if ok else f" (want {want!r})"))


pump()
if MODE == "nokbd-set":  # SE-2184: SDL copies before it has any input serial
    other_app("wl-copy", "EXT1")
    check("SDL reads other app's copy", sdl_reads(), "EXT1")
    sdl_copies("GAME")
    check("SDL reads its own copy", sdl_reads(), "GAME")
    check("desktop keeps EXT1 (sway rejects serial 0)", desktop(), "EXT1")
    other_app("wl-copy", "EXT2")
    check("SDL reads a later copy", sdl_reads(), "EXT2")
    other_app("wl-copy", "EXT3")
    check("SDL reads the next copy", sdl_reads(), "EXT3")
elif MODE == "nokbd-overtaken":  # another app copies right after SDL's ignored copy
    sdl_copies("GAME")
    other_app("wl-copy", "EXT1")
    check("SDL reads the newer copy", sdl_reads(), "EXT1")
    check("desktop has the newer copy", desktop(), "EXT1")
elif MODE == "kbd-set-before-key":  # focused, SDL copies before any key or click
    check("SDL reads other app's copy", sdl_reads(), "EXT1")
    sdl_copies("GAME")
    check("SDL reads its own copy", sdl_reads(), "GAME")
    check("desktop gets SDL's copy (keyboard-enter serial)", desktop(), "GAME")
    other_app("wl-copy", "EXT2")
    check("SDL reads a later copy", sdl_reads(), "EXT2")
elif MODE == "kbd-key-first":  # the normal case
    key()
    sdl_copies("GAME")
    check("desktop gets SDL's copy", desktop(), "GAME")
    check("SDL reads its own copy", sdl_reads(), "GAME")
    other_app("wl-copy", "EXT2")
    check("SDL reads a later copy", sdl_reads(), "EXT2")
    key()
    sdl_copies("GAME2")
    check("desktop gets SDL's second copy", desktop(), "GAME2")
    check("SDL reads its second copy", sdl_reads(), "GAME2")
elif MODE == "kbd-stale-serial":  # SDL copies with a serial older than the current selection
    key()
    other_app("wl-copy", "EXT1")
    sdl_copies("GAME")
    check("desktop keeps the newer copy (sway rejects the old serial)", desktop(), "EXT1")
    other_app("wl-copy", "EXT2")
    check("SDL reads a later copy", sdl_reads(), "EXT2")
else:
    sys.exit(f"unknown scenario {MODE}")

if holder:
    holder.kill()
print(f"RESULT {MODE} {'PASS' if fails == 0 else 'FAIL'}")
sys.exit(1 if fails else 0)
