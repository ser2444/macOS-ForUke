# 在本地组装与校验

本地流程仍需真机验证。云端保留各组件在自己的工作流中，主机按路径组合它们。只在自己控制的文件系统中操作，勿把构建目录同步到公共网盘。

## 主机准备

| 主机 | 环境 | 设备连接 |
| --- | --- | --- |
| Linux | Python 3.11+、GNU 工具、mtools、LLVM、Clang、LLD、dtc、ipsw、Git、Bash | 配置 USB 权限，确认 fastboot 能看到目标机 |
| Windows | 在 WSL2 Ubuntu 的 Linux 家目录运行同一套命令，避免跨文件系统符号链接 | 先将 USB 设备交给 WSL，每次重启到另一模式后重新确认连接 |
| macOS | 原生终端、Xcode 命令行工具、hdiutil、LLVM、LLD、dtc、mtools、ipsw | 安装 Android Platform Tools |

云端接收还需 gh、age、zstd、GNU tar 和 sha256sum。macOS 可用 Homebrew 安装 `coreutils gnu-tar llvm lld dtc mtools gh age zstd`，把 coreutils 与 gnu-tar 的 `libexec/gnubin` 和 LLVM 的 `bin` 加到 PATH。用 `command -v sha256sum clang ld.lld llvm-nm llvm-objcopy dtc mcopy ipsw` 检查。预留系统卷、原始镜像、构建树和历史产物所需空间。当前只有 Linux 上的模拟检查，跨平台实装仍待验证。

## 输入核对

1. 按[云端指南](BUILD-GITHUB-ACTIONS.md)取得四项产物。自动流程从 `runs.json` 读取 `received`、`uefi`、`data`，分别作为 `PAIR_DIR`、`BOOT`、`SEED`。保留镜像旁的原始 `.sha256`。
2. 在仓库外准备 [UniXNU](https://github.com/TongHuaQWQ/UniXNU) 核心仓库，设 `CORE` 为绝对路径。在干净的独立克隆内检出 `$PAIR_DIR/manifest.json` 的 `core` 提交，执行 `git submodule update --init --recursive`。按 [feeds.toml](../../feeds.toml) 固定 SM7675 同级仓库。使用相同版本的系统资源，按核心工具要求配置 IPSW 输入。
3. `STOCK` 指向这台设备目标槽的原厂 vendor_boot 备份。`TRUST` 指向已有且与本次最终二进制匹配的受信任缓存，核对来源、签名和全部模块。脚本只初筛清单中 CDHash 的存在性，无法证明授权或签名有效。缺少匹配输入请停止。平台标识通过本地环境 `UNIXNU_UNIQUE_CHIP_ID` 传给核心工具，不写入命令历史。
4. 以设备实测分区字节数为 `SIZE`，模式 `MODE` 为 single 或 dual。在 fastboot 下查询 `fastboot -s "$SERIAL" getvar partition-size:userdata`，双系统将末尾改成 `partition-size:macos`。把十六进制结果换算成十进制字节数。Data 的 `GIB` 必须与种子逻辑大小相同，至少另留 20 GiB，且实际根镜像外还要有 2 GiB 余量。128 GB 单系统通常选 80，256 GB 单系统通常选 192。独立 100 GiB 分区可选 80。以实测为准。
5. 核心工具从匹配的系统镜像读取 OS、SystemOS、App。默认按 4096 字节生成块摘要表，与仓库内签名头核对。已有三张表可传 `--tables` 指向包含 `OS/hashes.bin`、`SystemOS/hashes.bin`、`App/hashes.bin` 的目录。见[根策略记录](../ROOT-POLICY.md)。

## 组装

自动流程可用下列命令取得三个路径。手动用户按上节设置同名变量。

```bash
PAIR_DIR=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["received"])' "$WORK/runs.json")
BOOT=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["uefi"])' "$WORK/runs.json")
SEED=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["data"])' "$WORK/runs.json")
```

```bash
python3 scripts/first-install/local.py assemble \
  --mode "$MODE" --size "$SIZE" --gib "$GIB" \
  --core "$CORE" --pair "$PAIR_DIR" --stock "$STOCK" --trust "$TRUST" \
  --boot "$BOOT" --seed "$SEED" --work "$HOME/.local/share/unixnu/assembly"
```

成功时最后一行是本次 `local.json` 的路径。检查记录中的 mode、partition_bytes、data_gib 和 images。UEFI 保留在下载位置，根镜像在核心的 userdata 工作目录，两个 vendor_boot 在本轮构建树的输出根。没有可分发的成品包。初次镜像 `initial.img` 含一次性初始化参数，日常镜像 `normal.img` 保留用户数据。不得互换。

组装失败可直接复用下载结果，重新执行组装会保留旧目录并创建新树。没有 local.json 时不得刷写。成功后按[安装指南](FIRST-INSTALL.md)进行只读预检。
