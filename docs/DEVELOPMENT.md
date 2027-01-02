# 开发与验证

[核心构建器](https://github.com/TongHuaQWQ/UniXNU)负责 XNU 源码树和镜像格式。[共享 SoC 层](https://github.com/Allenwdk/UniXNU-sm7675-common)提供 SM7675 公共实现。本仓库用 board.toml 选择硬件、内核归档和启动参数，用 feeds.toml 选择板级覆盖。修改驱动前先确定实际生效的源码位置。

1. 新建短期分支。保持内核和用户态运行时的 ABI、类名及 bundle ID 兼容。更改固定依赖时注明来源和版本。
2. 按[本地编译指南](build/BUILD-LINUX.md)准备依赖。提交补丁前运行以下检查，首装测试需要 age 和 zstd。
3. 提交问题或 PR 时提供设备容量、安装模式、源码 SHA、复现步骤和预期结果。仅附脱敏日志，把编译、文件核验和真机结论分开。

```bash
python3 scripts/check-patch-copies.py
python3 scripts/check-16k-contract.py
python3 scripts/check-dualboot-host.py
python3 -m unittest discover -s scripts/first-install
```

[NativeMetal](https://github.com/TongHuaQWQ/NativeMetal) 前端可独立迭代，参阅[发布说明](build/GPU-ADDON.md)。不要将第三方镜像、私钥、签名固件和个人设备数据加入提交。
