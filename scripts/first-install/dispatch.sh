#!/usr/bin/env bash
# Dispatch only. Never synchronize, push, assemble images or write devices.
set -euo pipefail
umask 077
repo=${1:?personal Fork owner/repo}
identity=${2:?absolute path to a local age identity outside Git}
[[ "$identity" == /* && "$(realpath -m "$identity")" != "$(git rev-parse --show-toplevel)"/* ]] || exit 1
[[ $(gh api "repos/$repo" --jq '.fork') == true ]] || exit 1
sha=$(git rev-parse HEAD)
[[ $(gh api "repos/$repo/commits/main" --jq .sha) == "$sha" ]] || {
    echo 'Fork main and local HEAD differ. Reconcile before dispatch.' >&2
    exit 1
}
if [[ ! -e "$identity" ]]; then
    mkdir -p "$(dirname "$identity")"
    age-keygen -o "$identity"
fi
recipient=$(age-keygen -y "$identity")
old=$(gh api --paginate "repos/$repo/actions/variables" --jq '.variables[] | select(.name=="UKE_AGE_RECIPIENT") | .value')
if [[ -z "$old" ]]; then
    gh variable set UKE_AGE_RECIPIENT -R "$repo" --body "$recipient"
elif [[ "$old" != "$recipient" ]]; then
    echo 'Existing recipient differs. Use the matching local identity.' >&2
    exit 1
fi
if [[ ${3:-} == --prepare ]]; then exit 0; fi
pair=$(python3 -c 'import uuid; print(uuid.uuid4().hex)')
echo "pair=$pair sha=$sha"
for wf in build-first-install-kernel.yml build-macos27-gpu-addon.yml; do
    gh workflow run "$wf" -R "$repo" --ref main -f pair="$pair"
done
