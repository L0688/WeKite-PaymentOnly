package com.github.wekite.features.items.chat

import com.composables.icons.materialsymbols.MaterialSymbols
import com.composables.icons.materialsymbols.outlined.Mic
import com.github.wekite.features.api.core.WeMessageApi
import com.github.wekite.features.api.core.WeServiceApi
import com.github.wekite.features.api.core.models.MessageInfo
import com.github.wekite.features.api.core.models.MessageType
import com.github.wekite.features.api.ui.WeChatMessageContextMenuApi
import com.github.wekite.features.core.Feature
import com.github.wekite.features.core.SwitchFeature
import com.github.wekite.ui.utils.ExtensionIcon
import com.github.wekite.utils.WeLogger
import com.github.wekite.utils.android.runOnUiThread
import com.github.wekite.utils.android.showToast
import com.github.wekite.utils.fs.KnownPaths
import java.io.File
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicLong

@Feature(
    name = "视频转语音",
    categories = ["聊天"],
    description = "长按视频消息时添加「转语音」选项，提取视频音频并作为语音发送"
)
object VideoToVoice : SwitchFeature(), WeChatMessageContextMenuApi.IMenuItemsProvider {

    private const val TAG = "VideoToVoice"
    private const val MENU_ITEM_ID = 0x574B5654
    private const val MAX_VOICE_MS = 60_000
    private const val SEND_INTERVAL_MS = 600L
    private val IMAGE_EXTENSIONS = setOf("jpg", "jpeg", "png", "webp", "gif", "bmp", "heic", "heif")

    private val taskCounter = AtomicLong(0L)
    private val pending = ConcurrentHashMap.newKeySet<String>()

    private val worker = Executors.newSingleThreadExecutor { runnable ->
        Thread(runnable, "VideoToVoice").apply { isDaemon = true }
    }

    private val menuItem = WeChatMessageContextMenuApi.MenuItem(
        id = MENU_ITEM_ID,
        text = "转语音",
        drawable = ExtensionIcon,
        imageVector = MaterialSymbols.Outlined.Mic,
        isSupported = { msg ->
            msg.type == MessageType.VIDEO || msg.type == MessageType.MICRO_VIDEO
        },
        onClick = { _, _, msg -> enqueue(msg) },
        showModuleSuffix = false
    )

    override fun getMenuItems(): List<WeChatMessageContextMenuApi.MenuItem> = listOf(menuItem)

    override fun onEnable() {
        WeChatMessageContextMenuApi.addProvider(this)
    }

    override fun onDisable() {
        WeChatMessageContextMenuApi.removeProvider(this)
    }

    private fun enqueue(msgInfo: MessageInfo) {
        val talker = msgInfo.talker.takeIf { it.isNotBlank() }
        if (talker == null) {
            toast("无法确定当前聊天")
            return
        }

        val key = "$talker:${msgInfo.id}:${msgInfo.serverId}"
        if (!pending.add(key)) {
            toast("该视频正在转换为语音")
            return
        }

        toast("正在提取视频音频…")
        worker.execute {
            try {
                convertAndSend(msgInfo, talker)
            } catch (t: Throwable) {
                WeLogger.e(TAG, "video to voice failed", t)
                toast("视频转语音失败：${t.message ?: "未知错误"}")
            } finally {
                pending.remove(key)
            }
        }
    }

    private fun convertAndSend(msgInfo: MessageInfo, talker: String) {
        if (!isActive) return

        val videoPath = resolveVideoPath(msgInfo)
        if (videoPath == null) {
            WeLogger.w(TAG, "local video not found for msg=${msgInfo.id}")
            toast("未找到本地视频，请先下载或播放一次")
            return
        }
        WeLogger.i(TAG, "converting video to voice: $videoPath")

        val baseDir = File(KnownPaths.moduleCache.toFile(), "video-voice")
        if (!baseDir.exists() && !baseDir.mkdirs()) {
            toast("无法创建临时目录")
            return
        }

        val workDir = File(baseDir, "task-${System.currentTimeMillis()}-${taskCounter.incrementAndGet()}")
        if (!workDir.mkdirs()) {
            toast("无法创建临时目录")
            return
        }

        try {
            val totalMs = runCatching { encodeVideo(videoPath, workDir.absolutePath) }
                .onFailure { WeLogger.e(TAG, "native encodeVideo failed", it) }
                .getOrDefault(0)
            if (totalMs <= 0) {
                toast("提取音频失败，视频可能没有声音")
                return
            }

            val parts = workDir.listFiles { file ->
                file.isFile && file.name.endsWith(".silk")
            }?.sortedBy { it.nameWithoutExtension.toIntOrNull() ?: Int.MAX_VALUE }.orEmpty()
            if (parts.isEmpty()) {
                toast("未生成语音文件")
                return
            }
            WeLogger.i(TAG, "encoded ${totalMs}ms into ${parts.size} voice part(s)")

            var sent = 0
            for ((index, file) in parts.withIndex()) {
                if (!isActive) {
                    WeLogger.i(TAG, "feature disabled during conversion")
                    return
                }
                val isLast = index == parts.lastIndex
                val rawDuration = if (isLast) totalMs % MAX_VOICE_MS else MAX_VOICE_MS
                val durationMs = if (rawDuration > 0) rawDuration else MAX_VOICE_MS

                val ok = runCatching {
                    WeMessageApi.sendVoice(talker, file.absolutePath, durationMs)
                }.onFailure { WeLogger.e(TAG, "sendVoice failed for part $index", it) }.getOrDefault(false)

                if (!ok) {
                    WeLogger.e(TAG, "sendVoice returned false for part $index/${parts.size}")
                    break
                }
                sent++
                if (!isLast) Thread.sleep(SEND_INTERVAL_MS)
            }

            when {
                sent == parts.size && parts.size > 1 -> toast("已发送 ${parts.size} 条语音")
                sent == parts.size -> toast("已发送语音")
                sent > 0 -> toast("已发送 $sent/${parts.size} 条语音，其余发送失败")
                else -> toast("语音发送失败")
            }
        } finally {
            workDir.deleteRecursively()
        }
    }

    private fun resolveVideoPath(msgInfo: MessageInfo): String? {
        val imagePath = msgInfo.imagePath?.trim().orEmpty()
        if (imagePath.isEmpty()) return null

        val restored = runCatching { WeServiceApi.getVideoMp4PathFromMsgInfo(msgInfo) }
            .onFailure { WeLogger.w(TAG, "failed to restore video path", it) }
            .getOrNull()
        if (!restored.isNullOrBlank()) {
            val restoredFile = File(restored)
            if (isUsableVideoFile(restoredFile)) return restoredFile.absolutePath
        }

        val direct = File(imagePath)
        if (isUsableVideoFile(direct)) return direct.absolutePath
        return null
    }

    private fun isUsableVideoFile(file: File): Boolean =
        file.isFile && file.extension.lowercase() !in IMAGE_EXTENSIONS

    private fun toast(text: String) {
        runOnUiThread { showToast(text) }
    }

    external fun encodeVideo(input: String, directory: String): Int
}
