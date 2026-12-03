# SDL3 Wayland clipboard test

Checks the Wayland clipboard of a `libSDL3.so` through SDL's public API, on a
headless sway in Docker that nothing on the desktop sees: SDL copies and reads,
another application copies and reads with `wl-copy` / `wl-paste`, and `wtype`
supplies key events. See [Patches/sdl3/](../../Patches/sdl3/README.md) for the
bug it guards against (SE-2184) and the results.

```bash
tests/sdl3-wayland-clipboard/run.sh [libSDL3.so ...]
```

Without arguments it tests the staged `build/Libraries/libSDL3.so`. It builds
the `linux-dependencies-sdl3-clipboard` image on first use, prints one
`RESULT <scenario> PASS|FAIL` line per scenario and library, and exits 1 if any
scenario failed. A run takes about a minute per library.
