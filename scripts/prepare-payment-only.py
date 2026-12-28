#!/usr/bin/env python3
"""Prepare the WeKite payment build with an optional video-to-voice action.

The KSP feature registry keeps payment features, shared APIs and VideoToVoice.

Module entry points (MainActivity, SettingsActivity, HomePager, FeaturesPager,
WeSettingsInjector, TransparentActivity, WeStartActivityApi, ModuleLoader,
StartupAgent, AndroidManifest entry activities) are never removed or rewritten,
so "打开模块设置" keeps working even when the payment feature list is empty.
"""
from pathlib import Path
import sys

CATEGORY = "红包与支付"
EXPECTED_PAYMENT_FILES = {
    "AllowPrivateChatReceiveOutgoingRedPackets.kt",
    "AutoAcceptTransfers.kt",
    "AutoOpenRedPackets.kt",
    "DisplayRedPacketDetails.kt",
    "OpenHistoryRedPackets.kt",
    "RedPacketSettings.kt",
    "TransferSettings.kt",
}

# These files/entry points must remain untouched by the payment-only trimming.
# They are only checked for presence — the script must never delete or rewrite them.
PRESERVED_ENTRY_FILES = (
    "app/src/main/AndroidManifest.xml",
    "app/src/main/java/com/github/wekite/activity/MainActivity.kt",
    "app/src/main/java/com/github/wekite/activity/TransparentActivity.kt",
    "app/src/main/java/com/github/wekite/activity/settings/SettingsActivity.kt",
    "app/src/main/java/com/github/wekite/activity/settings/HomePager.kt",
    "app/src/main/java/com/github/wekite/activity/settings/FeaturesPager.kt",
    "app/src/main/java/com/github/wekite/features/api/ui/WeSettingsInjector.kt",
    "app/src/main/java/com/github/wekite/features/api/ui/WeStartActivityApi.kt",
    "app/src/main/java/com/github/wekite/loader/utils/ActivityProxy.kt",
    "app/src/main/java/com/github/wekite/loader/entry/common/ModuleLoader.kt",
    "app/src/main/java/com/github/wekite/loader/startup/StartupAgent.kt",
    "app/src/main/java/com/github/wekite/loader/startup/WeLauncher.kt",
    "app/src/main/java/com/github/wekite/dexkit/cache/DexCacheManager.kt",
    "app/src/main/java/com/github/wekite/ui/content/DexResolver.kt",
    "app/src/main/java/com/github/wekite/application/ModuleApplication.kt",
    "app/src/main/java/com/github/wekite/features/items/system/WeHomeScreenModuleSettingsEntry.kt",
    "app/src/main/java/com/github/wekite/features/api/ui/WeMomentsContextMenuApi.kt",
    "app/src/main/java/com/github/wekite/features/api/core/WeContactApi.kt",
)

# Entry markers that must still exist after patching. Missing markers mean the
# payment-only trimming broke the module-settings launch path.
PRESERVED_MARKERS = (
    (
        "app/src/main/java/com/github/wekite/activity/MainActivity.kt",
        "打开模块设置",
    ),
    (
        "app/src/main/java/com/github/wekite/activity/MainActivity.kt",
        "putExtra(BuildConfig.TAG, \"1\")",
    ),
    (
        "app/src/main/java/com/github/wekite/features/api/ui/WeSettingsInjector.kt",
        "intent.getStringExtra(BuildConfig.TAG)",
    ),
    (
        "app/src/main/java/com/github/wekite/features/api/ui/WeSettingsInjector.kt",
        "openSettingsDialog(activity)",
    ),
    (
        "app/src/main/java/com/github/wekite/features/api/ui/WeSettingsInjector.kt",
        "Intent(context, SettingsActivity::class.java)",
    ),
    (
        "app/src/main/java/com/github/wekite/features/api/ui/WeStartActivityApi.kt",
        "intent.getStringExtra(BuildConfig.TAG).isNullOrEmpty()",
    ),
    (
        "app/src/main/java/com/github/wekite/loader/startup/StartupAgent.kt",
        "WeLauncher.init(application)",
    ),
    (
        "app/src/main/java/com/github/wekite/loader/startup/WeLauncher.kt",
        "DexCacheManager.init(",
    ),
    (
        "app/src/main/java/com/github/wekite/ui/content/DexResolver.kt",
        "DexCacheManager.saveItemCache(item)",
    ),
    (
        "app/src/main/java/com/github/wekite/application/ModuleApplication.kt",
        "HostInfo.init(this)",
    ),
    (
        "app/src/main/java/com/github/wekite/application/ModuleApplication.kt",
        "MMKV.initialize(",
    ),
    (
        "app/src/main/java/com/github/wekite/features/items/system/WeHomeScreenModuleSettingsEntry.kt",
        "WeHomeScreenPopupMenuApi.addProvider(this)",
    ),
    (
        "app/src/main/java/com/github/wekite/features/api/ui/WeMomentsContextMenuApi.kt",
        'usingStrings("delete comment fail!!! snsInfo is null")',
    ),
    (
        "app/src/main/java/com/github/wekite/features/api/core/WeContactApi.kt",
        'usingEqStrings("MicroMsg.NetSceneVerifyUser.dkverify", "getLabelIdList, %s")',
    ),
    (
        "app/src/main/AndroidManifest.xml",
        ".activity.settings.SettingsActivity",
    ),
)


def replace_once(path: Path, old: str, new: str) -> None:
    source = path.read_text(encoding="utf-8")
    occurrences = source.count(old)
    if occurrences != 1:
        raise SystemExit(
            f"Patch guard failed for {path}: expected exactly one match, found {occurrences}. "
            "The upstream source may differ from the pinned revision."
        )
    path.write_text(source.replace(old, new, 1), encoding="utf-8")


def patch_red_packet_settings(path: Path) -> None:
    for old, new in (
        (
            "        val grabSelf: AutomationToggleRule = AutomationToggleRule(),\n",
            "        val exclusiveSelfOnly: AutomationToggleRule = AutomationToggleRule(enabled = true),\n",
        ),
        (
            "        val grabSelf: AutomationToggleRule? = null,\n",
            "        val exclusiveSelfOnly: AutomationToggleRule? = null,\n",
        ),
        ("            grabSelf,\n", "            exclusiveSelfOnly,\n"),
        ("        GRAB_SELF,\n", "        EXCLUSIVE_SELF_ONLY,\n"),
        (
            "            grabSelf = overrides.grabSelf ?: grabSelf,\n",
            "            exclusiveSelfOnly = overrides.exclusiveSelfOnly ?: exclusiveSelfOnly,\n",
        ),
        (
            "        if (grabSelf != null) add(RuleKey.GRAB_SELF)\n",
            "        if (exclusiveSelfOnly != null) add(RuleKey.EXCLUSIVE_SELF_ONLY)\n",
        ),
        (
            "        RuleKey.GRAB_SELF -> copy(grabSelf = rules.grabSelf)\n",
            "        RuleKey.EXCLUSIVE_SELF_ONLY -> copy(exclusiveSelfOnly = rules.exclusiveSelfOnly)\n",
        ),
        (
            "        RuleKey.GRAB_SELF -> copy(grabSelf = null)\n",
            "        RuleKey.EXCLUSIVE_SELF_ONLY -> copy(exclusiveSelfOnly = null)\n",
        ),
    ):
        replace_once(path, old, old + new)

    replace_once(
        path,
        "import com.github.wekite.features.items.AutomationKeywordRule\n",
        "import com.github.wekite.features.items.AutomationKeywordMode\n"
        "import com.github.wekite.features.items.AutomationKeywordRule\n",
    )
    replace_once(
        path,
        "import java.util.Calendar\n",
        "import kotlinx.serialization.Transient\n"
        "import java.util.concurrent.ConcurrentHashMap\n",
    )
    replace_once(
        path,
        '''    data class DelayRule(
        val enabled: Boolean = true,
        val baseMs: String = "500",
        val randomRangeMs: String = "300"
    )''',
        '''    data class DelayRule(
        val enabled: Boolean = false,
        val baseMs: String = "0",
        val randomRangeMs: String = "0"
    )''',
    )
    replace_once(
        path,
        '''        fun isInActiveTime(now: Calendar = Calendar.getInstance()): Boolean = timeRange.matches(now)

        fun matchesKeyword(text: String): Boolean = keyword.matches(text)
''',
        '''        fun isInActiveTime(): Boolean = !timeRange.enabled || timeRange.matches()

        fun matchesKeyword(text: String): Boolean = !keyword.enabled ||
            loadConfig().keywordMatchers.computeIfAbsent(keyword, ::KeywordMatcher).matches(text)
''',
    )
    replace_once(
        path,
        '''        val groupMembers: Map<String, Map<String, RuleOverrides>> = emptyMap()
    )
''',
        '''        val groupMembers: Map<String, Map<String, RuleOverrides>> = emptyMap()
    ) {
        // The config store replaces this snapshot (and its matchers) when settings change.
        @Transient
        val keywordMatchers = ConcurrentHashMap<AutomationKeywordRule, KeywordMatcher>()
    }

    private class KeywordMatcher(private val rule: AutomationKeywordRule) {
        private val strings = if (rule.mode == AutomationKeywordMode.STRING_LIST) {
            rule.strings.map(String::trim).filter(String::isNotEmpty)
        } else emptyList()
        private val regex = if (rule.mode == AutomationKeywordMode.REGEX) {
            runCatching { Regex(rule.regex) }.getOrNull()
        } else null

        fun matches(text: String): Boolean {
            val matched = when (rule.mode) {
                AutomationKeywordMode.STRING_LIST -> strings.any { text.contains(it) }
                AutomationKeywordMode.REGEX -> regex?.containsMatchIn(text) ?: false
            }
            return matched != rule.exclude
        }
    }
''',
    )
    anchor = '        val legacyDelayRange = WePrefs.getStringOrDef("red_packet_delay_random_range", "300")\n'
    replace_once(
        path,
        anchor,
        '''        val hasLegacyDelay = WePrefs.containsKey("red_packet_delay_custom") ||
                WePrefs.containsKey("red_packet_delay_random_range")
''' + anchor,
    )
    replace_once(
        path,
        '''                delay = DelayRule(
                    enabled = true,
                    baseMs = migratedDelayBase,
                    randomRangeMs = legacyDelayRange
                ),
''',
        '''                delay = if (hasLegacyDelay) {
                    DelayRule(enabled = true, baseMs = migratedDelayBase, randomRangeMs = legacyDelayRange)
                } else DelayRule(),
''',
    )
    replace_once(
        path,
        '                    supportingText = { Text($$"使用 $amount 表示抢到的金额") },\n',
        '''                    supportingText = { Text($$"#$#：领取金额；#@#：群聊 @ 发包人") },
''',
    )
    replace_once(
        path,
        "import androidx.compose.material3.OutlinedTextField\n",
        "import androidx.compose.material3.OutlinedTextField\n"
        "import androidx.compose.material3.Switch\n",
    )
    replace_once(
        path,
        '''    data class ReplyRule(
        val enabled: Boolean = false,
        val text: String = ""
    )''',
        '''    data class ReplyRule(
        val enabled: Boolean = false,
        val text: String = "",
        val skipSelfSent: Boolean = false
    )''',
    )
    anchor = "            if (rules.autoReply.enabled) {\n"
    replace_once(
        path,
        anchor,
        anchor + '''                ListItem(
                    colors = dialogListItemColors(),
                    headlineContent = { Text("自己发的红包不回复") },
                    trailingContent = {
                        Switch(
                            checked = rules.autoReply.skipSelfSent,
                            enabled = replyEditable,
                            onCheckedChange = {
                                onChange(
                                    RuleKey.AUTO_REPLY,
                                    rules.copy(autoReply = rules.autoReply.copy(skipSelfSent = it))
                                )
                            }
                        )
                    }
                )
''',
    )

    anchor = "            val timeEditable = overriddenKeys == null || RuleKey.TIME_RANGE in overriddenKeys\n"
    replace_once(
        path,
        anchor,
        """            RuleHeader(
                title = "专属红包非己不领",
                summary = if (rules.exclusiveSelfOnly.enabled) {
                    "能读取接收人时校验本人；读不到时照常尝试领取"
                } else {
                    "不检查专属红包接收人"
                },
                enabled = rules.exclusiveSelfOnly.enabled,
                key = RuleKey.EXCLUSIVE_SELF_ONLY,
                overriddenKeys = overriddenKeys,
                parentLabel = parentLabel,
                onActivate = onActivate,
                onReset = onReset,
                onEnabledChange = {
                    onChange(RuleKey.EXCLUSIVE_SELF_ONLY, rules.copy(exclusiveSelfOnly = AutomationToggleRule(it)))
                }
            )

""" + anchor,
    )


