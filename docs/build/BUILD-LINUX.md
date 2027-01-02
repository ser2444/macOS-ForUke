# Linux 本地开发

适用于需要重新编译板级驱动的开发者。普通安装见[云端构建](BUILD-GITHUB-ACTIONS.md)。

Ubuntu 原生环境与 WSL2 共用 Linux 工具链。跳过 WSL 的虚拟机和 USB 设置，按[Ubuntu 环境步骤](BUILD-WSL.md)准备工作树、交叉编译器、国行固件和锁定源码。以 [Linux 内核工作流](../../.github/workflows/build-kernel-linux.yml) 为版本依据。不得使用跳过预链接的测试内核首装。

| 阶段 | 需要核对 |
| --- | --- |
| 工作树 | 核心、设备、SM7675 和工具链并列，feeds.toml 与实际提交一致 |
| 固件 | CN ROM 的 bluetooth、modem、vendor、odm，A732 缓存同步到核心仓库 |
| 编译 | uke-macos_defconfig、16 KiB、预链接闭包与驱动对象 |
| 用户态 | NativeMetal V2 与内核分开编译，前端构建参考[共享步骤](../../.github/actions/metal-linux/action.yml) |

单独编译的 kernel.macho 可用于开发和已有系统的[内核重包](VENDOR-BOOT-REPACK.md)。自动首装接收的是可追溯的配对产物，单个本地内核不能替代整套输入。
