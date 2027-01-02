# Agent Guide — `UniXNU-uke-macOS` (Xiaomi Pad 7 / POCO Pad X1 · `uke`, SM7675)

## Before changing anything

- Read the task-specific [documentation index](docs/README.md). For a user installation, follow [the automated build guide](docs/build/AI-BUILD.md). Ask about single or dual boot first. Stop after local verification to ask about flashing. Device writes need explicit consent for this session and confirmation of the exact targets. Never repartition automatically.
- Keep all components in their working locations. Do not create a distribution archive or upload local results. After authorized installation, confirm normal boot with the user, then hand over the first-boot guide.
- Before development, check the worktree and remotes. Fetch upstream main, fast-forward when possible and report the revision. Preserve local work and fork-only commits. Never force-sync a diverged branch.
- Use a short-lived branch for nontrivial changes. Run the relevant tests, commit only task files and integrate locally. Push only when requested.
- Local kernel work must follow the [Linux](docs/build/BUILD-LINUX.md) or [macOS](docs/build/BUILD-MACOS-LOCAL.md) guide. Keep CN OS2.0.8.0.VOZCNXM firmware inputs, the A732 cache and the locked Ath12kWifi and QcomIris sources aligned with CI.

## 1. Project Overview & Key Directories

`UniXNU-uke-macOS` is a **Format-2 UniXNU device repository** for `uke`:

- **Kernel & OS**: Native **16 KiB** ARM64 XNU (`__ARM_16K_PG__=1`, `hw.pagesize=16384`, 32 KiB kernel stacks) running macOS 27.3 (`26C5035r`, profile `macos-27.3-uke`, defconfig `uke-macos_defconfig`).
- **Core Builder**: `TongHuaQWQ/UniXNU` (branch `macos`) — carries the `macos-27.3-uke` OS profile and xnu-12377 base series.
- **SoC Layer**: `Allenwdk/UniXNU-sm7675-common` (pinned in `feeds.toml`, checked out as sibling `../UniXNU-sm7675-common`).
- **GPU Metal Frontend (Decoupled)**: `TongHuaQWQ/NativeMetal` (branch `pr/adreno-732-support` @ `7035cd1`, pinned in `feeds.toml`, paired with `patches/mesa/0001-ir3-spill-sparse-next-use-distance.patch`) — builds `NativeAdrenoMetalV2.bundle` independently from XNU.
- **On-Device Updater**: [`TongHuaQWQ/UniXNU-Updater`](https://github.com/TongHuaQWQ/UniXNU-Updater) — native AppKit app that detects 8/12 GB RAM, syncs the user's Fork, dispatches CI, downloads artifacts, and handles on-device updates/rollback.

**SKU compatibility (one universal kernel & UEFI — never fork per SKU):**

- RAM: **8 GB primary**, 12 GB auto-compatible — see [`docs/build/MEMORY-8G-12G.md`](docs/build/MEMORY-8G-12G.md).
- Storage: **8+256 GB UFS 4.0 primary**, 8+128 GB UFS 3.1 auto-compatible (use an **80 GiB** Data seed on 128 GB) — see [`docs/build/STORAGE-128GB-UFS31.md`](docs/build/STORAGE-128GB-UFS31.md).

| Path | Role |
| --- | --- |
| `board.toml` | Format-2 board contract: `macos-27.3-uke` profile, `[components]`, `[kernel] archives`, `[gpu]` A732 table, `[kernel.prelink]` 67-root closure, `[payload]` & `[adt]` |
| `feeds.toml` | Pinned Git / local overrides for SoC (`sm7675`), `NativeMetal`, `Adreno740`, `GopFramebuffer`, `QcomIris`, `Ath12kWifi`, `QcaBluetooth`, `ArmSmmu4K`, `ShengUfs`, `XnuPrelink` |
| `configs/uke-macos_defconfig` | Production macOS 27.3 defconfig (`CONFIG_XNU_BUILD_ARCHIVES=y`) |
| `patches/xnu/series` | Ordered XNU patch series applied by both `validate` CI and `./unixnu tree` (includes `patches/xnu-12377/` and `patches/exp-16k/`) |
| `package/`, `drivers/`, `kits/` | Board-side probes/drivers and local board overrides (see `feeds.toml` for pinned overrides) |
| `scripts/` | Build & verification scripts (`build-nativemetal-v2.py`, `rust-pac-rewrite.py`, `check-patch-copies.py`, `check-16k-contract.py`, …) |
| `.github/workflows/` | `ci.yml` (`validate`), `build-kernel-linux.yml`, `build-first-install-kernel.yml`, `build-macos27-gpu-addon.yml`, `build-nativemetal-v2.yml`, `build-apple-auth-store.yml`, `build-uefi.yml`, `build-data-seed.yml`, `fetch-xiaomi-firmware.yml` |
| `proprietary-files.txt` | SHA-256 manifest of device firmware blobs (kept locally in `.cache/firmware/`, NEVER committed) |
| `userland-components.json` | Machine-readable on-device userland component registry (checked by `scripts/check-userland-components.py`) |

---

## 2. Hard Rules (NEVER Violate)

1. **No Proprietary Assets or Secrets in Git**:
   - NEVER commit Apple IPSW / KDK / trust cache / Data seed, Qualcomm signed firmware binaries (`.mbn`, `.fw`, `.bin`), PAT tokens, SSH keys, OTA private keys (`uxedpriv1:...`), or personal `unique-chip-id`.
   - NEVER add `com.apple.driver.FairPlayIOKit`, `amfi_get_out_of_my_way=1`, or non-zero `lp-sip0` to public `board.toml`.
2. **Preserve Runtime ABI Naming & Pinned Overrides**:
   - Do not rename runtime source filenames, IOKit classes, exported symbols, bundle IDs, or protocol IDs.
   - Keep `kits/ArmSmmu4K`, `drivers/QcaBluetooth`, `drivers/Adreno740`, `drivers/QcomIris`, `drivers/Ath12kWifi` synced with `feeds.toml` (board-upgraded overrides must use `local = "..."`).
3. **Strict Evidence Grading**:
   - Distinguish clearly between **CI/compile passed**, **binary audited**, and **real-hardware verified**. Never claim hardware verification without device evidence.
4. **Always Validate Locally Before Pushing**:
   ```sh
   python3 scripts/check-patch-copies.py
   python3 -c "import pathlib,tomllib,yaml; [yaml.safe_load(p.read_text()) for p in pathlib.Path('.github/workflows').glob('*.yml')]; tomllib.loads(pathlib.Path('board.toml').read_text()); tomllib.loads(pathlib.Path('feeds.toml').read_text()); print('OK')"
   find scripts -name '*.py' -print0 | xargs -0 python3 -m py_compile
   ```
5. **OTA / Catalog Integrity**:
   - Editing `ota-catalog.json` or `ota-changelog.json` REQUIRES re-signing both `.sig` files before pushing; never commit private keys; never publish NPU/ANE or untrusted experimental components to public `ota-changelog.json`. Full rules: [`docs/build/OTA-MAINTENANCE.md`](docs/build/OTA-MAINTENANCE.md).

---

## 3. Validation and references

Run `python3 -m unittest discover -s scripts/first-install` for installation changes. Run `python3 scripts/check-dualboot-host.py` for boot mode changes. See [development](docs/DEVELOPMENT.md), [OTA maintenance](docs/build/OTA-MAINTENANCE.md), [dual boot](docs/build/DUALBOOT.md) and [installation recovery](docs/build/FIRST-INSTALL.md).