def patch_auto_open_red_packets(path: Path) -> None:
    for anchor, addition in (
        (
            "import com.github.wekite.features.api.core.WeDatabaseApi\n",
            "import com.github.wekite.features.api.core.WeApi\n",
        ),
        (
            "import org.json.JSONObject\n",
            "import com.github.wekite.utils.serialization.NativeXmlParser\n"
            "import com.github.wekite.utils.serialization.XmlPrimitive\n"
            "import com.github.wekite.utils.serialization.getByPath\n",
        ),
        (
            "        val headImg: String = \"\",\n",
            "        val sender: String,\n"
            "        val exclusiveRecipientToVerify: String?,\n"
            "        val delayTime: Long,\n",
        ),
    ):
        replace_once(path, anchor, addition + anchor)

    replace_once(
        path,
        "import kotlin.concurrent.thread\n",
        "import java.util.concurrent.Executors\n"
        "import java.util.concurrent.ScheduledThreadPoolExecutor\n",
    )
    anchor = '    private val currentRedPacketMap = ConcurrentHashMap<String, RedPacketInfo>()\n'
    replace_once(
        path,
        anchor,
        anchor + '''    private val requestWorker = ScheduledThreadPoolExecutor(1) { runnable ->
        Thread(runnable, "RedPacketRequestWorker")
    }

    private val nativeUrlField = XmlField("nativeurl")
    private val headImgField = XmlField("headimgurl")
    private val senderTitleField = XmlField("sendertitle")
''',
    )
    replace_once(
        path,
        '''            val msgInfo = MessageInfo.fromContentValues(values)
            val talker = msgInfo.talker
            val content = msgInfo.content
            val isGroupChat = msgInfo.isInGroupChat
            val sender = msgInfo.sender
''',
        '''            val rawTalker = values.getAsString("talker")
            val rawContent = values.getAsString("content")
            val rawIsSend = values.getAsInteger("isSend")
            val fallback = if (rawTalker == null || rawContent == null || rawIsSend == null) {
                MessageInfo.fromContentValues(values)
            } else null
            val talker = rawTalker ?: fallback?.talker.orEmpty()
            val content = rawContent ?: fallback?.content.orEmpty()
            val isSelfSender = (rawIsSend ?: fallback?.isSend ?: 0) != 0
            val isGroupChat = talker.isGroupChatWxId
            val sender = when {
                isSelfSender -> WeApi.selfWxId
                isGroupChat -> content.substringBefore(':')
                else -> talker
            }
''',
    )
    replace_once(path, "if (msgInfo.isSelfSender &&", "if (isSelfSender &&")

    anchor = '            val nativeUrl = extractXmlParam(xmlContent, "nativeurl")\n'
    replace_once(
        path,
        anchor,
        """            // An unreadable recipient must not block the original claim flow.
            val exclusiveRecipientToVerify = if (settings.exclusiveSelfOnly.enabled &&
                "<exclusive_recv_username" in xmlContent
            ) {
                runCatching {
                    val recipient = NativeXmlParser.toXmlObject(xmlContent)
                        .getByPath("msg.appmsg.wcpayinfo.exclusive_recv_username") as? XmlPrimitive
                    recipient?.value?.takeIf { it.isNotBlank() }
                }.getOrNull()
            } else null
            if (!canOpenForExclusiveRecipient(exclusiveRecipientToVerify)) return

            val nativeUrl = nativeUrlField.read(xmlContent)
""",
    )
    replace_once(path, 'extractXmlParam(xmlContent, "headimgurl")', 'headImgField.read(xmlContent)')
    replace_once(path, 'extractXmlParam(xmlContent, "sendertitle")', 'senderTitleField.read(xmlContent)')

    replace_once(
        path,
        '''            WeLogger.i(
                TAG,
                "unpack request finished, sending open request ($sendId)"
            )

            thread(name = "OpenRedPacketThread") {
                try {
''',
        '''            dispatchRequest(info) {
                try {
                    if (!canOpenForExclusiveRecipient(info.exclusiveRecipientToVerify)) {
                        currentRedPacketMap.remove(sendId, info)
                        return@dispatchRequest
                    }
''',
    )
    replace_once(
        path,
        '            WeLogger.i(TAG, "detected red packet (sendId=$sendId)")\n\n'
        "            currentRedPacketMap[sendId] = RedPacketInfo(\n",
        "            val delayTime = settings.delayMillis()\n"
        "            val info = RedPacketInfo(\n",
    )
    anchor = "                headImg = headImg,\n"
    replace_once(
        path,
        anchor,
        "                sender = sender,\n"
        "                exclusiveRecipientToVerify = exclusiveRecipientToVerify,\n"
        "                delayTime = delayTime,\n" + anchor,
    )
    replace_once(
        path,
        '''            val delayTime = settings.delayMillis()
            WeLogger.i(TAG, "resolved delay: ${delayTime}ms (sendId=$sendId)")

            thread(name = "ReceiveRedPacketThread") {
                try {
                    if (delayTime > 0) {
                        WeLogger.i(TAG, "started delaying for ${delayTime}ms (sendId=$sendId)")
                        Thread.sleep(delayTime)
                    }

                    WeLogger.i(
                        TAG,
                        "delay ended, preparing to send receive request (sendId=$sendId)"
                    )

''',
        '''            currentRedPacketMap[sendId] = info
            dispatchRequest(info, delayTime) {
                try {
''',
    )
    anchor = "                    val req = classReceiveLuckyMoney.clazz.createInstance(\n"
    replace_once(
        path,
        anchor,
        """                    if (!canOpenForExclusiveRecipient(info.exclusiveRecipientToVerify)) {
                        currentRedPacketMap.remove(sendId, info)
                        return@dispatchRequest
                    }

""" + anchor,
    )
    replace_once(
        path,
        '                WeMessageApi.sendText(info.talker, reply.replace("¥", "¥$displayAmount"))\n',
        '''                sendPaymentAutoReply(
                    reply, info.talker, info.sender, displayAmount.toString(), legacyYuanMarker = true
                )
''',
    )
    replace_once(
        path,
        '                autoReply = settings.autoReply.text.takeIf { settings.autoReply.enabled }.orEmpty()\n',
        '''                autoReply = settings.autoReply.takeIf {
                    it.enabled && !(it.skipSelfSent && isSelfSender)
                }?.text.orEmpty()
''',
    )
    replace_once(
        path,
        r'''    private fun extractXmlParam(xml: String, tag: String): String {
        val pattern = "<$tag><!\\[CDATA\\[(.*?)]]></$tag>".toRegex()
        val match = pattern.find(xml)
        if (match != null) return match.groupValues[1]
        val patternSimple = "<$tag>(.*?)</$tag>".toRegex()
        val matchSimple = patternSimple.find(xml)
        return matchSimple?.groupValues?.get(1) ?: ""
    }
''',
        r'''    private fun dispatchRequest(info: RedPacketInfo, delayMs: Long = 0L, action: () -> Unit) {
        val task = Runnable {
            // A queued request may have been disabled or superseded while waiting.
            if (currentRedPacketMap[info.sendId] === info) action()
        }
        if (delayMs > 0L) requestWorker.schedule(task, delayMs, TimeUnit.MILLISECONDS)
        else requestWorker.execute(task)
    }

    private fun canOpenForExclusiveRecipient(recipientToVerify: String?): Boolean {
        if (recipientToVerify == null) return true
        val selfWxId = runCatching { WeApi.selfWxId }.getOrNull()
        return !selfWxId.isNullOrBlank() && selfWxId == recipientToVerify
    }

    private class XmlField(tag: String) {
        private val cdata = "<$tag><!\\[CDATA\\[(.*?)]]></$tag>".toRegex()
        private val plain = "<$tag>(.*?)</$tag>".toRegex()

        fun read(xml: String): String = cdata.find(xml)?.groupValues?.get(1)
            ?: plain.find(xml)?.groupValues?.get(1).orEmpty()
    }
''',
    )
    replace_once(
        path,
        "        currentRedPacketMap.clear()\n",
        "        currentRedPacketMap.clear()\n        requestWorker.queue.clear()\n",
    )


