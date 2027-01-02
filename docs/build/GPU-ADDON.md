# 首次安装与 GPU 更新

首次安装需要一份能启动的完整镜像。已有系统更新 Metal 驱动时，Updater 可以从当前槽读取基础镜像，保留其他组件，只替换一个 bundle。两条路径需要不同的产物。

## 首次安装前核对产物

| 产物 | 来源 | 使用边界 |
|---|---|---|
| UEFI 启动镜像 | `build-uefi.yml` → `uke-uefi` | 对应 boot 分区 |
| XNU 与内核驱动 | `build-first-install-kernel.yml` | 与下项共享配对号，独立解密 |
| 首装运行时 | `build-macos27-gpu-addon.yml` | 已含 NativeMetal V2、蓝牙辅助程序与固件，保留 manifest.json |
| APFS Data 卷 | `build-data-seed.yml` → `data.dbr` | 按设备容量生成，不包含 macOS 系统根镜像 |

**以上产物仍需组装。** 当前没有一个工作流将这组文件、一致的系统根镜像、设备所需的 ADT、vroot、trustcache 和 scratch-data 全部组装为首次安装的 `vendor_boot` 和 `userdata`。不要把独立的内核、Data 卷或 GPU 包直接当作分区镜像刷入。按[本地组装](LOCAL-ASSEMBLY.md)和[安装指南](FIRST-INSTALL.md)核对镜像和备份，并在首次启动后完成[用户态组件检查](USERLAND-COMPONENTS.md)。

首装工作流与独立 V2 入口共用 Linux 编译步骤。组装前检查两个发布标记、启动辅助程序、蓝牙固件和最终文件的信任清单。

## 已有系统更新 Metal V2

1. 维护者在 [feeds.toml](../../feeds.toml) 更新 NativeMetal 的 `commit`，核对 Mesa 版本与配套补丁。仅更新分支头不会移动固定提交。将变更推送到上游，用户 Fork 同步后才会取得新的默认版本。
2. 在要发布产物的仓库手动触发 [NativeMetal 工作流](../../.github/workflows/build-nativemetal-v2.yml)。该工作流仅支持 `workflow_dispatch`。在相应仓库目录运行以下命令，按提交核对成功记录。
   ```sh
   gh workflow run build-nativemetal-v2.yml --ref main
   gh run list --workflow build-nativemetal-v2.yml --branch main --limit 5
   ```
3. 检查日志中的实际 NativeMetal 提交和 `uke-nativemetal-v2`，其中应有 bundle 和 SHA-256 文件。配置 OTA 签名密钥时还会生成签名。Artifact 保留 14 天。正式目录的版本、签名和发布步骤见 [OTA 维护](OTA-MAINTENANCE.md)。
4. [Updater 源码 dc3e660](https://github.com/TongHuaQWQ/UniXNU-Updater/blob/dc3e660/src/UniXNUUpdater.m#L6040-L6110) 分别查询上游和个人 Fork。上游成功记录用于比较，个人构建路径从 Fork 最近成功的运行寻找产物。若提示构建，请先确认 Fork 已同步并在该 Fork 触发。向上游推送代码不会自动给每个 Fork 创建构建。
5. 当内核支持导出当前槽和写入备用槽、演练模式关闭且校验通过时，Updater [重封运行时包](https://github.com/TongHuaQWQ/UniXNU-Updater/blob/dc3e660/src/UniXNUUpdater.m#L7339-L7415)，更新信任缓存并写入备用槽。缺少内核能力时只会暂存。重启后检查实际加载的版本与 GPU 功能。

### 如何决定重建范围

- **仅改 V2 用户态实现，内核接口兼容**。只构建 V2。Updater 读取 `vendor_boot` 中的 `kernel.macho.gpuaddon`，检查 `NGPUADD2` 格式，替换 `GPUBundles/NativeAdrenoMetalV2.bundle/` 下的文件，其余条目保留。
- **改动外部辅助程序、启动配置或其他 addon 条目**。单独的 V2 更新不会传递这些文件，需重新组装并验证对应的运行时包。
- **改动内核驱动、固件或用户态与内核间的接口**。构建对应内核和依赖组件，验证配套版本后再发布。缺失或损坏的基础包也需要先恢复，V2 增量更新无法从零生成它。
