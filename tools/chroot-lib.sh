#!/bin/bash
# Shared helpers for the chroot install tests.  SAFETY RULES:
#  * The host's /dev is NEVER bind-mounted.  Each chroot gets its own tmpfs /dev
#    with just the few device nodes apt needs, plus a private devpts instance.
#  * Before anything under chroots/ is deleted, every mount below it is unmounted
#    and findmnt must confirm none are left; otherwise we stop.
#  * Deletion uses rm --one-file-system, so it can never cross into a mount.

mounts_under() {  # print every mount point at or below $1 (deepest first)
  local root; root=$(realpath -m "$1")
  findmnt -rn -o TARGET | awk -v r="$root" '$0 == r || index($0, r "/") == 1' | sort -r
}

unmount_all_under() {
  local root="$1" m
  for _ in 1 2 3; do
    mapfile -t ms < <(mounts_under "$root")
    [ "${#ms[@]}" -eq 0 ] && return 0
    for m in "${ms[@]}"; do sudo umount "$m" 2>/dev/null || true; done
    sleep 0.5
  done
  mapfile -t ms < <(mounts_under "$root")
  [ "${#ms[@]}" -eq 0 ] && return 0
  echo "ERROR: these are still mounted under $root:" >&2; printf '  %s\n' "${ms[@]}" >&2
  return 1
}

safe_remove_chroot() {  # safe_remove_chroot <dir under ./chroots>
  local dir; dir=$(realpath -m "$1")
  case "$dir" in
    "$(realpath -m chroots)"/?*) ;;
    *) echo "ERROR: refusing to delete $dir (not inside $(realpath -m chroots))" >&2; return 1 ;;
  esac
  [ -e "$dir" ] || return 0
  unmount_all_under "$dir" || { echo "ERROR: not deleting $dir while something is mounted inside it" >&2; return 1; }
  if [ -n "$(mounts_under "$dir")" ]; then echo "ERROR: mounts appeared under $dir" >&2; return 1; fi
  sudo rm -rf --one-file-system -- "$dir"
}

mount_chroot() {  # proc + a private /dev (tmpfs) + private devpts; no host /dev, no /sys
  local r="$1"
  sudo mkdir -p "$r/proc" "$r/dev"
  mountpoint -q "$r/proc" || sudo mount -t proc proc "$r/proc"
  if ! mountpoint -q "$r/dev"; then
    sudo mount -t tmpfs -o mode=0755,size=64m,nosuid tmpfs "$r/dev"
    sudo mknod -m 666 "$r/dev/null" c 1 3
    sudo mknod -m 666 "$r/dev/zero" c 1 5
    sudo mknod -m 666 "$r/dev/full" c 1 7
    sudo mknod -m 666 "$r/dev/random" c 1 8
    sudo mknod -m 666 "$r/dev/urandom" c 1 9
    sudo mknod -m 666 "$r/dev/tty" c 5 0
    sudo mkdir -p "$r/dev/pts" "$r/dev/shm"
    sudo chmod 1777 "$r/dev/shm"
    sudo ln -s /proc/self/fd "$r/dev/fd"
    sudo ln -s /proc/self/fd/0 "$r/dev/stdin"
    sudo ln -s /proc/self/fd/1 "$r/dev/stdout"
    sudo ln -s /proc/self/fd/2 "$r/dev/stderr"
    sudo mount -t devpts -o newinstance,ptmxmode=0666,mode=620 devpts "$r/dev/pts"
    sudo ln -s pts/ptmx "$r/dev/ptmx"
  fi
}