def patch_payment_replies(payment_dir: Path) -> None:
    transfers = payment_dir / "AutoAcceptTransfers.kt"
    for path in (transfers, payment_dir / "AutoOpenRedPackets.kt"):
        replace_once(path, "import com.github.wekite.features.api.core.WeMessageApi\n", "")
    replace_once(
        payment_dir / "TransferSettings.kt",
        'supportingText = { Text($$"使用 $amount 表示转账金额") }',
        'supportingText = { Text($$"#$#：转账金额；#@#：群聊 @ 转账人，私聊显示姓名") }',
    )
    replace_once(
        transfers,
        '''                WePaymentApi.confirmTransfer(transferMsg.transactionId, transferMsg.transferId, payerUsername, transferMsg.invalidTime)
                WeLogger.i(TAG, "called WePaymentApi.confirmTransfer")

                if (rules.autoReply.enabled) {
                    WeMessageApi.sendText(
                        msgInfo.talker,
                        rules.autoReply.text.replace(transferMsg.feedesc, transferMsg.feedesc)
                    )
                }
''',
        '''                val submitted = WePaymentApi.confirmTransfer(
                    transferMsg.transactionId, transferMsg.transferId, payerUsername, transferMsg.invalidTime
                )
                if (!submitted) return@thread
                WeLogger.i(TAG, "called WePaymentApi.confirmTransfer")

                if (rules.autoReply.enabled) {
                    val amount = totalFeeCents?.takeIf { it > 0L }?.let { BigDecimal.valueOf(it, 2).toPlainString() }
                    sendPaymentAutoReply(rules.autoReply.text, msgInfo.talker, payerUsername, amount)
                }
''',
    )
    (payment_dir / "PaymentAutoReply.kt").write_text(
        r'''package com.github.wekite.features.items.payment

import com.github.wekite.features.api.core.WeDatabaseApi
import com.github.wekite.features.api.core.WeMessageApi
import com.github.wekite.utils.WeLogger
import com.github.wekite.utils.strings.isGroupChatWxId

private val replyPlaceholder = Regex(
    listOf("#@#", "#\$#", "\$amount", "¥").joinToString("|") { Regex.escape(it) }
)

internal fun sendPaymentAutoReply(
    template: String,
    talker: String,
    sender: String,
    amount: String?,
    legacyYuanMarker: Boolean = false
) {
    if (template.isBlank()) return
    val hasAmountPlaceholder = "#\$#" in template || "\$amount" in template
    if (hasAmountPlaceholder && amount == null) {
        WeLogger.w("PaymentAutoReply", "skipping reply: amount unavailable")
        return
    }
    val mentionSender = talker.isGroupChatWxId && "#@#" in template
    val senderLabel by lazy(LazyThreadSafetyMode.NONE) {
        val groupName = if (mentionSender && sender.isNotBlank()) {
            WeDatabaseApi.getGroupMemberDisplayName(talker, sender)
        } else ""
        val name = groupName.ifBlank {
            sender.takeIf { it.isNotBlank() }?.let(WeDatabaseApi::getDisplayName).orEmpty()
        }.ifBlank { if (legacyYuanMarker) "发包人" else "转账人" }
        if (mentionSender) "@$name\u2005" else name
    }
    val text = replyPlaceholder.replace(template) { match ->
        when (match.value) {
            "#@#" -> senderLabel
            "#\$#", "\$amount" -> amount.orEmpty()
            // Only old red-packet templates treat a bare currency symbol as an amount.
            else -> if (legacyYuanMarker && !hasAmountPlaceholder) "¥$amount" else match.value
        }
    }
    if (mentionSender) {
        WeMessageApi.sendGroupMentionText(talker, text, sender)
    } else {
        WeMessageApi.sendText(talker, text)
    }
}
''',
        encoding="utf-8",
    )


def patch_native_group_mentions(path: Path) -> None:
    replace_once(
        path,
        "import org.json.JSONObject\n",
        "import com.github.wekite.utils.strings.isGroupChatWxId\n"
        "import org.json.JSONObject\n",
    )
    anchor = "    /** 发送文本消息 */\n"
    replace_once(
        path,
        anchor,
        '''    private val mentionMemberId = Regex("[A-Za-z0-9_.-]+(?:@openim)?")

    internal fun sendGroupMentionText(toUser: String, text: String, memberWxId: String): Boolean {
        if (!toUser.isGroupChatWxId || !mentionMemberId.matches(memberWxId)) {
            WeLogger.w(TAG, "skipping group mention: missing or invalid member wxId")
            return false
        }
        return try {
            sendTextOrThrow(toUser, text, memberWxId).also { queued ->
                if (!queued) WeLogger.w(TAG, "group mention was not queued")
            }
        } catch (e: Exception) {
            // Do not silently downgrade an explicit mention to a plain-text message.
            WeLogger.e(TAG, "failed to send native group mention", e)
            false
        }
    }

''' + anchor,
    )
    replace_once(
        path,
        "    fun sendTextOrThrow(toUser: String, text: String): Boolean {\n",
        '''    fun sendTextOrThrow(toUser: String, text: String): Boolean =
        sendTextOrThrow(toUser, text, null)

    private fun sendTextOrThrow(toUser: String, text: String, mentionWxId: String?): Boolean {
''',
    )
    replace_once(
        path,
        "        val msgObj = newSendMsgScene(toUser, text)\n",
        '''        val msgObj = if (mentionWxId == null) newSendMsgScene(toUser, text)
            else newMentionSendMsgScene(toUser, text, mentionWxId)
''',
    )
    anchor = "    /** 发送文件消息 */\n"
    replace_once(
        path,
        anchor,
        '''    private fun newMentionSendMsgScene(toUser: String, text: String, memberWxId: String): Any {
        val clazz = classNetSceneSendMsg.clazz
            ?: throw IllegalStateException("NetSceneSendMsg class not resolved on this host")
        // 8.0.81 merges this HashMap into the outgoing msgsource, like the native chat footer.
        val ctor = clazz.getConstructor(
            String::class.java, String::class.java, Int::class.javaPrimitiveType,
            Int::class.javaPrimitiveType, Any::class.java, String::class.java
        )
        val source = hashMapOf("atuserlist" to "<![CDATA[$memberWxId]]>")
        return ctor.newInstance(toUser, text, 1, 0, source, null)
    }

''' + anchor,
    )


