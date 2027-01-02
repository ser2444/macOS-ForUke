# 首次进入 macOS

确认已换回不带 data-reset 的日常镜像。以下工作由设备所有者在平板上完成。若停在设置界面，请保留屏幕提示和启动日志，检查 Data 是否正确初始化，避免反复重刷。

1. 使用本机系统设置完成账户、密码、时区、语言和地区配置。不要在聊天、构建参数或日志中填写密码。
2. 查看 `/var/log/uke-first-install.log` 与 `/private/var/db/uke-first-install-v1`，核对首启任务。完成标记不代表每项硬件已经正常工作。
3. 按[用户态组件](USERLAND-COMPONENTS.md)检查旋转、密码同步和灵动岛。先运行 `python3 scripts/check-userland-components.py --strict`，确认缺失项和来源后再按指南修复。
4. 从发行页取得 [UniXNU Updater](https://github.com/TongHuaQWQ/UniXNU-Updater/releases) 和 [UniXNU Doctor](https://github.com/TongHuaQWQ/UniXNU-Doctor/releases)，安装到 Applications。运行 Doctor 检查服务和 Safari 的 App Cryptex 挂载，账户组件见[独立指南](APPLE-AUTH-STORE.md)。
5. 测试 Wi-Fi、蓝牙、触控、键盘、音视频和休眠。重启后确认个人设置仍在。双系统还需核对[槽位保护](DUALBOOT.md)。
