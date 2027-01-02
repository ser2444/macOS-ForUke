#!/usr/bin/env bash
# Run from a clean device checkout. Arguments are selected by the calling Agent.
set -euo pipefail
umask 077
repo=${1:?owner/repo}
pair=${2:?pair}
identity=${3:?local age key path}
kernel_run=${4:?kernel run id}
addon_run=${5:?addon run id}
out=${6:?new output directory outside checkout}
sha=$(git rev-parse HEAD)
[[ "$pair" =~ ^[a-zA-Z0-9_-]{1,40}$ && "$kernel_run" =~ ^[0-9]+$ && "$addon_run" =~ ^[0-9]+$ ]] || exit 1
mkdir -m 700 "$out"
for role in kernel addon; do
    run=$kernel_run
    workflow=build-first-install-kernel.yml
    filename=kernel.macho
    if [[ $role == addon ]]; then
        run=$addon_run
        workflow=build-macos27-gpu-addon.yml
        filename=gpuaddon.tar.zst
    fi
    meta=$(gh api "repos/$repo/actions/runs/$run" --jq '[.path,.head_sha,.conclusion,.display_title,.event] | join(" ")')
    [[ "$meta" == ".github/workflows/$workflow $sha success $role-$pair workflow_dispatch" ]] || {
        echo "Unexpected run $run: $meta" >&2
        exit 1
    }
    if [[ $role == kernel ]]; then
        expected=$(gh run view "$run" -R "$repo" --log | sed -n 's/^.*kernel.macho sha256 \([a-f0-9]\{64\}\).*$/\1/p' | sort -u)
        [[ $expected =~ ^[a-f0-9]{64}$ ]] || exit 1
    fi
    name="$role-$pair-$sha"
    gh run download "$run" -R "$repo" -n "$name" -D "$out/$name"
    age -d -i "$identity" -o "$out/$filename" "$out/$name/$filename.age"
done
printf '%s  %s\n' "$expected" "$out/kernel.macho" | sha256sum --check --status
zstd -dc "$out/gpuaddon.tar.zst" | tar -xf - -C "$out" --no-same-owner gpuaddon.bin manifest.json
python3 scripts/first-install/verify.py "$out" "$pair" | tee "$out/report.json"
