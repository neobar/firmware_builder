# Router firmware builder

## 构建设备

| Actions 选项 | 源码 | Target / Subtarget | 设备 Profile |
| --- | --- | --- | --- |
| bpi-r4-pro-8x | openwrt/openwrt | mediatek/filogic | bananapi_bpi-r4-pro-8x |
| zbt-z8803be | openwrt/openwrt | mediatek/filogic | zbtlink_zbt-z8803be |
| gemtek-xr1710g | openwrt/openwrt | airoha/an7581 | gemtek_xr1710g-ubi |
| jdcloud-re-cs-08 | VIKINGYFY/immortalwrt，owrt 分支 | qualcommbe/ipq53xx | jdcloud_re-cs-08 |
| cudy-tr3000 | openwrt/openwrt | mediatek/filogic | cudy_tr3000-v1-ubootmod |
| ariaboard-photonicat | immortalwrt/immortalwrt，master 分支 | rockchip/armv8 | ariaboard_photonicat |

Cudy TR3000 v1 使用 OpenWrt U-Boot 的 UBI 分区布局，升级镜像为 `sysupgrade.itb`。Photonicat 使用 RK3568 的一代机型配置，额外内置 `kmod-ath11k-pci`、`ath11k-firmware-wcn6855` 和 `luci-proto-modemmanager`。

所有镜像均要求内置 `kmod-nft-tproxy`、`kmod-nft-socket`、`openssh-sftp-server`、`kmod-nft-bridge`、`kmod-tun`、`luci`。
ZBT Z8803BE 额外内置 `bridger`。
ZBT Z8803BE、Cudy TR3000 和 Gemtek XR1710G 内置 `wpad-mbedtls`，替换上游默认的 `wpad-basic-mbedtls`。

BPi-R4 Pro 禁用无线驱动、无线固件、wpad/hostapd、iw/iwinfo 等相关包，也移除 `mt7988-wo-firmware`。
BPi-R4 Pro 和 RE-CS-08 的构建都会移除 LuCI 网络与状态模块的 iwinfo 依赖。
LuCI 有线网络、状态和防火墙管理保留；无线状态功能不可用。有线 PHY 固件保留。
构建在 `make defconfig` 后检查选包，并在编译后检查安装包 manifest；发现残留无线包或缺少指定包即失败。

## 运行

RE-CS-08 使用 `configs/re-cs-08-packages.json` 中的 OpenWrt 默认基础/路由包，
加上 RE-CS-08 必要的 PPE、PHY、交换端口、存储/启动支持及本项目要求的软件包。
`mkf2fs` 和 `f2fsck` 提供首次启动初始化持久化存储及后续检查所需的 F2FS 工具。
配置时显式关闭所有其他包的默认选择，然后由 Kconfig 自动拉取所需依赖，
避免 ImmortalWrt 的默认插件及其独立服务被带入镜像。
保留 OpenWrt 标准 LuCI 的 `luci-app-firewall`、`luci-app-package-manager` 和 Bootstrap 主题；
移除 autoreboot、fullconenat-sonic、gecoosac、homeproxy、mini-diskmanager、natmapt、partexp、
router-tool、samba4、upnp、vantage、wolultra 等额外应用和 Vantage 主题。
基础选包同时恢复为 OpenWrt 的 dnsmasq、mbedTLS 和 apk-mbedtls。
最终配置及安装 manifest 均禁止非标准 LuCI 应用/主题和常见额外服务。

所有设备仅更新 packages、luci 两个 feed，并按需导入指定软件包及其依赖的定义，
避免无关的 video/Qt、fwknopd 和 squeezelite 菜单循环依赖阻止 Kconfig 配置。
RE-CS-08 默认列表中的虚拟包 `nftables` 由 firewall4 需要的 `nftables-json` 提供。

