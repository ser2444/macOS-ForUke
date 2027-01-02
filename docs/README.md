# UniXNU 设备文档

当前安装目标是小米平板 7 与 POCO Pad X1 的 16 KiB macOS 27.3（26C5035r）。先确认设备代号为 uke，再选择入口。

| 任务 | 从这里开始 | 下一步 |
| --- | --- | --- |
| 让 Agent 操作 | [自动构建与安装](build/AI-BUILD.md) | 构建后自行决定是否代刷 |
| 手动使用 Fork | [四项云端构建](build/BUILD-GITHUB-ACTIONS.md) | [内核与 Addon 配对细节](build/FIRST-INSTALL-ACTIONS.md) |
| 本地编译 | [Linux](build/BUILD-LINUX.md)、[WSL2](build/BUILD-WSL.md)、[Mac](build/BUILD-MACOS-LOCAL.md) | [驱动与固件约束](build/PITFALLS.md) |
| 规划设备空间 | [内存适配](build/MEMORY-8G-12G.md)、[128 GB UFS](build/STORAGE-128GB-UFS31.md)、[双系统](build/DUALBOOT.md) | [本地组装](build/LOCAL-ASSEMBLY.md) |
| 首次安装 | [备份、刷入与启动](build/FIRST-INSTALL.md) | [首次配置](build/FIRST-BOOT.md) |
| 日常使用 | [系统更新](build/UPDATES.md)、[用户态检查](build/USERLAND-COMPONENTS.md) | [账户组件](build/APPLE-AUTH-STORE.md) |
| 排查异常 | [问题定位](build/TROUBLESHOOTING.md)、[启动日志](RECOVERY-LOG.md) | [调试流程](DEBUG-LOOP.md) |

## 开发与维护

- [开发入口](DEVELOPMENT.md)、[板级配置](../board.toml)、[依赖版本](../feeds.toml)
- [GPU](GPU-PORT.md)、[显示](DPU-PORT.md)、[触控](TOUCH-PORT.md)、[根策略](ROOT-POLICY.md)
- [更新 Metal](build/GPU-ADDON.md)、[重包已有镜像](build/VENDOR-BOOT-REPACK.md)、[发布 OTA](build/OTA-MAINTENANCE.md)

带日期的移植笔记、旧 4 KiB 构建和历史故障记录用于追溯版本。当前安装以本页第一张表为准。
