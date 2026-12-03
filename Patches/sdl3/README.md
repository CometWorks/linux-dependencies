# SDL3 patch series

Patches in this directory are applied on top of the pinned upstream SDL3 tag
(see `SDL3_VERSION` in [Scripts/build_sdl3.sh](../../Scripts/build_sdl3.sh))
before building `libSDL3.so`, which ships in **both** game archives. The
application rules are the same as for [Patches/dxvk/](../dxvk/README.md):
`*.patch` files applied with `git apply` in byte-wise filename order, series
hash in the cache stamp, a failing patch fails the build.

## Wayland clipboard (SE-2184)

SDL 3.4.12 on Wayland could end up reading an empty clipboard for good. When
the compositor ignored SDL's `set_selection` (no input serial yet, or a serial
older than the current selection), SDL kept its data source as if it owned the
clipboard. Every later `SDL_GetClipboardText` answered from that dead source
and returned `""`, whatever other applications copied. In Space Engineers this
takes a clipboard write before any key press or click on the game window, or
right after another application copied: a plugin copying at startup, a
gamepad-only player, or a test client driven by the Remote plugin.

Patches 0001 to 0004 are upstream's own fixes, cherry-picked unchanged from the
`release-3.4.x` branch. With them the Wayland data manager source is the same
as in 3.4.22. Patch 0005 is ours; upstream `main` has the same behavior since
its data manager rework (`UpdateSeatOffers` in
[`c2560b2`](https://github.com/libsdl-org/SDL/commit/c2560b2940a86bddbd45f8e6f30497fcb3387f67)),
but no 3.4.x release has it.

| Patch | Fixes | Source |
| --- | --- | --- |
| `0001-wayland-keep-clipboard-on-ignored-nil-selection.patch` | A nil selection that follows SDL's own offer no longer clears the clipboard, which could free the data backing SDL's selection. Prerequisite for 0003. | Upstream [`01997eb`](https://github.com/libsdl-org/SDL/commit/01997ebebd), in 3.4.14. |
| `0002-wayland-dont-defer-clipboard-source.patch` | SDL no longer holds back a selection until the first input serial; it sends it at once and lets the compositor decide. Keyboard enter now counts as an input serial, which GNOME, KDE and wlroots accept. Also drops the selection offer on keyboard focus loss, as the protocol says. The deferred path never fired in 3.4.12 (`Wayland_data_device_set_serial` assigned the serial before testing it for 0), and when fixed it could overwrite a newer copy from another client. | Upstream [`7063546`](https://github.com/libsdl-org/SDL/commit/7063546818), in 3.4.18; [libsdl-org/SDL#16417](https://github.com/libsdl-org/SDL/issues/16417). |
| `0003-wayland-check-offer-origin-only-with-source.patch` | The "is this offer our own?" check runs only while SDL has a source, so a clipboard manager re-offering SDL's data after SDL exits is not discarded. | Upstream [`725f63e`](https://github.com/libsdl-org/SDL/commit/725f63e728), in 3.4.20. |
| `0004-wayland-keep-clipboard-on-focus-loss-with-source.patch` | Follow-up to 0002: focus loss no longer clears the clipboard while SDL owns it, which freed data the source still served. | Upstream [`1f63082`](https://github.com/libsdl-org/SDL/commit/1f63082bb6), in 3.4.22. |
| `0005-wayland-drop-ignored-selection-source.patch` | When another client's selection arrives, SDL destroys its own data source even if the compositor never sent `wl_data_source.cancelled`. That is what happens when the compositor ignored SDL's `set_selection`, which no client-side change can prevent; without this the stale source shadows every later copy. | Written here for SE-2184, after upstream `main`'s behavior. Not in any 3.4.x release up to 3.4.22. |

Drop 0001 to 0004 on a bump to 3.4.22 or later. Drop 0005 once a release
has upstream `main`'s data manager, or an equivalent fix on `release-3.4.x`.

### Test

[tests/sdl3-wayland-clipboard/](../../tests/sdl3-wayland-clipboard/) runs five
clipboard scenarios against a `libSDL3.so` on a headless sway in Docker,
through SDL's public API:

```bash
tests/sdl3-wayland-clipboard/run.sh                       # the staged build/Libraries/libSDL3.so
tests/sdl3-wayland-clipboard/run.sh path/to/libSDL3.so    # any other build
```

Results on Linux (sirius, Linux Mint 22.3; sway 1.9 in an Ubuntu 24.04 container),
2026-12-03:

| Scenario | 3.4.12 | 3.4.12 + 0001..0004 | 3.4.12 + series |
| --- | --- | --- | --- |
| `nokbd-set`: SDL copies with no input serial, then other apps copy | FAIL: reads `""` | FAIL: reads `""` | PASS |
| `nokbd-overtaken`: another app copies right after that | FAIL: reads `""` | PASS | PASS |
| `kbd-set-before-key`: window focused, SDL copies before any key | FAIL: copy lost, then `""` | PASS | PASS |
| `kbd-key-first`: copy after a key press (the normal case) | PASS | PASS | PASS |
| `kbd-stale-serial`: SDL copies with an outdated serial | FAIL: reads `""` | FAIL: reads `""` | PASS |