1. 将本目录全部文件提交到仓库根目录，包含隐藏目录 `.github`。
2. 在仓库的 **Actions → Build router firmware → Run workflow** 选择设备。
3. `all` 会分别构建上述六个项目。每项独立运行，单项失败不取消其他设备。同一设备选择的新构建会取消仍在运行的旧构建。
4. 成功后从该次运行的 **Artifacts** 下载 `firmware-设备名-运行编号`。
5. `diagnostics-设备名-运行编号` 保存配置、源码及 feed 版本、补丁与日志，保留 14 天。

固件包清单会根据构建元数据将 `libgcc1`、`libustream-mbedtls20201210` 等实际安装名
映射为配置包名，再执行必需包和精简规则检查；不会使用模糊前缀匹配。
编译成功后，即使最终校验失败也会保留固件产物，名称以 `unverified` 结尾；
只有包清单和内核修复检查都通过时，产物名称才以 `verified` 结尾，构建也才报告成功。

支持手动触发；向 main 提交 workflow、设备定义、脚本或补丁变更时，自动构建全部设备。运行不需要额外 secrets，workflow 只申请 `contents: read`。
以 `[re-cs-08]`、`[bpi-r4-pro-8x]`、`[xr1710g]` 或 `[zbt-z8803be]` 开头的提交只构建对应设备，各自使用独立并发组。
以 `[openwrt]` 开头的提交只构建使用 `openwrt/openwrt` 的设备。
固件产物包含 profile 对应镜像、可用的启动文件、manifest 和 sha256sums；不上传 packages 子目录。

ZBT Z8803BE 是唯一内置 `bridger` 的设备，`bridger` 依赖 `bpf-headers`，进而需要
BPF 工具链，因此它还要从源码编译 LLVM（`tools/llvm-bpf`，实测约 90 分钟），
总耗时约为其他设备的两倍。workflow 用 `actions/cache` 缓存编译好的 LLVM 树到
`source/llvm-bpf`：OpenWrt 通过 `llvm-bpf/.llvm-version` 自动识别该预编译树
（`HAS_PREBUILT_LLVM_TOOLCHAIN`），命中后不再构建 LLVM。
缓存键包含 `tools/llvm-bpf/Makefile` 的哈希，LLVM 版本或编译选项变化时自动失效；
首次运行或缓存不可用时会回退到重新编译，并在成功后写入缓存。

## 源码与补丁

源码准备阶段先按仓库应用公共补丁，再应用设备目录的补丁。`patches/openwrt/` 用于
`openwrt/openwrt`；两个 ImmortalWrt 仓库共用 `patches/immortalwrt/`，只适用于
`immortalwrt/immortalwrt` 的补丁放在 `patches/immortalwrt-only/`，其 dnsmasq 基线
与 VIKINGYFY 不同。

- 两个 ImmortalWrt 仓库的 libffi 3.8.0 开发文件安装规则与同版本 OpenWrt 一致，不再从
  旧 target 子目录复制内部头文件 `fficonfig.h`；保留正常安装的 `ffi.h`、`ffitarget.h`
  和库文件。该补丁必须对两个 fork 都应用，缺少时依赖 libffi 的组件在编译阶段找不到
  私有头文件而失败。
