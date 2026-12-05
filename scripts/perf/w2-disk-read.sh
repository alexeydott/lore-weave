#!/usr/bin/env bash
# scripts/perf/w2-disk-read.sh
#
# W2.3b — dataset>RAM disk READ-thrash, LIVE (closes D-S14-DISK-READ-THRASH).
#
# Complements S14 D1 (write-fsync bound). Under a cgroup memory cap, fio random-
# reads a dataset LARGER than the cap → the page cache cannot hold it → reads hit
# the disk (cache-miss thrash). Bite: a dataset SMALLER than the cap fits in the
# page cache → reads are cache hits (much higher IOPS) → the contrast proves the
# page-cache eviction is the measured bound.
#
# LINUX-ONLY: needs a real memory cgroup to constrain the page cache. WSL2/Windows
# cannot reliably cap the page cache (the S14 finding) → NOTRUN there; the nightly
# Linux runner is where this executes. Uses a throwaway --memory-capped alpine+fio
# container (only the docker host is required, not the scale rig).
#
# The cache state is EXPLICIT (rewritten 2026-12-05 after two red nightlies on an
# unchanged HEAD). fio's default invalidate=1 drops the file from the page cache
# before every job, so the old "cached" run was really "cold, warming up for 8 s":
# on a host where that warm-up does not take (12-04: small=7717 / big=7592 IOPS —
# the cache never paid off) both numbers collapse to disk speed and the drill
# FAILED on the ENVIRONMENT, not on a violation. Now each dataset is read twice in
# ONE container: COLD (fio default, cache dropped) and WARM (the file is read once
# to prime the cache as far as the cap allows, then fio invalidate=0).
#
# Verdict: NOTRUN(2) non-Linux / no docker / fio mute / docker did not apply the
# cap inside the container / page-cache hits are not materially faster than disk
# reads on this host (the premise does not hold — nothing was measured).
# FAIL(1): the premise held AND the cap is in force, yet the >cap dataset still
# read at >= half the cached small-dataset rate (cache not the bound / vacuous).
# PASS(0): dataset>RAM random-read thrashes.
set -euo pipefail
export MSYS_NO_PATHCONV=1

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
MEM="${W2_DISK_MEM:-256m}"          # cgroup memory cap
BIG="${W2_DISK_BIG:-1024}"          # MB — dataset > cap → thrash
SMALL="${W2_DISK_SMALL:-64}"        # MB — dataset < cap → cached
IMG="alpine:3.20"

log()    { printf '[w2-disk-read] %s\n' "$*"; }
notrun() { log "NOTRUN(setup): $*"; exit 2; }
fail()   { log "FAIL: $*"; exit 1; }

linux_ok() { [ "$(uname -s 2>/dev/null)" = "Linux" ]; }

# docker --memory syntax as used here (256m / 1g / plain bytes) → bytes.
mem_bytes() {
  case "$1" in
    *[mM]) echo $(( ${1%[mM]} * 1048576 )) ;;
    *[gG]) echo $(( ${1%[gG]} * 1073741824 )) ;;
    *)     echo "$1" ;;
  esac
}

# One --memory=$MEM alpine+fio container per dataset; prints three lines:
#   CG <bytes>   the cgroup limit the container really runs under (cgroup v2
#                memory.max / v1 memory.limit_in_bytes; "max" = uncapped)
#   COLD <iops>  randread with fio's default invalidate=1 → the disk baseline
#   WARM <iops>  `cat ds > /dev/null` first (pages charged to this cgroup; the
#                >cap dataset is evicted down to the cap as it is read), then
#                randread with --invalidate=0 → whatever the cache can serve
# IOPS comes from fio's JSON (the terse field index varies by fio version).
probe() { # sizeMB
  local size="$1"
  docker run --rm --memory="$MEM" --memory-swap="$MEM" "$IMG" sh -c "
    set -e
    apk add --no-cache fio >/dev/null 2>&1
    cd /tmp
    fio --name=prep --rw=write --bs=1m --size=${size}m --filename=ds --end_fsync=1 >/dev/null 2>&1
    iops() { fio --name=randread --rw=randread --bs=4k --size=${size}m --filename=ds \
               --runtime=8 --time_based --direct=0 --output-format=json \"\$@\" 2>/dev/null \
             | tr -d ' ' | grep -m1 '\"iops\":' | sed 's/.*\"iops\":\([0-9.]*\).*/\1/'; }
    cg=max
    if [ -r /sys/fs/cgroup/memory.max ]; then cg=\$(cat /sys/fs/cgroup/memory.max)
    elif [ -r /sys/fs/cgroup/memory/memory.limit_in_bytes ]; then cg=\$(cat /sys/fs/cgroup/memory/memory.limit_in_bytes)
    fi
    echo \"CG \$cg\"
    echo \"COLD \$(iops)\"
    cat ds > /dev/null
    echo \"WARM \$(iops --invalidate=0)\"
  "
}

field() { printf '%s\n' "$1" | awk -v k="$2" '$1==k{print $2}'; }
# numeric and not above the requested cap (5% slack for cgroup v1 page rounding)
capped() { case "$1" in ''|max|*[!0-9]*) return 1 ;; esac; [ "$1" -le $(( WANT + WANT / 20 )) ]; }

