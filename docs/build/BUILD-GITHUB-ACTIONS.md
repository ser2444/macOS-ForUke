# 手动使用 GitHub Actions 构建

首次安装使用个人 Fork 的四条 Linux 工作流。希望由 Agent 代办时，直接看[自动构建指南](AI-BUILD.md)。已安装的设备见[日常更新](UPDATES.md)。

## 开始之前

先决定单系统或[双系统](DUALBOOT.md)，确认目标容量与 Data 大小。按[环境和同步步骤](AI-BUILD.md)准备个人 Fork、开启 Actions、核对本地与远端 main 的 SHA。检查工作流代码和第三方依赖，勿将私钥或设备身份上传。

| 工作流 | 产物 | 取用方式 |
| --- | --- | --- |
| build-first-install-kernel.yml | 16 KiB kernel.macho | 与 Addon 共用 pair，单独加密 |
| build-macos27-gpu-addon.yml | gpuaddon.bin 和 manifest.json | 同提交、同 pair，单独加密 |
| build-uefi.yml | boot-uke-unified.img | uke-uefi 附带 SHA-256 |
| build-data-seed.yml | data.dbr | 按 data_gib 选择，附带 SHA-256 |

## 运行与下载

1. 严格按[双工作流指南](FIRST-INSTALL-ACTIONS.md)设置公钥、触发内核和 Addon、下载解密。记录两个运行 ID 和接收路径。
2. 在 **Actions → build-uke-uefi → Run workflow** 选择 main，保留默认参数。在 **build-uke-data-seed** 选择同一提交，按[容量说明](LOCAL-ASSEMBLY.md)设置 data_gib，保留默认卷 UUID。两个任务可以与前两项同时运行。
3. 检查四项的 head SHA 和结论。将 UEFI、Data 两个运行 ID 记为 UEFI_RUN 与 DATA_RUN，GIB 为本次输入。下载到不同缓存。示例假定 FORK 已设置为个人 owner/repo。

```bash
BASE="$HOME/.local/share/unixnu/manual"
gh run download "$UEFI_RUN" -R "$FORK" -n uke-uefi -D "$BASE/uefi/$UEFI_RUN"
gh run download "$DATA_RUN" -R "$FORK" -n "uke-macos-data-seed-${GIB}g" -D "$BASE/data/$DATA_RUN"
BOOT="$BASE/uefi/$UEFI_RUN/boot-uke-unified.img"
SEED="$BASE/data/$DATA_RUN/data.dbr"
```

4. 继续[本地组装](LOCAL-ASSEMBLY.md)和[安装](FIRST-INSTALL.md)。独立内核、Addon、Data Seed 都不能直接刷入分区。

## 验证范围

此前的 [内核](https://github.com/Allenwdk/UniXNU-uke-macOS/actions/runs/53275621852) 和 [Addon](https://github.com/Allenwdk/UniXNU-uke-macOS/actions/runs/53275625345) 在同一提交上完成过配对、解密和核验。四项联调、本地组装与实机启动需分别验证。排队和构建时间随网络、缓存和配额变化。
