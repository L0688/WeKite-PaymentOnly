# WeKite Payment-Only Builder

This repository prepares the pinned WeKite source for a separate LSPosed module that registers only the feature category **红包与支付**.

## 仓库结构

- `.github/workflows/build.yml` — GitHub Actions 构建工作流
- `scripts/prepare-payment-only.py` — 裁剪/打包前处理脚本（直接从仓库读取，不再需要 zip）

## 上游源码

- Repository: https://github.com/SymonChu/WeKite
- 默认跟随上游 `master` 最新提交构建（工作流不再硬编码 commit hash）
- 需要复现固定版本时，在 **Run workflow** 的 `upstream_ref` 输入框填入 commit 或 tag，例如 v4.08 对应 `ffb3b970c86c731e38cf72f0e70b178f4d08aba5`
- Upstream license: GPL-3.0. The upstream `LICENSE` file is retained in the cloned source tree.

## Included features

The `红包与支付` category has five registered features: automatic red-packet opening, automatic transfer acceptance, historical red-packet scanning, red-packet details, and allowing receipt of self-sent red packets in private chats. The supporting `RedPacketSettings.kt` and `TransferSettings.kt` files are also checked by the patch script.

The `聊天` category additionally exposes a `视频转语音` switch. Long-press a video and choose `转语音`, then send to the current chat or select and confirm another contact or group. The module downloads uncached videos through WeChat, extracts the audio, and splits it into SILK voice messages of up to 60 seconds each. If native extraction fails, it tries the audio tracks with Android's system decoder. Canceling the recipient dialog sends nothing.

## What the patch does

- Filters the KSP-generated feature registry to the exact category `红包与支付`, while always keeping the `API` category so shared services (e.g. `WeSettingsInjector`, `WeChatInputBarApi`) stay registered and the module settings entry inside WeChat keeps working. The `VideoToVoice` chat action is explicitly kept in the registry.
- Adds the `VideoToVoice` switch under `聊天`, the `转语音` video context-menu action, automatic WeChat-internal video download for uncached videos, and a native Rust MP4-to-SILK audio extractor built on the upstream `audio_utils` decoder.
- Extends `WeMessageApi.sendVoice` to support the five-argument `VoiceLogic.setVoice` signature used by WeChat 8.0.81.
- With `红包页面详情` enabled, both WeChat 8.0.81 detail screens show `发出时间` and each claim's local date and time (`yyyy-MM-dd HH:mm:ss`). The send time comes from the original chat message's `createTime` and is hidden when the message cannot be matched to the packet. `自动领取耗时` remains a duration in milliseconds.
- Keeps supporting database/message/network/contact APIs, LSPosed entry points, Gradle modules, and submodules required by those features.
- Keeps the upstream default application ID `com.github.wekite` and the upstream `BuildConfig.TAG` (`WeKite`) unchanged; only the visible app name (`WeKite 红包与支付`) distinguishes the payment-only build.
- Keeps the upstream module settings category list and adds `红包与支付` if it is missing.
- Verifies module entry points (`MainActivity`, `SettingsActivity`, `HomePager`, `FeaturesPager`, `WeSettingsInjector`, `TransparentActivity`, `WeStartActivityApi`, `ActivityProxy`, `ModuleLoader`, `StartupAgent`, `WeLauncher`, `DexCacheManager`, `DexResolver`, `ModuleApplication`, `AndroidManifest.xml`) are intact after patching.

This is a feature-registry extraction, not a complete deletion of every unrelated upstream source file. Shared runtime and build dependencies are intentionally retained so payment features continue to compile and operate.

## 修改裁剪逻辑

裁剪逻辑直接改 `scripts/prepare-payment-only.py` 即可，提交后工作流会自动使用最新脚本，不再需要重新打包 zip。

## GitHub Actions 构建

向本仓库任意分支推送新提交时，工作流会自动构建一次，默认使用上游 `master` 的最新提交。仅推送标签不会触发构建。

如需手动构建，打开仓库的 **Actions** 标签页，选择 **Build WeKite Payment Only APKs**，点击 **Run workflow**。`upstream_ref` 留空时使用上游 `master`，也可以指定分支、commit 或 tag。

构建成功后下载 `WeKite-PaymentOnly-APKs` 产物，其中包含 standard / legacy 两个 APK 以及 `SHA256SUMS.txt`。

## Verification status

The patch script has exact-match guards and verifies the expected payment source files before changing the source. The workflow has not yet been executed successfully against this account's repository. A successful cloud build is still required, followed by installation and LSPosed/WeChat device testing.
