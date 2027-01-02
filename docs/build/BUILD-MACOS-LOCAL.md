# macOS 与 Xcode 本地构建

本页用于驱动开发。普通首装请优先使用[个人 Fork 构建](BUILD-GITHUB-ACTIONS.md)。保持原有工作区和本地修改，分支分叉时先处理差异。

## 0. 工作树与依赖

```sh
mkdir -p ~/unixnu-work && cd ~/unixnu-work

# 1. 设备仓（强制拉取最新 main）
if [ -d UniXNU-uke-macOS/.git ]; then
  git -C UniXNU-uke-macOS fetch origin && git -C UniXNU-uke-macOS pull --ff-only origin main
else
  git clone https://github.com/TongHuaQWQ/UniXNU-uke-macOS.git
fi

# 2. UniXNU 核心仓（macos 分支）
if [ -d UniXNU/.git ]; then
  git -C UniXNU fetch origin && git -C UniXNU pull --ff-only origin macos
else
  git clone -b macos --recurse-submodules https://github.com/TongHuaQWQ/UniXNU.git
fi

# 3. SM7675 共享 SoC 层（锁定 feeds.toml 指定 commit）
python3 - <<'PY' > /tmp/sm7675.txt
import tomllib
d = tomllib.load(open("UniXNU-uke-macOS/feeds.toml", "rb"))
s = next(x for x in d["source"] if x["name"] == "sm7675")
print(s["git"]); print(s["commit"])
PY
SM_URL=$(sed -n 1p /tmp/sm7675.txt)
SM_SHA=$(sed -n 2p /tmp/sm7675.txt)
if [ ! -d UniXNU-sm7675-common/.git ]; then
  git clone "$SM_URL" UniXNU-sm7675-common
fi
git -C UniXNU-sm7675-common fetch origin "$SM_SHA" || git -C UniXNU-sm7675-common fetch origin
git -C UniXNU-sm7675-common checkout "$SM_SHA"

# Gate 0 验收：必须向用户确认最新 commit hash
echo "UniXNU-uke-macOS: $(git -C UniXNU-uke-macOS rev-parse --short HEAD)"
echo "UniXNU (macos):   $(git -C UniXNU rev-parse --short HEAD)"
echo "sm7675-common:    $(git -C UniXNU-sm7675-common rev-parse --short HEAD)"
```

---

## Step 1：安装 macOS 宿主机依赖

1. 安装完整版 **Xcode**（并同意许可）：
   ```sh
   sudo xcode-select -s /Applications/Xcode.app/Contents/Developer
   sudo xcodebuild -license accept
   xcodebuild -version
   ```
2. 通过 Homebrew 安装必备工具（含高通分区流式提取与 Mesa 构建工具）：
   ```sh
   brew install python@3.12 llvm lld dtc mtools cmake ninja unifdef \
                erofs-utils e2fsprogs zstd pkg-config bison flex glslang openssl@3 ipsw
   export PATH="$(brew --prefix)/opt/python@3.12/bin:$(brew --prefix)/opt/llvm/bin:$PATH"
   ```

---

## Step 2：本地高通驱动与固件提取（完整照搬 Actions 方法，严禁 AI 乱拼！）

> **必看警示**：
> - **必须使用国行 CN ROM（`--rom cn`，`OS2.0.8.0.VOZCNXM`）**，否则缺少 `nanosic/MCU_Upgrade.bin`（`82,740 B`）与国行 `devauth` TA（`147,544 B`），磁吸键盘将 60 秒断连。
> - 如果 macOS 上 `erofs-utils` 的 `dump.erofs` 不可用，可改用 GitHub Actions `fetch-xiaomi-firmware.yml` 或 WSL/Linux 提取后把 `.cache/firmware` 目录整包拷回 Mac。
> - **绝不可**将 `.cache/firmware/` 提交到 Git。