- OpenWrt 仓库回移 [OpenWrt PR #27361](https://github.com/openwrt/openwrt/pull/27361)：
  `__mtk_ppe_check_skb()` 把条目重绑到同桶另一槽时，旧槽会继续在硬件转发而无人记录，
  teardown 只清理 `entry->hash` 指向的槽，导致该方向流量被丢弃且长时间 UDP（如
  WireGuard）无法自愈。补丁在重绑时作废旧槽，并在 teardown 清理桶内所有同五元组的
  已绑定槽。新增 pending 补丁 `736-07`，并同步调整 `797-01`、`797-02`、`967-43`、
  `967-44`、`967-53`。只影响 MT798x 的 PPE，其他 target 不受影响。
- AN7581 以太网 PCS 系列（[#27409](https://github.com/openwrt/openwrt/pull/27409)–
  [#27413](https://github.com/openwrt/openwrt/pull/27413)，新增 `620`–`628`）：
  修正 2 口控制器的 AN restart 互相干扰、2-lane TXPLL TCL 字段偏移、强制 10M 的
  link-mode 常量与 `AN_FORCE_CL37` 寄存器组（`hsgmii_an` 资源同时扩到 `0x64`）、
  RX PRCAL 改用 SDK 的 crossing search，并完整修好 in-band USXGMII 的速率自适应、
  AN 完成门控与在线重协商，链路 up 后不再脉冲 TXPCS 复位。作者在 XR1710G 上验证了
  USXGMII 2.5G/1G/10G。
- [OpenWrt PR #27405](https://github.com/openwrt/openwrt/pull/27405)：MT7996 的 NPU
  固件会清零 `0xe000` 字节的 `tx-bufid` 保留区，而 DTS 只保留 `0x6800`，启动时覆写
  `npu_ba` 的前 `0x7800` 字节。把该区扩到 `0xe000` 并把 `npu_ba` 移到 `0x90c0e000`。
- [OpenWrt PR #27406](https://github.com/openwrt/openwrt/pull/27406)：回移 EIP-93 的
  `ebc(des-eip93)` 拼写修正（backport `934`），EIP93 已由 XR1710G 补丁启用。
- [OpenWrt PR #27408](https://github.com/openwrt/openwrt/pull/27408)：RTL826x 改用
  `RTL_PHYSR` 报告协商速率，修铜口降速与 `master_slave_state` 残留（pending `745`）。
- [OpenWrt PR #27407](https://github.com/openwrt/openwrt/pull/27407)：没有
  `fw_env.config` 时 `fw_loadenv` 静默退出，消掉启动期的误导性报错。
- [OpenWrt PR #27404](https://github.com/openwrt/openwrt/pull/27404)：`AP_VLAN` 的
  forward-path 查找改用 `sta_info_get()` 限定归属，避免把硬件卸载转发路径挂到别的
  虚拟接口（mac80211 `611`）。

- [OpenWrt PR #27439](https://github.com/openwrt/openwrt/pull/27439)：为 dnsmasq 2.93
  补齐上游 `016`–`027` 共 12 个安全补丁（已随 openwrt 源码合入，仅 ImmortalWrt 副本
  仍需保留），修 DNSSEC 证明越界、SOA 数值字段未按
  RDLENGTH 校验、`relay_upstream6` 与 `send_ra_alias` 的释放后使用、TCP 父子管道竞态、
  UDP 上游套接字先 bind 再 connect（SAD DNS）、DHCPv6 tag 无限循环与 edns0 越界读；
  涉及 CVE-2026-12969、CVE-2026-133730、CVE-2026-149676 及两次 CVE-2026-4891。
  发布号改为 18。VIKINGYFY 的 dnsmasq 补丁基线不同，未应用该补丁。
- [OpenWrt PR #27435](https://github.com/openwrt/openwrt/pull/27435)：`legacy-sdcard`
  的 `check_image` 会比较镜像最后一个分区的结束位置与磁盘容量，镜像放不下时拒绝升级
  并返回 74（`--force` 无法覆盖），避免 `dd` 在磁盘末尾截断后仍继续升级、
  最后一个分区落在磁盘之外导致系统无法启动。rockchip 带有 `legacy-sdcard` feature，
  Photonicat 走该路径，因此两个 fork 都应用。

源码提交固定在 `devices.json`，设备支持和内核补丁不会跟随分支静默漂移。
Feeds 按源码中的 `feeds.conf.default` 更新，实际 feed 提交记录在 `source-versions.txt`。
因此源码固定，但不同日期的 feeds 可能不同；本配置不承诺二进制可复现。
升级源码提交时须重新检查设备 Profile、内核版本和补丁兼容性。

### ZBT Z8803BE

[默认 LAN 补丁](patches/zbt-z8803be/0001-zbt-z8803be-add-sfp-to-default-lan.patch)
将 10G SFP+ 端口 `eth2` 加入 `br-lan`，默认 LAN 端口为 `lan0 lan1 lan2 eth2`，
WAN 使用 `eth1`。固件生成默认网络配置时省略独立的 `wan_sfp` 接口。

保留配置升级时，旧的 `/etc/config/network` 会继续生效。若要切换到上述端口分配，
请在 LuCI 的「网络 → 接口」中删除仍绑定 `eth2` 的旧 `wan_sfp` 接口，
再在「设备」页编辑 `br-lan`，将 `eth2` 加入桥接端口并保存应用。

### MT7988 Cortex-A73

BPi-R4 Pro 8X 和 ZBT Z8803BE 使用 MT7988 的 Cortex-A73 核心，应用
[OpenWrt PR #27102](https://github.com/openwrt/openwrt/pull/27102) 的
`CONFIG_ARM64_ERRATUM_858921` 和 `CONFIG_ARM_ARCH_TIMER_OOL_WORKAROUND`，
规避 A73 计数器回绕时可能读到偏大值导致的极低概率系统挂死。

另应用 [OpenWrt PR #26937](https://github.com/openwrt/openwrt/pull/26937)
为每个 MT7988 PCIe host 描述 PEXTP 时钟，避免 PEXTP mux 未被启用导致的 PCIe link down。

### XR1710G

XR1710G 应用以下补丁。每周上游更新任务会在确认所选源码已包含相应修复后移除本地副本。

- [OpenWrt PR #26929](https://github.com/openwrt/openwrt/pull/26929) 按名称查找 NCT7802，避免向错误的 `hwmon` 设备写入风扇曲线。
- [OpenWrt PR #26673](https://github.com/openwrt/openwrt/pull/26673) 为 AN7581 启用内核 AES 和 GHASH 的 NEON 加速，并内置 EIP93 加密驱动。
- [OpenWrt PR #27037](https://github.com/openwrt/openwrt/pull/27037) 禁用 NCT7802 未接线的 RTD2 温度输入，避免 `temp2` 误报约 127°C。
- [OpenWrt PR #26812](https://github.com/openwrt/openwrt/pull/26812) 修正 Airoha NPU mailbox 通知顺序，并在 WLAN 初始化命令失败时重试，避免重启后 Wi-Fi 偶发无法启动。
- [OpenWrt PR #27056](https://github.com/openwrt/openwrt/pull/27056) 处理 NAND 坏块导致的 Gemtek factory DSD/EEPROM 偏移，重建无效的 factory 卷。
- [OpenWrt PR #26863](https://github.com/openwrt/openwrt/pull/26863) 为 EIP93 增加 `kmod-crypto-cbc` 依赖；EIP93 的小请求回退需要分配通用 `cbc(aes)`，缺该依赖时 AES-CBC 与 authenc IPsec 卸载不可用。

### 长时间 UDP / 硬件卸载修复

所有设备加入 [issue #17915 指定评论](https://github.com/openwrt/openwrt/issues/17915#issuecomment-6617121046)
引用的 Arnau Valls 内核补丁：
[邮件原文](https://lore.kernel.org/netfilter-devel/20261103222243.445644-1-vallsfustearnau@gmail.com/)、
[邮件镜像](https://lists.openwall.net/netdev/2026/11/03/920)。

补丁在 `FLOW_BLOCK_UNBIND` 时、解绑驱动回调前执行设备流清理、第二次 GC 与 offload flush。
代码与原邮件一致，仅调整补丁上下文行号以适配 Linux 6.18.60，放入 `generic/pending-6.18`，由正常内核补丁流程应用。
编译后还会检查实际内核源码中该代码位于驱动解绑之前。
