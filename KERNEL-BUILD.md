# Building the uke kernel in CI

For the 16 KiB macOS kernel, follow the [Actions guide](docs/build/BUILD-GITHUB-ACTIONS.md).
Run these commands in your fork after enabling Actions.

```sh
gh workflow run build-kernel-linux.yml --ref main -f defconfig=uke-macos_defconfig
gh run list --workflow build-kernel-linux.yml --branch main --limit 5
```

Download `uke-kernel-min-linux` from the successful run matching your commit.
The alternate `build-kernel-min.yml` entry uses the same builder and uploads
`uke-kernel-min`. Both fetch Xiaomi firmware automatically.

For a first install, check the [image and GPU requirements](docs/build/GPU-ADDON.md)
before flashing. For an existing installation, see [vendor_boot repacking](docs/build/VENDOR-BOOT-REPACK.md).

## Historical 4 KiB builds

The retired two-job workflow built first-console and stage-6 kernels. Its
[original build notes](https://github.com/TongHuaQWQ/UniXNU-uke-macOS/blob/5f9f32e/KERNEL-BUILD.md)
describe that earlier configuration.