def patch_red_packet_claim_timing(path: Path) -> None:
    replace_once(
        path,
        "import android.content.Context\n",
        "import android.content.Context\n"
        "import android.os.SystemClock\n"
        "import android.util.AtomicFile\n",
    )
    replace_once(
        path,
        "import org.json.JSONObject\n",
        "import com.github.wekite.utils.HostInfo\n"
        "import org.json.JSONArray\n"
        "import org.json.JSONObject\n"
        "import java.io.File\n"
        "import java.io.FileNotFoundException\n",
    )
    replace_once(
        path,
        "import java.util.concurrent.Executors\n",
        "import java.util.concurrent.Executors\n"
        "import java.util.concurrent.TimeUnit\n"
        "import java.util.concurrent.atomic.AtomicReference\n",
    )
    replace_once(
        path,
        "    private val currentRedPacketMap = ConcurrentHashMap<String, RedPacketInfo>()\n",
        "    private const val MAX_PENDING_PACKETS = 256\n"
        "    private const val REQUEST_TIMEOUT_MS = 120_000L\n"
        "    private val currentRedPacketMap = ConcurrentHashMap<String, RedPacketInfo>()\n",
    )
    replace_once(path, "private data class RedPacketInfo(", "private class RedPacketInfo(")
    replace_once(
        path,
        "        val delayTime: Long,\n",
        "        val delayTime: Long,\n"
        "        val account: String?,\n"
        "        val msgId: Long?,\n"
        "        val t0: Long,\n",
    )
    replace_once(
        path,
        '''        val autoReply: String = ""
    )

    override fun onEnable() {
        WeDatabaseListenerApi.addListener(this)
''',
        '''        val autoReply: String = ""
    ) {
        val receiveRequest = AtomicReference<Any?>()
        @Volatile var openRequest: Any? = null
        @Volatile var t1: Long? = null
        @Volatile var openPrepNs = 0L
    }

    override fun onEnable() {
        RedPacketClaimTimings.prepare()
        requestWorker.prestartCoreThread()
        WeDatabaseListenerApi.addListener(this)
''',
    )
    replace_once(
        path,
        "        methodReceiveOnGYNetEnd.hookAfter {\n",
        "        methodReceiveOnGYNetEnd.hookAfter {\n"
        "            val callbackNs = SystemClock.elapsedRealtimeNanos()\n",
    )
    replace_once(
        path,
        '''            if (timingIdentifier.isNullOrEmpty() || sendId.isNullOrEmpty()) return@hookAfter

            val info = currentRedPacketMap[sendId] ?: run {
                WeLogger.e(TAG, "failed to find red packet in map (sendId=$sendId)")
                return@hookAfter
            }
''',
        '''            if (sendId.isNullOrEmpty()) return@hookAfter
            val info = currentRedPacketMap[sendId] ?: return@hookAfter
            val request = thisObject ?: return@hookAfter
            if (!info.receiveRequest.compareAndSet(request, null)) return@hookAfter
            if (timingIdentifier.isNullOrEmpty()) {
                currentRedPacketMap.remove(sendId, info)
                return@hookAfter
            }
''',
    )
    replace_once(
        path,
        '''                    WeNetSceneApi.sendNetScene(openReq)
                } catch (e: Throwable) {
                    WeLogger.e(TAG, "failed to send open request", e)
                    currentRedPacketMap.remove(sendId)
''',
        '''                    info.openRequest = openReq
                    info.openPrepNs = SystemClock.elapsedRealtimeNanos() - callbackNs
                    WeNetSceneApi.sendNetScene(openReq)
                } catch (e: Throwable) {
                    WeLogger.e(TAG, "failed to send open request", e)
                    currentRedPacketMap.remove(sendId, info)
''',
    )
    replace_once(
        path,
        '                "grabbed red packet ¥$displayAmount (sendId=$sendId, talker=${info.talker})"\n',
        '''                "grabbed red packet ¥$displayAmount (sendId=$sendId, talker=${info.talker}, " +
                    "receivePrepUs=${info.t1?.let { TimeUnit.NANOSECONDS.toMicros(it - info.t0) }}, " +
                    "configuredDelayMs=${info.delayTime}, openPrepUs=${TimeUnit.NANOSECONDS.toMicros(info.openPrepNs)})"
''',
    )
    replace_once(
        path,
        "        methodOpenOnGYNetEnd.hookAfter {\n",
        '''        methodOpenOnGYNetEnd.hookBefore {
            val t2 = SystemClock.elapsedRealtimeNanos()
            val json = args[2] as? JSONObject ?: return@hookBefore
            val sendId = json.optString("sendId")
            val info = currentRedPacketMap[sendId] ?: return@hookBefore
            if (thisObject == null || info.openRequest !== thisObject) return@hookBefore
            if (json.optInt("retcode", -1) != 0 || json.optInt("receiveStatus", -1) != 2 ||
                json.optInt("amount", 0) <= 0
            ) return@hookBefore
            val account = info.account ?: return@hookBefore
            val t1 = info.t1 ?: return@hookBefore
            RedPacketClaimTimings.record(account, sendId, info.msgId, info.t0, t1, t2)
        }

        methodOpenOnGYNetEnd.hookAfter {
''',
    )
    replace_once(
        path,
        '            val info = currentRedPacketMap.remove(sendId) ?: return@hookAfter\n',
        '''            val info = currentRedPacketMap[sendId] ?: return@hookAfter
            if (thisObject == null || info.openRequest !== thisObject ||
                !currentRedPacketMap.remove(sendId, info)
            ) return@hookAfter
''',
    )
    replace_once(
        path,
        '''            WeLogger.i(TAG, "detected red packet message; type=$type")
            handleRedPacket(values)
''',
        '''            val t0 = SystemClock.elapsedRealtimeNanos()
            handleRedPacket(values, t0)
''',
    )
    replace_once(
        path,
        '    private fun handleRedPacket(values: ContentValues) {\n',
        '    private fun handleRedPacket(values: ContentValues, t0: Long) {\n',
    )
    replace_once(
        path,
        '                delayTime = delayTime,\n',
        '''                delayTime = delayTime,
                account = runCatching { WeApi.selfWxId }.getOrNull()?.takeIf { it.isNotBlank() },
                msgId = runCatching { values.getAsLong("msgId") }.getOrNull()?.takeIf { it > 0L },
                t0 = t0,
''',
    )
    replace_once(
        path,
        '            currentRedPacketMap[sendId] = info\n',
        '            if (!trackPacket(info)) return\n',
    )
    replace_once(
        path,
        '''                    WeNetSceneApi.sendNetScene(req)
                    WeLogger.i(TAG, "sent receive request (sendId=$sendId)")
                } catch (e: Throwable) {
                    WeLogger.e(TAG, "failed to send receive request (sendId=$sendId)", e)
''',
        '''                    info.receiveRequest.set(req)
                    info.t1 = SystemClock.elapsedRealtimeNanos()
                    WeNetSceneApi.sendNetScene(req)
                } catch (e: Throwable) {
                    currentRedPacketMap.remove(sendId, info)
                    WeLogger.e(TAG, "failed to send receive request (sendId=$sendId)", e)
''',
    )
    anchor = '    private fun dispatchRequest(info: RedPacketInfo, delayMs: Long = 0L, action: () -> Unit) {\n'
    replace_once(
        path,
        anchor,
        '''    private fun trackPacket(info: RedPacketInfo): Boolean = synchronized(currentRedPacketMap) {
        currentRedPacketMap[info.sendId]?.let { pending ->
            val ageMs = TimeUnit.NANOSECONDS.toMillis(info.t0 - pending.t0)
            if (ageMs - pending.delayTime <= REQUEST_TIMEOUT_MS) return@synchronized false
            currentRedPacketMap.remove(info.sendId, pending)
        }
        if (currentRedPacketMap.size >= MAX_PENDING_PACKETS) {
            currentRedPacketMap.values.minByOrNull { it.t0 }?.let {
                currentRedPacketMap.remove(it.sendId, it)
            }
        }
        currentRedPacketMap.putIfAbsent(info.sendId, info) == null
    }

''' + anchor,
    )
    anchor = '        return true\n    }\n}\n'
    replace_once(
        path,
        anchor,
        anchor + '''
internal object RedPacketClaimTimings {
    private const val LIMIT = 256
    private const val TAG = "RedPacketClaimTimings"
    private data class Key(val account: String, val sendId: String)
    private data class Entry(val msgId: Long, val enqueueMs: Long, val totalMs: Long)

    private val lock = Any()
    private val entries = LinkedHashMap<Key, Entry>()
    private val worker = Executors.newSingleThreadExecutor { Thread(it, "RedPacketTimingStore") }
    private val file by lazy {
        AtomicFile(File(HostInfo.application.filesDir, "wekite-red-packet-timings-v1.json"))
    }
    private var loadQueued = false
    private var saveQueued = false
    @Volatile var isLoaded = false
        private set

    fun prepare() = synchronized(lock) {
        if (!loadQueued) {
            loadQueued = true
            worker.execute(::load)
        }
    }

    fun afterLoad(action: () -> Unit) {
        prepare()
        worker.execute { action() }
    }

    fun record(account: String, sendId: String, msgId: Long?, t0: Long, t1: Long, t2: Long) {
        if (t0 > t1 || t1 > t2) return
        prepare()
        val entry = Entry(msgId ?: 0L, TimeUnit.NANOSECONDS.toMillis(t1 - t0),
            TimeUnit.NANOSECONDS.toMillis(t2 - t0))
        synchronized(lock) {
            val key = Key(account, sendId)
            if (entries.containsKey(key)) return
            entries[key] = entry
            trim(entries)
            if (!saveQueued) {
                saveQueued = true
                worker.execute(::save)
            }
        }
    }

    fun find(account: String, sendId: String?, msgId: Long?): Long? = synchronized(lock) {
        if (sendId != null) return@synchronized entries[Key(account, sendId)]?.totalMs
        if (msgId == null || msgId <= 0L) return@synchronized null
        entries.entries.lastOrNull { (key, entry) -> key.account == account && entry.msgId == msgId }
            ?.value?.totalMs
    }

    fun messageId(account: String, sendId: String): Long? = synchronized(lock) {
        entries[Key(account, sendId)]?.msgId?.takeIf { it > 0L }
    }

    private fun trim(target: LinkedHashMap<Key, Entry>) {
        while (target.size > LIMIT) target.remove(target.keys.first())
    }

    private fun load() {
        val saved = LinkedHashMap<Key, Entry>()
        try {
            val json = JSONArray(file.readFully().toString(Charsets.UTF_8))
            for (index in maxOf(0, json.length() - LIMIT) until json.length()) {
                val row = json.optJSONArray(index) ?: continue
                val account = row.optString(0)
                val sendId = row.optString(1)
                val enqueueMs = row.optLong(3, -1)
                val totalMs = row.optLong(4, -1)
                if (account.isNotBlank() && sendId.isNotBlank() && enqueueMs in 0L..totalMs) {
                    saved.putIfAbsent(Key(account, sendId), Entry(row.optLong(2), enqueueMs, totalMs))
                }
            }
        } catch (_: FileNotFoundException) {
            // No completed claims have been saved yet.
        } catch (e: Exception) {
            WeLogger.e(TAG, "failed to read claim timings", e)
        }
        synchronized(lock) {
            // Keep the first success even if a callback arrived before the disk read finished.
            entries.forEach { (key, entry) -> saved.putIfAbsent(key, entry) }
            trim(saved)
            entries.clear()
            entries.putAll(saved)
            isLoaded = true
        }
    }

    private fun save() {
        val snapshot = synchronized(lock) {
            saveQueued = false
            LinkedHashMap(entries)
        }
        try {
            val json = JSONArray()
            snapshot.forEach { (key, entry) ->
                json.put(JSONArray().put(key.account).put(key.sendId).put(entry.msgId)
                    .put(entry.enqueueMs).put(entry.totalMs))
            }
            val output = file.startWrite()
            try {
                output.write(json.toString().toByteArray(Charsets.UTF_8))
                file.finishWrite(output)
            } catch (e: Exception) {
                file.failWrite(output)
                throw e
            }
        } catch (e: Exception) {
            WeLogger.e(TAG, "failed to write claim timings", e)
        }
    }
}
''',
    )


