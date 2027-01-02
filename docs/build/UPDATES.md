# 更新已有系统

先记录当前可启动槽、构建版本和备份位置。更新过程中保留正常工作的基础镜像和用户数据，不运行首装初始化。

| 需求 | 入口 | 注意事项 |
| --- | --- | --- |
| 常规维护 | [Updater](https://github.com/TongHuaQWQ/UniXNU-Updater/releases) | 核对更新说明、目标槽和回滚条件 |
| XNU 和内核驱动 | build-kernel-linux.yml | 已有基础镜像的[内核重包](VENDOR-BOOT-REPACK.md) |
| Metal 前端 | build-nativemetal-v2.yml | [保留当前其他运行时组件](GPU-ADDON.md) |
| 账户服务 | [AppleAuthStore](APPLE-AUTH-STORE.md) | 独立构建，macOS 测试可选 |
| 用户态服务 | [组件清单](USERLAND-COMPONENTS.md) | 检查文件与实际加载状态 |
| 发布与版本维护 | [OTA 维护](OTA-MAINTENANCE.md) | 验证目录签名及兼容性 |

双系统 B 槽的另一槽是 Android。保持 `ota-dualboot=1`，禁止按单系统步骤覆盖对侧启动镜像。更新后检查版本、服务、重启和数据持久性。异常时先收集[启动日志](../RECOVERY-LOG.md)，保留原始输出以便回滚。

## 手动构建更新内核

在个人 Fork 的 Actions 选择 build-uke-kernel-linux，保持 `uke-macos_defconfig`、`ram_sku=auto` 和完整预链接。也可在登录 gh 后执行下列命令，FORK 为自己的 owner/repo。核对运行页面显示的提交，确认成功后将其数字编号设为 RUN_ID。

```bash
gh workflow run build-kernel-linux.yml -R "$FORK" --ref main \
  -f defconfig=uke-macos_defconfig -f skip_prelink=false -f ram_sku=auto
gh run download "$RUN_ID" -R "$FORK" -n uke-kernel-min-linux -D "$HOME/.local/share/unixnu/update/$RUN_ID"
```

检查下载的内核与当前系统版本相符，保留现有 Data 和其余运行时。单独调试蓝牙辅助程序可使用 build-macos27-bt-helpers.yml，无需为常规首装额外触发它。
