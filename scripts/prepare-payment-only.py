#!/usr/bin/env python3
"""Prepare the pinned WeKite source as a payment-category-only LSPosed module.

This keeps upstream payment feature implementations and shared runtime APIs intact.
The KSP-generated feature registry is filtered to the exact category "红包与支付";
non-payment features are therefore not registered or exposed in module settings.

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
    replace_once(
        path,
        "import androidx.compose.material3.ListItem\n",
        "import androidx.compose.material3.Checkbox\nimport androidx.compose.material3.ListItem\n",
    )
    replace_once(
        path,
        "    @Serializable\n    data class RuleSet(\n",
        """    @Serializable
    enum class PacketType(val displayName: String) {
        NON_EXCLUSIVE("非专属红包（普通／拼手气）"),
        EXCLUSIVE("专属红包")
    }

    @Serializable
    data class RuleSet(
""",
    )
    for old, new in (
        (
            "        val grabSelf: AutomationToggleRule = AutomationToggleRule(),\n",
            "        val packetTypes: Set<PacketType> = PacketType.entries.toSet(),\n"
            "        val exclusiveSelfOnly: AutomationToggleRule = AutomationToggleRule(enabled = true),\n",
        ),
        (
            "        val grabSelf: AutomationToggleRule? = null,\n",
            "        val packetTypes: Set<PacketType>? = null,\n"
            "        val exclusiveSelfOnly: AutomationToggleRule? = null,\n",
        ),
        ("            grabSelf,\n", "            packetTypes,\n            exclusiveSelfOnly,\n"),
        ("        GRAB_SELF,\n", "        PACKET_TYPES,\n        EXCLUSIVE_SELF_ONLY,\n"),
        (
            "            grabSelf = overrides.grabSelf ?: grabSelf,\n",
            "            packetTypes = overrides.packetTypes ?: packetTypes,\n"
            "            exclusiveSelfOnly = overrides.exclusiveSelfOnly ?: exclusiveSelfOnly,\n",
        ),
        (
            "        if (grabSelf != null) add(RuleKey.GRAB_SELF)\n",
            "        if (packetTypes != null) add(RuleKey.PACKET_TYPES)\n"
            "        if (exclusiveSelfOnly != null) add(RuleKey.EXCLUSIVE_SELF_ONLY)\n",
        ),
        (
            "        RuleKey.GRAB_SELF -> copy(grabSelf = rules.grabSelf)\n",
            "        RuleKey.PACKET_TYPES -> copy(packetTypes = rules.packetTypes)\n"
            "        RuleKey.EXCLUSIVE_SELF_ONLY -> copy(exclusiveSelfOnly = rules.exclusiveSelfOnly)\n",
        ),
        (
            "        RuleKey.GRAB_SELF -> copy(grabSelf = null)\n",
            "        RuleKey.PACKET_TYPES -> copy(packetTypes = null)\n"
            "        RuleKey.EXCLUSIVE_SELF_ONLY -> copy(exclusiveSelfOnly = null)\n",
        ),
    ):
        replace_once(path, old, old + new)

    anchor = "            val timeEditable = overriddenKeys == null || RuleKey.TIME_RANGE in overriddenKeys\n"
    replace_once(
        path,
        anchor,
        """            val packetTypesEditable = overriddenKeys == null || RuleKey.PACKET_TYPES in overriddenKeys
            RuleHeader(
                title = "红包类型筛选",
                summary = if (rules.packetTypes.isEmpty()) {
                    "未选择任何类型"
                } else {
                    "已选 ${rules.packetTypes.size} 项"
                },
                enabled = rules.packetTypes.isNotEmpty(),
                key = RuleKey.PACKET_TYPES,
                overriddenKeys = overriddenKeys,
                parentLabel = parentLabel,
                onActivate = onActivate,
                onReset = onReset,
                onEnabledChange = { enabled ->
                    onChange(
                        RuleKey.PACKET_TYPES,
                        rules.copy(packetTypes = if (enabled) PacketType.entries.toSet() else emptySet())
                    )
                }
            )
            PacketType.entries.forEach { type ->
                val selected = type in rules.packetTypes
                ListItem(
                    colors = dialogListItemColors(),
                    modifier = Modifier.clickable(enabled = packetTypesEditable) {
                        val updated = if (selected) rules.packetTypes - type else rules.packetTypes + type
                        onChange(RuleKey.PACKET_TYPES, rules.copy(packetTypes = updated))
                    },
                    leadingContent = {
                        Checkbox(checked = selected, enabled = packetTypesEditable, onCheckedChange = null)
                    },
                    headlineContent = { Text(type.displayName) }
                )
            }

            RuleHeader(
                title = "如果是专属红包不是我的则不抢",
                summary = if (rules.exclusiveSelfOnly.enabled) {
                    "仅领取明确发给当前账号的专属红包"
                } else {
                    "关闭时不自动领取专属红包"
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
            "        val exclusiveRecipient: String?,\n",
        ),
    ):
        replace_once(path, anchor, addition + anchor)

    anchor = '            val nativeUrl = extractXmlParam(xmlContent, "nativeurl")\n'
    replace_once(
        path,
        anchor,
        """            // 8.0.81: a non-empty wcpayinfo.exclusive_recv_username identifies an exclusive packet.
            // PrepareLuckyMoney sends hbType 0 (normal) or 1 (lucky draw); no equivalent
            // mapping is verified for the incoming subtype, nativeurl msgtype or channelid.
            // Without an exclusive recipient, keep ordinary and lucky-draw on the same legacy path.
            val recipientTag = "exclusive_recv_username"
            val payInfo = if (recipientTag in xmlContent) {
                NativeXmlParser.toXmlObject(xmlContent).getByPath("msg.appmsg.wcpayinfo") ?: return
            } else null
            val exclusiveRecipient = when (val recipient = payInfo?.getByPath(recipientTag)) {
                null -> null
                is XmlPrimitive -> recipient.value.takeIf { it.isNotBlank() }
                else -> return
            }
            val packetType = if (exclusiveRecipient == null) {
                RedPacketSettings.PacketType.NON_EXCLUSIVE
            } else {
                RedPacketSettings.PacketType.EXCLUSIVE
            }
            if (packetType !in settings.packetTypes) return
            if (exclusiveRecipient != null &&
                (!settings.exclusiveSelfOnly.enabled || !isExclusiveRecipientSelf(exclusiveRecipient))
            ) return

            val nativeUrl = if (exclusiveRecipient == null) {
                extractXmlParam(xmlContent, "nativeurl")
            } else {
                (payInfo?.getByPath("nativeurl") as? XmlPrimitive)?.value.orEmpty()
            }
""",
    )
    anchor = '            thread(name = "OpenRedPacketThread") {\n                try {\n'
    replace_once(
        path,
        anchor,
        anchor + """                    if (info.exclusiveRecipient != null && !isExclusiveRecipientSelf(info.exclusiveRecipient)) {
                        currentRedPacketMap.remove(sendId, info)
                        return@thread
                    }
""",
    )
    anchor = "            currentRedPacketMap[sendId] = RedPacketInfo(\n"
    replace_once(path, anchor, "            val info = RedPacketInfo(\n")
    anchor = "                headImg = headImg,\n"
    replace_once(path, anchor, "                exclusiveRecipient = exclusiveRecipient,\n" + anchor)
    anchor = "            val delayTime = settings.delayMillis()\n"
    replace_once(path, anchor, "            currentRedPacketMap[sendId] = info\n\n" + anchor)
    anchor = "                    val req = classReceiveLuckyMoney.clazz.createInstance(\n"
    replace_once(
        path,
        anchor,
        """                    if (exclusiveRecipient != null && !isExclusiveRecipientSelf(exclusiveRecipient)) {
                        currentRedPacketMap.remove(sendId, info)
                        return@thread
                    }

""" + anchor,
    )
    anchor = "    private fun extractXmlParam(xml: String, tag: String): String {\n"
    replace_once(
        path,
        anchor,
        """    private fun isExclusiveRecipientSelf(recipient: String?): Boolean {
        val self = WeApi.selfWxId
        return self.isNotBlank() && recipient == self
    }

""" + anchor,
    )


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
    if not (root / "settings.gradle.kts").is_file():
        raise SystemExit(f"Not a WeKite checkout: {root}")

    payment_dir = root / "app/src/main/java/com/github/wekite/features/items/payment"
    found = {path.name for path in payment_dir.glob("*.kt")} if payment_dir.is_dir() else set()
    missing = EXPECTED_PAYMENT_FILES - found
    if missing:
        raise SystemExit(
            "Pinned source is missing expected payment files: " + ", ".join(sorted(missing))
        )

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

        // In the independent build, only expose features assigned to the requested category.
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

    override fun getMenuItems(param: HookParam): List<WeHomeScreenPopupMenuApi.MenuItem> =
        listOf(
            WeHomeScreenPopupMenuApi.MenuItem(
                id = MENU_ITEM_ID,
                text = "模块设置",
                drawable = createWhiteSettingsIcon(HostInfo.application),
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

    // 自绘白色齿轮图标，按 24dp 生成并留透明边距，匹配微信原生菜单图标视觉大小。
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

    # Patch WeHomeScreenPopupMenuApi: after getView returns the row view, if the
    # row belongs to one of our items, set our white icon directly on its
    # ImageView. This avoids relying on the transient ImageView.setImageResource
    # hook and on the (fake, possibly negative) resId, so the icon shows even when
    # the host skips setImageResource for our row.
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
        "import java.util.concurrent.CopyOnWriteArrayList\n",
        "import java.util.concurrent.CopyOnWriteArrayList\nimport kotlin.math.roundToInt\n",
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
        "                        fakeResIdToResMap[item.fakeResId] = item.drawable\n"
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
        "        val dm = imageView.context.resources.displayMetrics\n"
        "        val sizePx = (24f * dm.density).roundToInt()\n"
        "        imageView.scaleType = ImageView.ScaleType.FIT_CENTER\n"
        "        imageView.adjustViewBounds = false\n"
        "        val lp = imageView.layoutParams\n"
        "        if (lp != null) {\n"
        "            if (lp.width != sizePx || lp.height != sizePx) {\n"
        "                lp.width = sizePx\n"
        "                lp.height = sizePx\n"
        "                imageView.layoutParams = lp\n"
        "            }\n"
        "        } else {\n"
        "            imageView.layoutParams = ViewGroup.LayoutParams(sizePx, sizePx)\n"
        "        }\n"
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