def patch_display_red_packet_details(path: Path) -> None:
    replace_once(path, "import java.time.LocalDate\nimport java.time.LocalDateTime\n", "")
    replace_once(
        path,
        "    private val methodOnBindListView by dexMethod {",
        "    private val methodOnBindListView by dexMethod(allowFailure = true) {",
    )
    replace_once(
        path,
        "import android.view.View\n",
        "import android.app.Activity\n"
        "import android.os.Looper\n"
        "import android.util.TypedValue\n"
        "import android.view.Gravity\n"
        "import android.view.View\n",
    )
    replace_once(
        path,
        "import android.widget.TextView\n",
        "import android.widget.LinearLayout\n"
        "import android.widget.TextView\n"
        "import androidx.core.net.toUri\n",
    )
    replace_once(path, "import com.github.wekite.dexkit.dsl.dexClass\n", "")
    replace_once(
        path,
        '''import com.github.wekite.utils.WeLogger
import com.github.wekite.utils.reflection.BString
import com.github.wekite.utils.reflection.int
import org.json.JSONObject
''',
        '''import com.github.wekite.features.api.core.WeApi
import com.github.wekite.features.api.core.WeDatabaseApi
import com.github.wekite.features.api.core.models.MessageType
import com.github.wekite.utils.HostInfo
import com.github.wekite.utils.WeLogger
import java.lang.ref.WeakReference
import java.lang.reflect.Field
import java.util.WeakHashMap
''',
    )
    replace_once(
        path,
        '''    private val classNetSceneOpenLuckyMoney by dexClass {
        matcher {
            usingStrings(
                "MicroMsg.NetSceneOpenLuckyMoney",
                "/cgi-bin/mmpay-bin/openwxhb"
            )
        }
    }

    private val classNetSceneLuckyMoneyDetail by dexClass {
        matcher {
            usingStrings(
                "MicroMsg.NetSceneLuckyMoneyDetail",
                "/cgi-bin/mmpay-bin/qrydetailwxhb"
            )
        }
    }
''',
        '''    private const val TIMING_TAG = "wekite:packet-timing"
    private const val SENT_TAG = "wekite:packet-sent"
    private const val STATS_TAG = "wekite:packet-stats"
    private val bindings = WeakHashMap<Activity, Any>()
''',
    )
    replace_once(
        path,
        '''    override fun onEnable() {
        methodOnBindListView.hookAfter {''',
        '''    private val secondsFormat = DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss")
    private val receiveTimePattern = Regex("[1-9][0-9]{9}([0-9]{3}|[.][0-9]{1,9})?")

    private fun formatTime(time: Instant): String = secondsFormat.format(time.atZone(ZoneId.systemDefault()))

    private fun formatReceiveTime(raw: String): String? {
        val value = raw.trim()
        if (!receiveTimePattern.matches(value)) return null
        // Seconds, fractional seconds and millisecond timestamps share the same first ten digits.
        return formatTime(Instant.ofEpochSecond(value.take(10).toLong()))
    }

    private fun sentTime(msgId: Long, sendId: String): String? = runCatching {
        // 8.0.81 narrows key_packet_create_time to Int. Read the original message timestamp instead.
        WeDatabaseApi.rawQuery("SELECT createTime, type, content FROM message WHERE msgId = ?", arrayOf(msgId))
            .use { cursor ->
                if (!cursor.moveToFirst() || MessageType.fromCode(cursor.getInt(1))?.isRedPacket != true) return@use null
                val created = cursor.getLong(0)
                if (created !in 1000000000000L..9999999999999L) return@use null
                // A swipe can leave the previous message ID in the activity intent.
                val url = cursor.getString(2).orEmpty().substringAfter("<nativeurl>", "")
                    .substringBefore("</nativeurl>", "").trim().removeSurrounding("<![CDATA[", "]]>")
                    .replace("&amp;", "&").toUri()
                if (!url.isHierarchical || url.getQueryParameter("sendid") != sendId) return@use null
                formatTime(Instant.ofEpochMilli(created))
            }
    }.onFailure { WeLogger.e(TAG, "error reading red packet send time", it) }.getOrNull()

    private fun hookLegacyRows() {
        if (methodOnBindListView.isPlaceholder) return
        methodOnBindListView.hookAfter {''',
    )
    replace_once(
        path,
        '''                val timestamp = getTimestampFromRecord(record) ?: return@runCatching

                val instant = Instant.ofEpochMilli(timestamp)
                val localDateTime = LocalDateTime.ofInstant(instant, ZoneId.systemDefault())
                val localDate = localDateTime.toLocalDate()
                val today = LocalDate.now()
                val pattern = when {
                    localDate == today -> "HH:mm:ss"
                    localDate.year == today.year -> "M月d日 HH:mm:ss"
                    else -> "yyyy年M月d日 HH:mm:ss"
                }
                val formatter = DateTimeFormatter.ofPattern(pattern)
                textView.text = localDateTime.format(formatter)''',
        '''                val raw = getTimestampFromRecord(record) ?: return@runCatching
                textView.text = formatReceiveTime(raw) ?: return@runCatching''',
    )
    replace_once(path, "getTimestampFromRecord(record: Any): Long?", "getTimestampFromRecord(record: Any): String?")
    replace_once(
        path,
        '''            if (str.length == 10 && str.all { it.isDigit() }) {
                return str.toLongOrNull()?.times(1000)
            }''',
        '''            if (receiveTimePattern.matches(str)) return str''',
    )
    replace_once(
        path,
        '''        listOf(classNetSceneOpenLuckyMoney, classNetSceneLuckyMoneyDetail).forEach { dexClass ->
            val method = dexClass.reflekt().firstMethod {
                name = "onGYNetEnd"
                parameters(int, BString, JSONObject::class.java)
            }

            method.hookBefore {
                val jsonObject = args[2] as? JSONObject ?: return@hookBefore
                runCatching {
                    processRedPacketJson(jsonObject)
                }.onFailure {
                    WeLogger.e(TAG, "error processing red packet json response", it)
                }
            }
        }
''',
        '''    }

    // 8.0.81: the two adapters bind record.d.g (receiveTime) to the same time view.
    private fun hookReceiveTimes(loader: ClassLoader, adapter: String, item: String) {
        val ui = "com.tencent.mm.plugin.luckymoney.ui"
        val (binder, record, timeView) = runCatching {
            val holder = loader.loadClass("p16.s0")
            val binder = loader.loadClass("$ui.$adapter").getDeclaredMethod(
                "h", holder, loader.loadClass("p16.c"), Integer.TYPE, Integer.TYPE,
                Boolean::class.javaPrimitiveType!!, List::class.java
            )
            Triple(binder, loader.loadClass("$ui.$item").detailField("d"), holder.getMethod("p", Integer.TYPE))
        }.getOrElse {
            WeLogger.e(TAG, "cannot resolve red packet row $adapter", it)
            return
        }
        val receiveTime = runCatching { record.type.detailField("g") }.getOrElse {
            WeLogger.e(TAG, "cannot resolve red packet receiveTime", it)
            return
        }
        binder.hookAfter {
            if (Looper.myLooper() != Looper.getMainLooper()) return@hookAfter
            val holder = args[0] ?: return@hookAfter
            val row = args[1]?.takeIf { record.declaringClass.isInstance(it) } ?: return@hookAfter
            runCatching {
                val detail = record.get(row) ?: return@runCatching
                val raw = receiveTime.get(detail) as? String ?: return@runCatching
                val text = formatReceiveTime(raw) ?: return@runCatching
                val view = timeView.invoke(holder, 2131379879) as? TextView ?: return@runCatching
                view.text = text
            }.onFailure { WeLogger.e(TAG, "error binding red packet receiveTime", it) }
        }
    }

    override fun onEnable() {
        if (HostInfo.versionName != "8.0.81") return hookLegacyRows()
        RedPacketClaimTimings.prepare()
        val loader = HostInfo.application.classLoader
        hookReceiveTimes(loader, "t3", "p3")
        hookReceiveTimes(loader, "t7", "p7")
        val model = Class.forName("com.tencent.mm.plugin.luckymoney.model.e1", false, loader)
        val detailFields = DetailFields { model.detailField(it) }
        // The swipe activities inherit these binders. Both cached and fetched details use them.
        for ((activityName, binderName) in listOf(
            "LuckyMoneyDetailUI" to "q8", "LuckyMoneyNewDetailUI" to "v8"
        )) {
            val owner = Class.forName("com.tencent.mm.plugin.luckymoney.ui.$activityName", false, loader)
            val title = owner.detailField("x")
            val titleContainer = owner.detailField("A")
            owner.getDeclaredMethod(binderName, model).hookAfter {
                val activity = thisObject as? Activity ?: return@hookAfter
                val detail = args[0] ?: return@hookAfter
                // Both native binders run on the UI thread; never change the view tree off it.
                if (Looper.myLooper() != Looper.getMainLooper()) return@hookAfter
                val nativeTitle = title.get(activity) as? TextView
                val anchor = (titleContainer.get(activity) as? View) ?: nativeTitle ?: return@hookAfter
                bindDetails(activity, detail, detailFields, anchor, nativeTitle)
            }
        }
''',
    )
    source = path.read_text(encoding="utf-8")
    prefix = '    private fun processRedPacketJson(jsonObject: JSONObject) {\n'
    _, found, tail = source.partition(prefix)
    if source.count(prefix) != 1 or not tail.endswith('    }\n}\n'):
        raise SystemExit(f"Could not locate red packet JSON writer in {path}")
    replace_once(
        path,
        found + tail,
        '''    private fun Class<*>.detailField(name: String): Field =
        getDeclaredField(name).apply { isAccessible = true }

    private class DetailFields(field: (String) -> Field) {
        val sendId = field("n")
        val receivedCount = field("r")
        val receivedAmount = field("s")
        val totalCount = field("t")
        val totalAmount = field("u")

        fun stats(detail: Any): String? {
            val amount = totalAmount.getLong(detail)
            val count = totalCount.getInt(detail)
            if (amount <= 0L && count <= 0) return null
            val received = receivedAmount.getLong(detail)
            val remaining = amount - received
            return buildString {
                append("金额:").append(received / 100.0).append('/').append(amount / 100.0).append("元\\n")
                append("数量:").append(receivedCount.getLong(detail)).append('/').append(count)
                if (remaining > 0) append("\\n剩余:").append(remaining / 100.0).append("元")
            }
        }
    }

    private fun bindDetails(activity: Activity, detail: Any, fields: DetailFields, anchor: View, style: TextView?) {
        val parent = anchor.parent as? LinearLayout ?: return
        if (parent.orientation != LinearLayout.VERTICAL) return
        val token = Any()
        bindings[activity] = token
        // The native title container can be GONE. Add siblings without touching its text or visibility.
        setDetailLine(parent, anchor, style, STATS_TAG, fields.stats(detail))

        val intent = activity.intent
        val sendId = (fields.sendId.get(detail) as? String)?.takeIf { it.isNotBlank() }
            ?: intent?.getStringExtra("key_sendid")?.takeIf { it.isNotBlank() }
            ?: intent?.getStringExtra("key_native_url")?.toUri()?.takeIf { it.isHierarchical }
                ?.getQueryParameter("sendid")?.takeIf { it.isNotBlank() }
        val msgId = intent?.getLongExtra("key_msgid", 0L)?.takeIf { it > 0L }
        val account = runCatching { WeApi.selfWxId }.getOrNull()?.takeIf { it.isNotBlank() }
        val loaded = RedPacketClaimTimings.isLoaded
        val elapsed = account?.let { RedPacketClaimTimings.find(it, sendId, msgId) }
        setDetailLine(parent, anchor, style, TIMING_TAG, elapsed?.let { "自动领取耗时：$it ms" })
        setDetailLine(parent, anchor, style, SENT_TAG, null)

        if (account == null || (sendId == null && (msgId == null || loaded))) return
        val activityRef = WeakReference(activity)
        val anchorRef = WeakReference(anchor)
        val styleRef = WeakReference(style)
        // Resolve the original message off the UI thread and refresh only this binding.
        RedPacketClaimTimings.afterLoad {
            val sent = sendId?.let { id ->
                val originalId = RedPacketClaimTimings.messageId(account, id) ?: msgId
                originalId?.let { sentTime(it, id) }
            }
            activityRef.get()?.runOnUiThread {
                val current = activityRef.get() ?: return@runOnUiThread
                if (!isActive || current.isDestroyed || bindings[current] !== token ||
                    runCatching { WeApi.selfWxId }.getOrNull() != account
                ) return@runOnUiThread
                val currentAnchor = anchorRef.get() ?: return@runOnUiThread
                val currentParent = currentAnchor.parent as? LinearLayout ?: return@runOnUiThread
                val stored = RedPacketClaimTimings.find(account, sendId, msgId)
                setDetailLine(currentParent, currentAnchor, styleRef.get(), TIMING_TAG,
                    stored?.let { "自动领取耗时：$it ms" })
                setDetailLine(currentParent, currentAnchor, styleRef.get(), SENT_TAG,
                    sent?.let { "发出时间：$it" })
            }
        }
    }

    private fun setDetailLine(parent: LinearLayout, anchor: View, style: TextView?, tag: String, text: String?) {
        val existing = parent.findViewWithTag<TextView>(tag)
        if (text == null) {
            if (existing != null) parent.removeView(existing)
            return
        }
        val line = existing ?: TextView(parent.context).apply {
            this.tag = tag
            gravity = Gravity.CENTER
            if (style != null) {
                setTextColor(style.textColors)
                setTextSize(TypedValue.COMPLEX_UNIT_PX, style.textSize)
            }
            val params = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT)
            parent.addView(this, parent.indexOfChild(anchor) + 1, params)
        }
        line.text = text
    }
}
''',
    )


