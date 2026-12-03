#!/usr/bin/env bash
# run.sh [libSDL3.so ...]
#
# Runs every clipboard scenario in clip.py against each given libSDL3.so
# (default: the staged build/Libraries/libSDL3.so) on a headless sway in
# Docker, which nothing on the desktop sees. Prints one RESULT line per
# scenario and exits 1 if any failed. Needs Docker and python3.

set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
IMAGE=linux-dependencies-sdl3-clipboard
CONTAINER="sdl3-clipboard-$$"
SCENARIOS="${SCENARIOS:-nokbd-set nokbd-overtaken kbd-set-before-key kbd-key-first kbd-stale-serial}"

[ $# -gt 0 ] || set -- "$REPO/build/Libraries/libSDL3.so"

docker image inspect "$IMAGE" >/dev/null 2>&1 \
    || docker build -q -t "$IMAGE" "$HERE" >/dev/null \
    || { echo "docker build failed" >&2; exit 2; }

RUN="$(mktemp -d)"
chmod 700 "$RUN"
cleanup() { docker rm -f "$CONTAINER" >/dev/null 2>&1; rm -rf -- "$RUN"; }
trap cleanup EXIT

# --unsupported-gpu: sway refuses to start when the host has the NVIDIA driver,
# although the headless backend with the pixman renderer never touches the GPU.
docker run -d --name "$CONTAINER" --user "$(id -u):$(id -g)" \
    -v "$RUN:/run/w" -v "$HERE/sway.conf:/sway.conf:ro" \
    -e XDG_RUNTIME_DIR=/run/w -e WLR_BACKENDS=headless -e WLR_RENDERER=pixman \
    -e WLR_LIBINPUT_NO_DEVICES=1 -e WAYLAND_DISPLAY=wayland-1 \
    "$IMAGE" sway --unsupported-gpu -c /sway.conf >/dev/null
for _ in $(seq 50); do [ -S "$RUN/wayland-1" ] && break; sleep 0.2; done
[ -S "$RUN/wayland-1" ] || { echo "sway did not start" >&2; docker logs "$CONTAINER" | tail >&2; exit 2; }

FAILED=0
for lib in "$@"; do
    echo "== $lib"
    for s in $SCENARIOS; do
        echo "-- $s"
        XDG_RUNTIME_DIR="$RUN" WAYLAND_DISPLAY=wayland-1 SDL_VIDEO_DRIVER=wayland \
            timeout 60 python3 "$HERE/clip.py" "$lib" "$CONTAINER" "$s" 2>&1 \
            | grep -v -e '^libEGL warning' -e '^$'
        [ "${PIPESTATUS[0]}" = 0 ] || FAILED=1
    done
done
exit "$FAILED"