main() {
  if ! linux_ok; then
    notrun "needs Linux + a real memory cgroup to constrain the page cache (this host is $(uname -s 2>/dev/null || echo non-Linux)); the nightly Linux runner executes it"
  fi
  command -v docker >/dev/null 2>&1 || notrun "docker not available"

  WANT="$(mem_bytes "$MEM")"
  log "small dataset (${SMALL}MB < ${MEM} cap): cold, then primed ..."
  local s; s="$(probe "$SMALL" | tail -3)"
  log "big dataset (${BIG}MB > ${MEM} cap): cold, then primed (only the cap can stay cached) ..."
  local b; b="$(probe "$BIG" | tail -3)"

  local s_cg s_cold s_warm b_cg b_cold b_warm
  s_cg="$(field "$s" CG)";  s_cold="$(field "$s" COLD)";  s_warm="$(field "$s" WARM)"
  b_cg="$(field "$b" CG)";  b_cold="$(field "$b" COLD)";  b_warm="$(field "$b" WARM)"
  local f
  for f in "$s_cg" "$s_cold" "$s_warm" "$b_cg" "$b_cold" "$b_warm"; do
    case "$f" in
      ''|*[!0-9.]*) notrun "probe mute (image/fio/cgroup unavailable?) — small cg='${s_cg}' cold='${s_cold}' warm='${s_warm}'; big cg='${b_cg}' cold='${b_cold}' warm='${b_warm}'" ;;
    esac
  done

  log "cgroup memory limit inside the containers: small=${s_cg} big=${b_cg} (requested ${WANT} = --memory=${MEM})"
  log "read IOPS  small: cold=${s_cold} warm=${s_warm}   big: cold=${b_cold} warm=${b_warm}"

  # Premise 1 — the cap is real: docker must have applied --memory INSIDE the container.
  capped "$s_cg" && capped "$b_cg" \
    || notrun "docker did not apply --memory=${MEM} inside the container (limit reported: small=${s_cg} big=${b_cg}) — the page cache cannot be capped on this host"

  # Premise 2 — page-cache hits are visible on this host: the primed small dataset
  # must read several times faster than the same dataset cold. When it does not,
  # the host is not serving these reads from a page cache (sandboxed IO, no
  # effective cache, ...) and no thrash contrast can be measured here.
  awk -v w="$s_warm" -v c="$s_cold" 'BEGIN{exit !(w >= 4 * c)}' \
    || notrun "page-cache hits are not materially faster than disk reads on this host (small warm=${s_warm} vs cold=${s_cold} IOPS) — the drill's premise (cache hit vs cache miss) does not hold here"

  # The thrash bound: the >cap dataset must read SUBSTANTIALLY slower than the
  # cached one. Require big < small/2 (cache eviction is the real bound).
  awk -v s="$s_warm" -v b="$b_warm" 'BEGIN{exit !(b < s/2)}' \
    || fail "big-dataset warm IOPS (${b_warm}) NOT < half the cached small-dataset IOPS (${s_warm}) — the cap (${MEM}) is in force and the cache works, yet the >cap dataset was not disk-bound (cap not constraining the page cache / vacuous)"
  log "PASS: dataset>RAM random-read thrashes (warm IOPS ${b_warm} << cached ${s_warm}; disk baseline small cold=${s_cold}) — page-cache eviction is the read bound"
}
main "$@"