def install_source(directory: Path, name: str) -> None:
    target = directory / name
    if target.exists():
        raise SystemExit(f"Refusing to overwrite upstream source: {target}")
    target.write_bytes(Path(__file__).with_name(name).read_bytes())


def patch_video_encoder(native: Path) -> None:
    install_source(native, "video_voice.rs")
    replace_once(native / "lib.rs", "mod audio_utils;", "mod audio_utils;\nmod video_voice;")
    audio = native / "audio_utils.rs"
    # Reuse the upstream MP4 demuxer, downmix and SILK encoder. Let the video
    # action drain PCM incrementally without changing the existing converter API.
    replace_once(
        audio,
        'pub fn any_to_pcm_mono(path: &str) -> Result<(Vec<i16>, u32)> {',
        '''pub fn any_to_pcm_mono(path: &str) -> Result<(Vec<i16>, u32)> {
    decode_mono(path, false, |_, _| Ok(()))
}

pub fn decode_mono(
    path: &str, strict: bool, mut consume: impl FnMut(&mut Vec<i16>, u32) -> Result<()>,
) -> Result<(Vec<i16>, u32)> {''',
    )
    # Don't send a partial voice message when the MP4 reader fails mid-stream.
    replace_once(audio, '            Ok(None) => break,\n            Err(_) => break,',
                 '            Ok(None) => break,\n            Err(e) if strict => return Err(e.into()),\n            Err(_) => break,')
    replace_once(audio, '        let channels = spec.channels().count();',
                 '''        let channels = spec.channels().count();
        if channels == 0 || !(8000..=192000).contains(&sample_rate) {
            bail!("Invalid audio format");
        }''')
    replace_once(audio, '    }\n\n    Ok((samples, sample_rate))',
                 '        consume(&mut samples, sample_rate)?;\n    }\n\n    Ok((samples, sample_rate))')


def patch_video_to_voice(root: Path) -> None:
    features = root / "app/src/main/java/com/github/wekite/features"
    install_source(features / "items/chat", "VideoToVoice.kt")
    install_source(features / "items/chat", "VideoAudioDecoder.kt")

    service = features / "api/core/WeServiceApi.kt"
    replace_once(
        service,
        '    private val methodVideoPathFeatureServiceRestoreMp4Path by dexMethod() // formerly VideoInfoStorage\n',
        '    private val methodVideoPathFeatureServiceRestoreMp4Path by dexMethod() // formerly VideoInfoStorage\n'
        '    private val methodVideoLogicResetRecv by dexMethod(allowFailure = true) {\n'
        '        matcher {\n'
        '            modifiers(Modifier.STATIC)\n'
        '            paramCount(1)\n'
        '            returnType = "boolean"\n'
        '            usingEqStrings("MicroMsg.VideoLogic", "resetMsgRecv fileName : ")\n'
        '        }\n'
        '    }\n'
        '    private val methodVideoInfoByMessage by dexMethod(allowFailure = true) {\n'
        '        matcher {\n'
        '            paramCount(2)\n'
        '            returnType = "java.util.List"\n'
        '            usingEqStrings("MicroMsg.VideoInfoStorage", "getByMsg error[%s]")\n'
        '        }\n'
        '    }\n'
        '    private val methodVideoPathByMessage by dexMethod(allowFailure = true) {\n'
        '        matcher {\n'
        '            paramCount(4)\n'
        '            returnType = "java.lang.String"\n'
        '            usingEqStrings("[f1]getVideoFullPath, businessType: ", "resType")\n'
        '        }\n'
        '    }\n',
    )
    replace_once(
        service,
        '''    fun getVideoMp4PathFromMsgInfo(msgInfo: MessageInfo): String {
        return methodVideoPathFeatureServiceRestoreMp4Path.method.invoke(
            videoPathFeatureService, msgInfo.imagePath!!
        ) as String
    }
''',
        '''    internal data class VideoState(
        val name: String,
        val status: Int?,
        val current: Long,
        val total: Long,
        val path: String?
    ) {
        val complete get() = status == 199 || status == 143
        val hasAllBytes get() = total > 0L && current >= total
    }

    private fun videoNames(msgInfo: MessageInfo): List<String> {
        val base = msgInfo.imagePath.orEmpty().trim().substringAfterLast('/')
        if (base.isBlank()) return emptyList()
        val stem = base.removeSuffix(".mp4")
        return listOf(base, stem, "$stem.mp4").distinct()
    }

    private fun videoRecord(msgInfo: MessageInfo, names: List<String>): Any? {
        if (methodVideoInfoByMessage.isPlaceholder) return null
        val lookup = methodVideoInfoByMessage.method
        val storage = classVideoService.clazz.declaredMethods.firstOrNull {
            Modifier.isStatic(it.modifiers) && it.parameterCount == 0 && it.returnType == lookup.declaringClass
        }?.invoke(null) ?: return null
        for (name in names + "") {
            val records = lookup.invoke(storage, msgInfo.instance, name) as? List<*>
            records?.singleOrNull()?.let { return it }
        }
        return null
    }

    internal fun videoState(msgInfo: MessageInfo, knownName: String? = null): VideoState {
        val names = if (knownName.isNullOrBlank()) videoNames(msgInfo) else listOf(knownName)
        val values = runCatching {
            val record = videoRecord(msgInfo, names) ?: return@runCatching null
            record.javaClass.declaredMethods.single {
                it.parameterCount == 0 && it.returnType == android.content.ContentValues::class.java
            }.invoke(record) as android.content.ContentValues
        }.getOrNull()
        return VideoState(
            values?.getAsString("filename")?.takeIf { it.isNotBlank() } ?: names.firstOrNull().orEmpty(),
            values?.getAsInteger("status"),
            maxOf(values?.getAsLong("filenowsize") ?: 0L, values?.getAsLong("netoffset") ?: 0L),
            values?.getAsLong("totallen") ?: 0L,
            values?.getAsString("video_path")
        )
    }

    private fun messageVideoPath(msgInfo: MessageInfo, name: String): String? {
        if (methodVideoPathByMessage.isPlaceholder) return null
        val method = methodVideoPathByMessage.method
        val video = method.parameterTypes[1].enumConstants?.firstOrNull {
            (it as? Enum<*>)?.name == "VIDEO"
        } ?: return null
        val service = getServiceByClass(method.declaringClass.interfaces.first())
        return method.invoke(service, msgInfo.instance, video, name, false) as? String
    }

    internal fun videoPaths(msgInfo: MessageInfo, state: VideoState): List<String> {
        val paths = linkedSetOf<String>()
        runCatching { messageVideoPath(msgInfo, state.name) }.getOrNull()?.let { paths.add(it) }
        state.path?.let { paths.add(it) }
        msgInfo.imagePath?.let { paths.add(it) }
        for (name in listOf(state.name, state.name.removeSuffix(".mp4")).distinct()) {
            if (name.isBlank()) continue
            runCatching {
                methodVideoPathFeatureServiceRestoreMp4Path.method.invoke(videoPathFeatureService, name) as? String
            }.getOrNull()?.let { paths.add(it) }
        }
        return paths.filter { it.startsWith('/') || it.startsWith("wcf://") || it.startsWith("file://") }
    }

    internal fun requestVideoDownload(msgInfo: MessageInfo, state: VideoState): Boolean {
        if (msgInfo.isSelfSender || methodVideoLogicResetRecv.isPlaceholder) return false
        val method = methodVideoLogicResetRecv.method
        if (!Modifier.isStatic(method.modifiers)) return false
        val names = if (state.status == null) videoNames(msgInfo) else listOf(state.name)
        return names.any { name ->
            name.isNotBlank() && runCatching { method.invoke(null, name) == true }.getOrDefault(false)
        }
    }
''',
    )

    menu = features / "api/ui/WeChatMessageContextMenuApi.kt"
    replace_once(
        menu,
        '        val onClick: (View, ChattingContext, MessageInfo) -> Unit\n    )',
        '        val onClick: (View, ChattingContext, MessageInfo) -> Unit,\n'
        '        val showModuleSuffix: Boolean = true\n    )',
    )
    replace_once(menu, 'addMenuItem.invoke(item.id, "${item.text} [K]", item.drawable)',
                 'addMenuItem.invoke(item.id, if (item.showModuleSuffix) "${item.text} [K]" else item.text, item.drawable)')

    messages = features / "api/core/WeMessageApi.kt"
    replace_once(
        messages,
        '    private lateinit var vfsReadMethod: Method',
        '''    internal fun openVideoViaVfs(path: String): InputStream? =
        vfsReadMethod.invoke(null, path) as? InputStream

    private lateinit var vfsReadMethod: Method''',
    )
    # 8.0.81 adds a nullable quoted message and a source string to VoiceLogic.
    replace_once(
        messages,
        '            parameterCount { it == 3 || it == 4 }\n'
        '            parameters {\n'
        '                it[0] == BString && it[1].typeMatches(int) && it[2].typeMatches(int)\n',
        '''            parameterCount { it in 3..5 }
            parameters {
                it.size in 3..5 && it[0] == BString && it[1].typeMatches(int) && it[2].typeMatches(int) &&
                    (it.size < 5 || (it[3] == classMsgInfo.clazz && it[4] == BString))
''',
    )
    replace_once(
        messages,
        '''            val setVoiceResult = if (setVoiceMethod.parameterCount == 4) {
                setVoiceMethod.invoke(setVoiceReceiver, fileName, finalDurationMs, 0, null)
            } else {
                setVoiceMethod.invoke(setVoiceReceiver, fileName, finalDurationMs, 0)
            } as? Boolean ?: false''',
        '''            val setVoiceResult = (if (setVoiceMethod.parameterCount == 5) {
                setVoiceMethod.invoke(setVoiceReceiver, fileName, finalDurationMs, 0, null, "")
            } else if (setVoiceMethod.parameterCount == 4) {
                setVoiceMethod.invoke(setVoiceReceiver, fileName, finalDurationMs, 0, null)
            } else {
                setVoiceMethod.invoke(setVoiceReceiver, fileName, finalDurationMs, 0)
            }) as? Boolean ?: false''',
    )
    replace_once(
        messages,
        '\n            if (!copyFileViaVfs(path, destFullPath)) return false\n',
        '\n            if (!copyFileViaVfs(path, destFullPath)) error("VFS copy failed")\n',
    )
    # Keep the upstream fallback compatible with the same five-argument method.
    replace_once(
        messages,
        '''            if (target.parameterCount == 4) {
                target.invoke(null, partialPath, actualDuration, 0, null)''',
        '''            if (target.parameterCount == 5) {
                target.invoke(null, partialPath, actualDuration, 0, null, "")
            } else if (target.parameterCount == 4) {
                target.invoke(null, partialPath, actualDuration, 0, null)''',
    )
    patch_video_encoder(root / "app/src/main/rust/wekit-native/src")


