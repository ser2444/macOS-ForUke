# 首次安装与启动确认

已有 macOS 且只想更新驱动？请看[更新指南](UPDATES.md)。下列首次安装会覆盖目标分区。

## 写入前

- 确认是已解锁的 Xiaomi Pad 7 或 POCO Pad X1，代号 `uke`。保持供电稳定，准备可用的 recovery、原厂 ROM 和另一份离线备份。
- 备份个人数据、原厂 boot 与 vendor_boot 两槽、相关 vbmeta 和 GPT，验证备份可读且属于本机。恢复引导镜像不能找回被覆盖的数据。
- 单系统从 A 槽开始，目标为 `boot_a`、`vendor_boot_a` 和 `userdata`，会清除原 Android 数据。双系统先按[分区指南](DUALBOOT.md)确认 Android 在 A、专用 `macos` 已存在、B 槽可用。双系统只写 `boot_b`、`vendor_boot_b` 和 `macos`。
- 完成[本地组装](LOCAL-ASSEMBLY.md)。检查本次 local.json 与来源，切勿使用别人发来的报告或镜像。用 `fastboot devices` 确认目标序列号，避免同时连接其他设备。令 `SERIAL` 为该序列号，`REPORT` 为本次 local.json 的绝对路径。留在同一源码提交。

## 第一次启动

先运行只读预检。检查清单逐项对应模式和本机，确认不存在未备份的数据。若 fastboot 不支持查询、分区名称不匹配或容量不足，停止并排查。

```bash
python3 scripts/first-install/local.py flash "$REPORT" --serial "$SERIAL" --phase initial
```

Agent 需要先问用户是否代刷，得到许可并说明清除范围后才能继续。自行安装时，用户在终端手动执行下方命令。写入前脚本会再次核对并要求输入包含序列号和目标分区的短语。切勿自动回答。

```bash
python3 scripts/first-install/local.py flash "$REPORT" --serial "$SERIAL" --phase initial --apply
```

脚本依次写入 UEFI、一次性 vendor_boot 和系统根镜像，激活目标槽并重启。等待设备完成 Data 初始化，看到设置界面或桌面。记录异常，**切勿重复进入带 data-reset=1 的系统**。不要在这时迁移个人数据。

## 换回日常启动镜像

首次初始化成功后直接回到 bootloader，重新确认序列号、槽位和连接。下列预检应只列出目标槽的 vendor_boot。再次确认后写入，保留已初始化的系统与数据。

```bash
python3 scripts/first-install/local.py flash "$REPORT" --serial "$SERIAL" --phase normal
python3 scripts/first-install/local.py flash "$REPORT" --serial "$SERIAL" --phase normal --apply
```

以日常镜像进入 macOS 桌面为完成条件。Fastboot 返回成功只代表命令完成。无法直接观察时由用户确认，报告中的 boot_verified 默认保持 false。交接[首次配置](FIRST-BOOT.md)和[更新指南](UPDATES.md)。

## 中断与恢复

出现断线、写入失败、回退到另一槽或循环重启时，保留日志和全部构建结果。重新读取设备状态及当前槽位，先弄清最后成功写入的分区，禁止整批重试。双系统确认 A 槽仍为原厂 Android 后可在 bootloader 中用 `fastboot -s "$SERIAL" --set-active=a` 切回 A 再重启。单系统使用原厂恢复流程和本机备份，切勿依赖另一槽恢复已覆盖的 userdata。参阅[日志采集](../RECOVERY-LOG.md)。

脚本在首次写入前生成 `local.initial-started`，防止中断后对同一份报告再次执行初始化。该文件不代表刷写成功。保留现场并查明中断位置，勿通过复制报告绕过检查。
