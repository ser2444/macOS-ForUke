# 用 AI Agent 构建与安装

本页供能访问本地终端、GitHub CLI 和设备的 Agent 执行。与用户使用同一种语言。先构建并报告结果，取得本次明确授权后才能写设备。所有路径都从设备仓库根目录开始。

## 1. 先确定设备与安装模式

第一次交互就问用户要单系统还是双系统。检查型号、容量、可用空间、备份和主机环境，能读到的信息不用重复问。只支持代号 `uke`。可以在未连接设备时构建，无法确认真实输入时停在需要它的步骤。

| 选择 | 目标 | 必须确认 |
| --- | --- | --- |
| 单系统 | A 槽、`userdata` | 覆盖 Android 数据，已备份原机文件和个人数据 |
| [双系统](DUALBOOT.md) | B 槽、独立 `macos` 分区 | Android 位于 A，已备份 GPT 和两槽，目标分区已存在且可覆盖 |

脚本不创建、缩小或重命名分区。需要调整布局时先停止，说明影响并另行取得确认。没有 `macos` 绝不改用 `userdata`。按[本地组装](LOCAL-ASSEMBLY.md)核实实际容量和 Data 大小。

## 2. 准备干净的个人 Fork

检查 Git、Python 3.11+、Bash、GitHub CLI、age、GNU tar、zstd 和 SHA-256 工具。先执行 `gh auth status`。登录或授权由用户在本机完成。不要收集令牌、私钥、设备标识或密码到聊天记录。检查 GitHub Actions 是否已在 Fork 启用。

```bash
UPSTREAM=TongHuaQWQ/UniXNU-uke-macOS
FORK="$(gh api user --jq .login)/UniXNU-uke-macOS"
gh repo view "$FORK" --json nameWithOwner,isFork,parent
```

仅在确认尚未创建时使用 `gh repo fork "$UPSTREAM" --clone=false`。已有 Fork 先核对来源与分支，确认可快进后执行 `gh repo sync "$FORK" --source "$UPSTREAM" --branch main`。分叉时保留个人提交，先解决分歧。不要强制同步。用 `gh repo clone "$FORK"` 取得新工作树，或在干净的个人克隆里执行 `git pull --ff-only origin main`。记录 `git rev-parse HEAD`，核对 Fork 与本地一致。

## 3. 构建与续跑

以 80 GiB Data 为例，按实测容量改值。工作目录放在仓库外，属于当前用户，按版本和容量区分。不要并发操作同一个工作目录。

```bash
GIB=80
WORK="$HOME/.local/share/unixnu/$(git rev-parse HEAD)-$GIB"
python3 scripts/first-install/cloud.py "$FORK" --gib "$GIB" --work "$WORK"
```

脚本在个人 Fork 上依次发出四次调度，工作流可并行运行。私钥默认在 `~/.config/unixnu/first-install.agekey`，备份后妥善保管。已有公钥不匹配时停止。UEFI 和 Data Seed 是独立的常规产物，只有内核与 Addon 使用 age 加密。运行记录见 `$WORK/runs.json`。

- 网络或下载中断后重跑原命令。失败的工作流先查看指定 run 的日志，修复暂时性故障后用 `gh run rerun RUN_ID -R "$FORK"` 重试该项。
- 若某项 ID 为 null，先查清该次调度是否成功。核对工作流、提交、分支、时间、配对号和输入后填入确切 ID。确认未触发才删除该项键重试。旧版 gh 若不返回运行链接，请升级或改走[手动流程](BUILD-GITHUB-ACTIONS.md)。
- 改动源码、Data 容量或 Fork 后换工作目录。过期产物重新构建，禁止混用不同提交。保留原工作区，不自动删除历史文件。

## 4. 在本地组装

执行[本地组装与校验](LOCAL-ASSEMBLY.md)。按需准备用户有权使用的系统资源和原机输入。缺少匹配的信任缓存、设备专属输入或可用工具时说明具体缺口，不能把云端成功当作安装就绪。

交付时列出四次运行链接、源码版本、安装模式、各文件原路径、摘要、可选缺失项及未验证事项。保留所有缓存和明文构建结果，禁止集中复制、压缩、上传或自动清理。报告和密钥也不要上传。

## 5. 询问是否继续刷入

只有本地校验通过后才问用户是否希望由 Agent 继续刷入。拒绝或未回答时提供[仓库脚本和手动指南](FIRST-INSTALL.md)及针对本机的预检命令，停止。用户同意后按指南分别预检、说明分区覆盖影响、确认、执行。不要替用户预填确认短语。

确认正常启动使用的是日常镜像，用户已看到 macOS 桌面，才可报告启动成功。无法观察屏幕时请用户确认。交付[首次配置](FIRST-BOOT.md)和[维护指南](UPDATES.md)后结束，不继续配置账户。