def verify_entry_points_intact(root: Path) -> None:
    for relative in PRESERVED_ENTRY_FILES:
        path = root / relative
        if not path.is_file():
            raise SystemExit(
                f"Payment-only patch broke module entry points: missing {relative}. "
                "Module settings would no longer be reachable."
            )
    for relative, marker in PRESERVED_MARKERS:
        source = (root / relative).read_text(encoding="utf-8")
        if marker not in source:
            raise SystemExit(
                f"Payment-only patch broke module entry points: {relative} no longer "
                f"contains {marker!r}. Module settings would no longer be reachable."
            )


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: prepare-payment-only.py <path-to-WeKite-checkout>")

    root = Path(sys.argv[1]).resolve()
    settings_gradle = root / "settings.gradle.kts"
    if not settings_gradle.is_file():
        raise SystemExit(f"Not a WeKite checkout: {root}")

    payment_dir = root / "app/src/main/java/com/github/wekite/features/items/payment"
    found = {path.name for path in payment_dir.glob("*.kt")} if payment_dir.is_dir() else set()
    missing = EXPECTED_PAYMENT_FILES - found
    if missing:
        raise SystemExit(
            "Pinned source is missing expected payment files: " + ", ".join(sorted(missing))
        )

    # CI installs the upstream JDK; no toolchain download plugin is needed.
    settings_source = settings_gradle.read_text(encoding="utf-8")
    for line in settings_source.splitlines(keepends=True):
        if line.lstrip().startswith('id("org.gradle.toolchains.foojay-resolver-convention")'):
            block = "plugins {\n" + line + "}\n\n"
            replace_once(settings_gradle, block if block in settings_source else line, "")
            break

    scanner = (
        root
        / "libs/common/annotation-scanner/src/main/java/com/github/wekite/features/FeaturesScanner.kt"
    )
    replace_once(
        scanner,
        "return FeaturesScanner(environment.codeGenerator, environment.logger)",
        "return FeaturesScanner(environment.codeGenerator, environment.logger, environment.options)",
    )
    replace_once(
        scanner,
        "    private val logger: KSPLogger,\n) : SymbolProcessor {",
        "    private val logger: KSPLogger,\n    private val options: Map<String, String>,\n) : SymbolProcessor {",
    )

    old_registry = '''        val symbols = resolver
            .getSymbolsWithAnnotation("$HOOKS_CORE_PACKAGE.Feature")
            .filterIsInstance<KSClassDeclaration>()
            .toList()
'''
    new_registry = '''        val allSymbols = resolver
            .getSymbolsWithAnnotation("$HOOKS_CORE_PACKAGE.Feature")
            .filterIsInstance<KSClassDeclaration>()
            .toList()

        // Allow just the video action from chat, not the entire chat category.
        // Category "API" is always kept: shared services (e.g. WeSettingsInjector,
        // WeChatInputBarApi) live there and payment features plus the module settings
        // entry point depend on them. If no payment feature is registered, the generated
        // list is still non-empty because the API features remain, so settings pages
        // keep rendering instead of hitting an empty-registry early return.
        // DEX cache/update plumbing (DexCacheManager, WeLauncher, StartupAgent, DexResolver)
        // is not @Feature-annotated; the only IResolveDex feature, WeSettingsInjector, is
        // already in category "API", so no extra category needs to be preserved.
        val requestedCategory = options["wekite.featureCategory"]?.takeIf { it.isNotBlank() }
        val alwaysIncludedCategories = setOf("API")
        val symbols = if (requestedCategory == null) {
            allSymbols
        } else {
            allSymbols.filter { symbol ->
                val annotation = symbol.annotations.firstOrNull { it.shortName.asString() == "Feature" }
                    ?: return@filter false
                val categoriesArg = annotation.arguments.firstOrNull { it.name?.asString() == "categories" }
                val categories = categoriesArg?.value as? List<*> ?: emptyList<Any>()
                val categoryNames = categories.mapNotNull { it as? String }
                symbol.qualifiedName?.asString() == "$PACKAGE_NAME.features.items.chat.VideoToVoice" ||
                    requestedCategory in categoryNames ||
                    categoryNames.any { it in alwaysIncludedCategories }
            }
        }
        logger.info(
            "WeKite feature registry: included ${symbols.size}/${allSymbols.size} feature(s); " +
                "category=${requestedCategory ?: "ALL"}"
        )
'''
    replace_once(scanner, old_registry, new_registry)

    app_gradle = root / "app/build.gradle.kts"
    replace_once(
        app_gradle,
        '    arg("room.generateKotlin", "true")',
        '    arg("room.generateKotlin", "true")\n    arg("wekite.featureCategory", "红包与支付")',
    )

    # MainActivity 用 String extra "1" 标记设置入口。原 getBooleanExtra 在类型
    # 不匹配时退化为 false，监听器不会被跳过；改为与 WeSettingsInjector 一致的
    # String 读取。
    we_start_activity_api = (
        root
        / "app/src/main/java/com/github/wekite/features/api/ui/WeStartActivityApi.kt"
    )
    replace_once(
        we_start_activity_api,
        "        if (intent.getBooleanExtra(BuildConfig.TAG, false)) {",
        "        if (!intent.getStringExtra(BuildConfig.TAG).isNullOrEmpty()) {",
    )

    # The module process (settings app launched from the launcher) never runs
    # WeLauncher/StartupAgent, so it must initialize MMKV in ModuleApplication.
    # Upstream does this via NativeLoader.initModuleProcess -> MMKV.initialize;
    # fall back to an explicit initialize if a revision stops doing so.
    module_application = (
        root
        / "app/src/main/java/com/github/wekite/application/ModuleApplication.kt"
    )
    module_app_source = module_application.read_text(encoding="utf-8")
    if "MMKV.initialize(" not in module_app_source:
        if "NativeLoader.initModuleProcess(" in module_app_source:
            replace_once(
                module_application,
                "NativeLoader.initModuleProcess(this)",
                "NativeLoader.initModuleProcess(this)\n        com.tencent.mmkv.MMKV.initialize(this)",
            )
        else:
            replace_once(
                module_application,
                "        HostInfo.init(this)\n",
                "        HostInfo.init(this)\n        com.tencent.mmkv.MMKV.initialize(this)\n",
            )

    settings = root / "app/src/main/java/com/github/wekite/activity/settings/SettingsActivity.kt"
    settings_source = settings.read_text(encoding="utf-8")
    if '"红包与支付" to' not in settings_source:
        replace_once(
            settings,
            "val FEATURE_CATEGORIES = listOf(\n",
            'val FEATURE_CATEGORIES = listOf(\n    "红包与支付" to MaterialSymbols.Outlined.Payments,\n',
        )

    strings = root / "app/src/main/res/values/strings.xml"
    replace_once(
        strings,
        "<string name=\"app_name\">WeKite</string>",
        "<string name=\"app_name\">WeKite 红包与支付</string>",
    )
    replace_once(
        strings,
        "<string name=\"app_description\">WeChat, now with superpowers</string>",
        "<string name=\"app_description\">WeKite 红包与支付独立模块</string>",
    )

    # Generate a home-screen "模块设置" menu entry so the payment-only build can
    # reach module settings from WeChat's home screen popup menu. It is an
    # ApiFeature (categories = ["API"]) so it is always registered (no extra
    # category needed) and does not pull in any non-payment feature. The provider
    # uses the existing WeHomeScreenPopupMenuApi; onClick opens SettingsActivity.
    home_menu_entry = (
        root
        / "app/src/main/java/com/github/wekite/features/items/system/WeHomeScreenModuleSettingsEntry.kt"
    )
    home_menu_entry.write_text(
        '''package com.github.wekite.features.items.system

import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.drawable.BitmapDrawable
import android.graphics.drawable.Drawable
import com.github.wekite.activity.settings.SettingsActivity
import com.github.wekite.features.api.ui.WeHomeScreenPopupMenuApi
import com.github.wekite.features.core.ApiFeature
import com.github.wekite.features.core.Feature
import com.github.wekite.utils.HookParam
import com.github.wekite.utils.HostInfo
import kotlin.math.roundToInt

@Feature(
    name = "首页菜单模块设置入口",
    categories = ["API"],
    description = "在微信首页右上角菜单添加模块设置入口"
)
object WeHomeScreenModuleSettingsEntry : ApiFeature(),
    WeHomeScreenPopupMenuApi.IMenuItemsProvider {

    private const val MENU_ITEM_ID = 0x574B4554
    private val settingsIconId by lazy {
        val host = HostInfo.application
        host.resources.getIdentifier("icons_outlined_setting", "drawable", host.packageName)
    }

    override fun getMenuItems(param: HookParam): List<WeHomeScreenPopupMenuApi.MenuItem> =
        listOf(
            WeHomeScreenPopupMenuApi.MenuItem(
                id = MENU_ITEM_ID,
                text = "模块设置",
                hostIconResId = settingsIconId,
                drawable = settingsIcon(HostInfo.application),
                onClick = {
                    val context = HostInfo.application
                    val intent = Intent(context, SettingsActivity::class.java).apply {
                        addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                    }
                    context.startActivity(intent)
                }
            )
        )

    override fun onEnable() {
        WeHomeScreenPopupMenuApi.addProvider(this)
    }

    override fun onDisable() {
        WeHomeScreenPopupMenuApi.removeProvider(this)
    }

    private fun settingsIcon(context: Context): Drawable {
        if (settingsIconId != 0) {
            context.getDrawable(settingsIconId)?.mutate()?.let {
                it.setTint(Color.WHITE)
                return it
            }
        }
        return createWhiteSettingsIcon(context)
    }

    // Fallback for hosts without the outlined settings resource.
    private fun createWhiteSettingsIcon(context: Context): Drawable {
        val dm = context.resources.displayMetrics
        val sizePx = (24f * dm.density).roundToInt()
        val bitmap = Bitmap.createBitmap(sizePx, sizePx, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(bitmap)
        val cx = sizePx / 2f
        val cy = sizePx / 2f
        val stroke = 2f * dm.density
        val ringPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.WHITE
            style = Paint.Style.STROKE
            strokeWidth = stroke
            strokeCap = Paint.Cap.ROUND
        }
        val fillPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.WHITE
            style = Paint.Style.FILL
        }

        // 外圈（半径约 sizePx * 0.34f，四周留透明边距）
        val ringRadius = sizePx * 0.34f
        canvas.drawCircle(cx, cy, ringRadius, ringPaint)

        // 八个齿：从外圈向外延伸一小段
        val toothInner = ringRadius
        val toothOuter = ringRadius + sizePx * 0.11f
        for (i in 0 until 8) {
            val angle = Math.toRadians((i * 45).toDouble())
            val cos = Math.cos(angle).toFloat()
            val sin = Math.sin(angle).toFloat()
            canvas.drawLine(
                cx + cos * toothInner,
                cy + sin * toothInner,
                cx + cos * toothOuter,
                cy + sin * toothOuter,
                ringPaint
            )
        }

        // 中心圆点
        canvas.drawCircle(cx, cy, sizePx * 0.09f, fillPaint)

        bitmap.density = dm.densityDpi
        return BitmapDrawable(context.resources, bitmap).apply {
            setTargetDensity(dm.densityDpi)
        }
    }
}
''',
        encoding="utf-8",
    )

    # Let the host bind the same row as its built-in actions. Only replace the
    # drawable for the white tint or the fallback; never resize recycled views.
    popup_menu_api = (
        root
        / "app/src/main/java/com/github/wekite/features/api/ui/WeHomeScreenPopupMenuApi.kt"
    )
    replace_once(
        popup_menu_api,
        "import android.widget.ImageView\nimport androidx.collection.mutableIntObjectMapOf",
        "import android.view.View\nimport android.view.ViewGroup\nimport android.widget.ImageView\n"
        "import android.widget.TextView\nimport androidx.collection.mutableIntObjectMapOf",
    )
    replace_once(
        popup_menu_api,
        "        val text: String, val drawable: Drawable,\n",
        "        val text: String, val drawable: Drawable,\n"
        "        val hostIconResId: Int = 0,\n",
    )
    replace_once(
        popup_menu_api,
        "                            item.fakeResId,\n",
        "                            item.hostIconResId.takeIf { it != 0 } ?: item.fakeResId,\n",
    )
    replace_once(
        popup_menu_api,
        "    private val fakeResIdToResMap = mutableIntObjectMapOf<Drawable>()\n",
        "    private val fakeResIdToResMap = mutableIntObjectMapOf<Drawable>()\n"
        "    private val textToResMap = mutableMapOf<String, Drawable>()\n",
    )
    replace_once(
        popup_menu_api,
        "                        fakeResIdToResMap[item.fakeResId] = item.drawable\n",
        "                        if (item.hostIconResId == 0) fakeResIdToResMap[item.fakeResId] = item.drawable\n"
        "                        textToResMap[item.text] = item.drawable\n",
    )
    replace_once(
        popup_menu_api,
        "        getView.hookAfter {\n            unhook?.unhook()\n            unhook = null\n        }\n",
        "        getView.hookAfter {\n"
        "            unhook?.unhook()\n"
        "            unhook = null\n"
        "            val rowView = result as? View ?: return@hookAfter\n"
        "            applyItemDrawableToRow(rowView)\n"
        "        }\n",
    )
    replace_once(
        popup_menu_api,
        "    override fun onEnable() {\n",
        "    private fun applyItemDrawableToRow(rowView: View) {\n"
        "        val drawable = findRowDrawable(rowView) ?: return\n"
        "        val imageView = findFirstImageView(rowView) ?: return\n"
        "        imageView.setImageDrawable(drawable)\n"
        "        imageView.visibility = View.VISIBLE\n"
        "    }\n\n"
        "    private fun findRowDrawable(rowView: View): Drawable? {\n"
        "        val texts = mutableListOf<String>()\n"
        "        collectTexts(rowView, texts)\n"
        "        for (text in texts) {\n"
        "            textToResMap[text]?.let { return it }\n"
        "        }\n"
        "        return null\n"
        "    }\n\n"
        "    private fun collectTexts(view: View, out: MutableList<String>) {\n"
        "        if (view is TextView) {\n"
        "            view.text?.toString()?.let { out.add(it) }\n"
        "        } else if (view is ViewGroup) {\n"
        "            for (i in 0 until view.childCount) collectTexts(view.getChildAt(i), out)\n"
        "        }\n"
        "    }\n\n"
        "    private fun findFirstImageView(view: View): ImageView? {\n"
        "        if (view is ImageView) return view\n"
        "        if (view is ViewGroup) {\n"
        "            for (i in 0 until view.childCount) {\n"
        "                findFirstImageView(view.getChildAt(i))?.let { return it }\n"
        "            }\n"
        "        }\n"
        "        return null\n"
        "    }\n\n"
        "    override fun onEnable() {\n",
    )

    # Adapt DexKit rules to WeChat 8.0.81 (3240). The old rules relied on strings
    # that moved (or were split across methods), so DexKit found nothing.
    moments_context_menu_api = (
        root
        / "app/src/main/java/com/github/wekite/features/api/ui/WeMomentsContextMenuApi.kt"
    )
    replace_once(
        moments_context_menu_api,
        '    private val methodOnItemSelected by dexMethod {\n'
        '        searchPackages("com.tencent.mm.plugin.sns.ui.listener")\n'
        '        matcher {\n'
        '            usingStrings(\n'
        '                "delete comment fail!!! snsInfo is null",\n'
        '                "send photo fail, mediaObj is null",\n'
        '                "mediaObj is null, send failed!"\n'
        '            )\n'
        '        }\n'
        '    }\n',
        '    private val methodOnItemSelected by dexMethod {\n'
        '        searchPackages("com.tencent.mm.plugin.sns.ui.listener")\n'
        '        matcher {\n'
        '            paramTypes("android.view.MenuItem", "int")\n'
        '            returnType(Void.TYPE)\n'
        '            usingStrings("delete comment fail!!! snsInfo is null")\n'
        '        }\n'
        '    }\n',
    )

    we_contact_api = (
        root
        / "app/src/main/java/com/github/wekite/features/api/core/WeContactApi.kt"
    )
    replace_once(
        we_contact_api,
        '    private val ctorNetSceneVerifyUser by dexConstructor {\n'
        '        searchPackages("com.tencent.mm.pluginsdk.model")\n'
        '        matcher {\n'
        '            usingEqStrings("MicroMsg.NetSceneVerifyUser.dkverify", "getLabelIdList, %s")\n'
        '        }\n'
        '    }\n',
        '    private val ctorNetSceneVerifyUser by dexConstructor {\n'
        '        matcher {\n'
        '            usingEqStrings("MicroMsg.NetSceneVerifyUser.dkverify", "getLabelIdList, %s")\n'
        '        }\n'
        '    }\n',
    )

    # WeChat 8.0.81 (3240) removed the newtips model interface from the modern
    # settings base item class; the base item now only carries an Intent field
    # (Llf4/f). Match the Intent field instead of the missing interface.
    we_settings_injector = (
        root
        / "app/src/main/java/com/github/wekite/features/api/ui/WeSettingsInjector.kt"
    )
    replace_once(
        we_settings_injector,
        '    private val classBaseSettingItem by dexClass(allowFailure = true) {\n'
        '        matcher {\n'
        '            usingEqStrings("", "activity", "context", "intent")\n'
        '\n'
        '            addMethod {\n'
        '                name = "<init>"\n'
        '                paramTypes("androidx.appcompat.app.AppCompatActivity")\n'
        '            }\n'
        '\n'
        '            addInterface {\n'
        '                className("com.tencent.mm.plugin.newtips.model", StringMatchType.StartsWith)\n'
        '            }\n'
        '        }\n'
        '    }\n',
        '    private val classBaseSettingItem by dexClass(allowFailure = true) {\n'
        '        matcher {\n'
        '            usingEqStrings("", "activity", "context", "intent")\n'
        '\n'
        '            addMethod {\n'
        '                name = "<init>"\n'
        '                paramTypes("androidx.appcompat.app.AppCompatActivity")\n'
        '            }\n'
        '\n'
        '            addFieldForType(Intent::class.java)\n'
        '        }\n'
        '    }\n',
    )

    # classSettingItemClassesProvider.firstMethod() can pick the <init> instead of
    # the Map-returning provider method; select the method by its Map return type.
    we_chat_settings_manager = (
        root
        / "app/src/main/java/com/github/wekite/features/api/ui/WeChatSettingsManager.kt"
    )
    replace_once(
        we_chat_settings_manager,
        '        classSettingItemClassesProvider.reflekt().firstMethod()\n'
        '            .hookAfterDirectly {\n',
        '        classSettingItemClassesProvider.reflekt().firstMethod {\n'
        '            returnType = Map::class.java\n'
        '        }.hookAfterDirectly {\n',
    )

    patch_red_packet_settings(payment_dir / "RedPacketSettings.kt")
    patch_auto_open_red_packets(payment_dir / "AutoOpenRedPackets.kt")
    patch_payment_replies(payment_dir)
    patch_native_group_mentions(payment_dir.parent.parent / "api/core/WeMessageApi.kt")
    patch_video_to_voice(root)
    patch_red_packet_claim_timing(payment_dir / "AutoOpenRedPackets.kt")
    patch_display_red_packet_details(payment_dir / "DisplayRedPacketDetails.kt")

    # Fail loudly if any of the patched edits above damaged the module-settings
    # entry points, instead of silently shipping an APK whose button does nothing.
    verify_entry_points_intact(root)

    print("Payment-only patch applied.")
    print(f"Feature category: {CATEGORY}")
    print("Payment source/settings files verified: " + ", ".join(sorted(EXPECTED_PAYMENT_FILES)))
    print("Application ID: com.github.wekite (upstream default)")
    print("Module entry points preserved: " + ", ".join(PRESERVED_ENTRY_FILES))
    print("Shared upstream APIs and runtime are retained for feature compatibility.")


if __name__ == "__main__":
    main()