```sh
cd ~/unixnu-work/UniXNU-uke-macOS

# 1. 参考 Actions fetch-xiaomi-firmware.yml，直接流式从小米官方 CDN 提取国行固件
python3 scripts/fetch-xiaomi-firmware.py \
  --rom cn \
  --partitions bluetooth,modem,vendor,odm \
  --out .cache/firmware

# 若本地已下载国行卡刷包 .zip，也可直接指定路径：
# python3 scripts/fetch-xiaomi-firmware.py --url /path/to/uke-ota_full-OS2.0.8.0.VOZCNXM.zip --partitions bluetooth,modem,vendor,odm --out .cache/firmware

# 2. 同步 Adreno 732 GPU 固件到 UniXNU 核心仓路径
mkdir -p ../UniXNU/.cache/firmware
cp -a .cache/firmware/uke-gpu ../UniXNU/.cache/firmware/

# 3. 拉取锁定的 Wi-Fi (ath11k) 与视频硬解 (QcomIris) 源码
python3 drivers/Ath12kWifi/tools/fetch-sources.py
python3 drivers/QcomIris/tools/fetch-sources.py

# 4. 固件验收（确认关键文件均存在且非空）
ls -lh .cache/firmware/uke-gpu/gen71100_sqe.fw \
       .cache/firmware/uke-video-4.0.4/vpu30_2v.mbn \
       .cache/firmware/wcn6750/amss.bin \
       .cache/firmware/qca/msbtfw12.mbn \
       .cache/firmware/nanosic/MCU_Upgrade.bin \
       .cache/firmware/devauth/devauth.mdt
```

---

## Step 3：本地构建 16K 内核、GPU 插件与 Data Seed

### 3.1 构建原生 16K 内核（8 GB 主力 + 12 GB 自动兼容）
```sh
cd ~/unixnu-work/UniXNU
./unixnu fetch xnu libplatform libdispatch AvailabilityVersions libpthread corecrypto-2023 IOStorageFamily -D ../UniXNU-uke-macOS
./unixnu ipsw fetch -D ../UniXNU-uke-macOS

# Pass 1: Bootstrap
./unixnu defconfig bootstrap_defconfig -D ../UniXNU-uke-macOS
./unixnu build kernel --skip-prelink -D ../UniXNU-uke-macOS

# Pass 2: 正式 16K 内核
./unixnu defconfig uke-macos_defconfig -D ../UniXNU-uke-macOS
./unixnu tree -D ../UniXNU-uke-macOS
./unixnu build kernel -D ../UniXNU-uke-macOS
# 产物：out/uke/macos-27.3-uke/uke-macos/kernel/kernel.macho
```

### 3.2 （可选）本地构建 `NativeAdrenoMetalV2.bundle`（Adreno 732 V3b + PR #102）
仅在改动 GPU 驱动时需要（不改 GPU 无需重编，也不需随内核重编）；如果在本地编译，`build-nativemetal-v2.py` 也支持 Linux 宿主机（需准备固定 SDK、`xnu-linux-toolchain` 与 `ldid`，与 `build-nativemetal-v2.yml` 相同），否则直接使用 Actions 的 `ubuntu-latest` 构建即可：
```sh
python3 ~/unixnu-work/UniXNU-uke-macOS/scripts/build-nativemetal-v2.py \
  --source /path/to/NativeMetal \
  --mesa /path/to/mesa \
  --mesa-build /tmp/build-mesa \
  --output /tmp/out-nmv2
```

### 3.3 （仅首次装机需要）本地构建 APFS Data Seed (`data.dbr`)
> 仅需生成 Data Seed 时，优先使用纯 Linux GitHub Actions `build-data-seed.yml`（`ubuntu-latest`，见 [`BUILD-GITHUB-ACTIONS.md`](BUILD-GITHUB-ACTIONS.md)），无需本地 Mac。以下步骤用于必须在 macOS 本地离线生成或需要 `--skip-setup`/`--user` 等自定义参数的情况。
先确认平板存储容量（**8+128 GB 必须用 `--gib 80`，绝不能用 192**）：
```sh
cd ~/unixnu-work/UniXNU
# 256 GB -> --gib 192 | 128 GB -> --gib 80 | 512 GB -> --gib 400
sudo python3 scripts/make-macos-data-seed.py "$OS_IMAGE" build/macos-data-seed/data.dbr \
  --gib 192 \
  --volume-uuid BB2462E2-040E-4F82-9C69-CACB7A872551
```

## 使用构建结果

已有正常系统时按[更新指南](UPDATES.md)选择对应组件。首次安装需要[配对产物和本地组装](LOCAL-ASSEMBLY.md)，禁止直接将内核刷入启动分区。启动后查看[用户配置](FIRST-BOOT.md)。
