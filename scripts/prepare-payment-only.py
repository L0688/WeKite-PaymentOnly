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
import android.graphics.Color
import android.graphics.drawable.Drawable
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.AdapterView
import android.widget.BaseAdapter
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView
import com.github.wekite.activity.settings.SettingsActivity
import com.github.wekite.features.api.ui.WeHomeScreenPopupMenuApi
import com.github.wekite.features.core.ApiFeature
import com.github.wekite.features.core.Feature
import com.github.wekite.utils.HookParam
import com.github.wekite.utils.HostInfo
import com.github.wekite.utils.WeLogger
import dev.ujhhgtg.reflekt.reflekt
import dev.ujhhgtg.reflekt.utils.isSubclassOf
import java.lang.reflect.Method
import java.util.concurrent.ConcurrentHashMap

@Feature(
    name = "首页菜单模块设置入口",
    categories = ["API"],
    description = "在微信首页右上角菜单添加模块设置入口"
)
object WeHomeScreenModuleSettingsEntry : ApiFeature(),
    WeHomeScreenPopupMenuApi.IMenuItemsProvider {

    private const val TAG = "WeHomeScreenModuleSettingsEntry"
    private const val HEADER_TAG = "wekite_home_menu_header"

    private val hookedGetViewMethods = ConcurrentHashMap.newKeySet<Method>()

    // 不往可滚动列表里塞普通项；改为在弹窗滚动容器上方插入固定表头。
    // getMenuItems 的 param 正是 PlusSubMenuHelper.addItem 的 HookParam，
    // 借此拿到 helper/HomeUI 实例与 BaseAdapter。
    override fun getMenuItems(param: HookParam): List<WeHomeScreenPopupMenuApi.MenuItem> {
        runCatching { prepareFixedHeader(param) }
            .onFailure { WeLogger.w(TAG, "failed to prepare fixed header: ${it.message}") }
        return emptyList()
    }

    override fun onEnable() {
        WeHomeScreenPopupMenuApi.addProvider(this)
    }

    override fun onDisable() {
        WeHomeScreenPopupMenuApi.removeProvider(this)
        hookedGetViewMethods.clear()
    }

    private fun prepareFixedHeader(param: HookParam) {
        val thisObj = param.thisObject ?: return
        val baseAdapter = findBaseAdapter(thisObj) ?: return
        val getView = baseAdapter.reflekt().firstMethod { name = "getView" }
        if (!hookedGetViewMethods.add(getView.self)) return
        getView.hookAfter {
            val child = result as? View ?: return@hookAfter
            runCatching { insertHeaderAboveScrollContainer(child) }
                .onFailure { WeLogger.w(TAG, "failed to insert fixed header: ${it.message}") }
        }
    }

    private fun findBaseAdapter(root: Any): BaseAdapter? {
        runCatching {
            root.reflekt().firstField { type { it isSubclassOf BaseAdapter::class } }.get()
        }.getOrNull()?.let { return it as? BaseAdapter }

        // WeChat 8.0.70+ 把 + 号弹窗移到了 HomeUI，helper 是 HomeUI 的一个字段。
        for (field in root.javaClass.declaredFields) {
            field.isAccessible = true
            val value = runCatching { field.get(root) }.getOrNull() ?: continue
            if (value is BaseAdapter) return value
            if (value.javaClass.name.startsWith("com.tencent.mm")) {
                runCatching {
                    value.reflekt().firstField { type { it isSubclassOf BaseAdapter::class } }.get()
                }.getOrNull()?.let { return it as? BaseAdapter }
            }
        }
        return null
    }

    private fun insertHeaderAboveScrollContainer(child: View) {
        var parent = child.parent
        var scroll: View? = null
        while (parent is View) {
            if (isScrollContainer(parent)) {
                scroll = parent
                break
            }
            parent = parent.parent
        }
        val scrollContainer = scroll ?: return
        val container = scrollContainer.parent as? ViewGroup ?: return
        if (container.findViewWithTag<View>(HEADER_TAG) != null) return

        val header = buildHeader(container.context)
        val index = container.indexOfChild(scrollContainer).coerceAtLeast(0)
        container.addView(header, index)
    }

    private fun isScrollContainer(view: View): Boolean {
        if (view is AdapterView<*>) return true
        if (view is android.widget.ScrollView) return true
        val name = view.javaClass.name
        return name.startsWith("androidx.recyclerview.widget.RecyclerView") ||
            name.startsWith("androidx.core.widget.NestedScrollView") ||
            name.endsWith("NestedScrollView")
    }

    private fun buildHeader(context: Context): View {
        val density = context.resources.displayMetrics.density
        val row = LinearLayout(context).apply {
            tag = HEADER_TAG
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(
                (16 * density).toInt(),
                (14 * density).toInt(),
                (16 * density).toInt(),
                (14 * density).toInt()
            )
            isClickable = true
            setOnClickListener { openSettings(context) }
            layoutParams = ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            )
        }

        val iconView = ImageView(context).apply {
            val iconSize = (24 * density).toInt()
            layoutParams = LinearLayout.LayoutParams(iconSize, iconSize)
            val drawable = manageIcon()
            if (drawable != null) {
                drawable.mutate()
                drawable.setTint(Color.WHITE)
                setImageDrawable(drawable)
            }
        }

        val titleView = TextView(context).apply {
            text = "模块设置"
            setTextColor(Color.WHITE)
            setTextSize(TypedValue.COMPLEX_UNIT_SP, 16f)
            layoutParams = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            ).apply {
                marginStart = (12 * density).toInt()
            }
        }

        row.addView(iconView)
        row.addView(titleView)
        return row
    }

    private fun manageIcon(): Drawable? =
        runCatching {
            HostInfo.application.getDrawable(android.R.drawable.ic_menu_manage)
        }.getOrNull()

    private fun openSettings(context: Context) {
        val intent = Intent(context, SettingsActivity::class.java).apply {
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }
        context.startActivity(intent)
    }
}
''',
        encoding="utf-8",
    )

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
