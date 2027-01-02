# 首装内核和运行时（Linux）

从个人 Fork 的仓库根目录执行，使用 Linux、WSL2 或 macOS、Bash、Git、GitHub CLI、Python 3.11+、age、zstd 和 GNU tar。核对仓库所有者、工作流源码及依赖，先按 AGENTS.md 同步并保留个人分支改动。Fork 要启用 Actions，登录账号需能触发工作流、读取日志和产物、管理 Actions 变量。

## Agent 执行顺序

1. 确认 Fork main 与本地 HEAD 一致。检查本地已安装上述命令，并确认用户有权使用目标系统与设备固件。设置 `FORK` 为个人仓库的 owner/repo。仅在可信仓库运行，禁止将本地私钥、解密文件或设备校准数据提交到 Git。
2. 在仓库根目录运行以下命令。脚本只在文件不存在时创建本地 age 身份，首次配置 Fork 的 `UKE_AGE_RECIPIENT` 公钥变量。已有公钥不匹配时停止，保留原值。备份私钥，丢失后无法解密已有产物。

   ```bash
   KEY="$HOME/.config/unixnu/first-install.agekey"
   scripts/first-install/dispatch.sh "$FORK" "$KEY"
   gh run list -R "$FORK" --branch main --event workflow_dispatch --json databaseId,displayTitle,headSha,status,conclusion
   ```

3. 记录输出的 `PAIR` 和 SHA。只选择完全匹配的 `kernel-$PAIR` 与 `addon-$PAIR`，把运行 ID 分别保存到 `KERNEL_RUN`、`ADDON_RUN`。用 `gh run watch "$KERNEL_RUN" -R "$FORK" --exit-status` 和对应 Addon 命令跟踪。暂时性故障仅对失败项执行 `gh run rerun`。源码或依赖变更后重新配对。不要用最新成功记录代替本次运行。
4. 两项成功后运行下列命令。目标目录须不存在。接收脚本检查工作流、提交、运行名及状态，下载指定密文并本地解密，检查内核摘要和资源清单。检查失败时停止，不使用部分文件。

   ```bash
   scripts/first-install/receive.sh "$FORK" "$PAIR" "$KEY" "$KERNEL_RUN" "$ADDON_RUN" "$HOME/uke-$PAIR"
   ```

5. 汇报 `report.json`、可选项缺失原因、两次运行链接及未验证条件。继续[四项云端构建](BUILD-GITHUB-ACTIONS.md)，取得 UEFI 和 Data Seed 后按[本地组装指南](LOCAL-ASSEMBLY.md)执行。

## 交付与验收

| 文件名 | 解密内容 | 构建要求 |
|---|---|---|
| build-first-install-kernel.yml | kernel.macho | 16 KiB、完整预链接、驱动编译证据及嵌入固件比对 |
| build-macos27-gpu-addon.yml | gpuaddon.bin、manifest.json | V2、两个发布标记、蓝牙运行时及固件、启动辅助程序、离线首启资源 |

两项运行分别获取国行固件，首装流程不使用共享明文固件缓存。两份密文保留 3 天。日常升级继续使用原有内核和 NativeMetal V2 入口，原有工作流、UEFI 和 Data Seed 不在此加密范围。密文不替代发布签名。

手工组装必须核对最终文件的 CDHash 与配套信任缓存，保留原厂设备分区。ROM 传感器包无法取代所有设备校准数据。当前触控默认选用 CSOT 配置。配套版本要求 macOS 27.3 26C5035r 的 bluetoothd 与固定 arm64e 摘要匹配。缺少匹配输入时停止。核心驱动检查使用对象、字符串与固件字节作为证据，不能证明硬件工作。

启动后检查 /var/log/uke-first-install.log 和 /private/var/db/uke-first-install-v1。离线服务每 5 分钟检查完成标记，成功后直接退出。旋转、密码同步、灵动岛需验证服务已加载，Gunyah 从已有 OTA 清单选取。外部 Vulkan ICD 尚未接入，NPU 等不完整组件不计入验收。Updater、Doctor 和账户服务仍独立安装。按[用户态指南](USERLAND-COMPONENTS.md)复核磁盘传感器配置和其他未覆盖项。

配对构建已在个人 Fork 验证。发布前仍需用空白 Data 验证图形首屏、蓝牙、Wi-Fi、音频、视频、触控、键盘、USB、传感器、断网首启和重启后的 OTA 保留情况。记录真实硬件型号与测试证据。
