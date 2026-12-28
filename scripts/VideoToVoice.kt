package com.github.wekite.features.items.chat

import android.os.SystemClock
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
    private const val DOWNLOAD_TIMEOUT_MS = 180_000L
    private const val DOWNLOAD_POLL_INTERVAL_MS = 500L
    private const val DOWNLOAD_STALL_TIMEOUT_MS = 15_000L
    private const val FILE_READY_TIMEOUT_MS = 3_000L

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

        toast("正在处理视频…")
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
            val readyVideoPath = obtainVideo(msgInfo, workDir) ?: return
            if (!isActive) return
            toast("正在提取视频音频…")
            val totalMs = runCatching { encodeVideo(readyVideoPath, workDir.absolutePath) }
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

    private fun obtainVideo(msgInfo: MessageInfo, workDir: File): String? {
        var state = WeServiceApi.videoState(msgInfo)
        val cache = File(workDir, "input.mp4")
        if (state.complete || state.status == null || state.hasAllBytes || msgInfo.isSelfSender) {
            readableVideo(msgInfo, state, cache)?.let { return it }
        }
        if (msgInfo.isSelfSender) {
            toast("无法读取已发送的视频文件")
            return null
        }
        val downloading = state.status == 112 && state.path != "NS"
        if (!downloading && !WeServiceApi.requestVideoDownload(msgInfo, state)) {
            WeLogger.w(TAG, "download rejected: msg=${msgInfo.id}, status=${state.status}")
            toast("无法获取视频，请检查视频是否已过期")
            return null
        }
        toast("正在自动获取视频…")
        val start = SystemClock.elapsedRealtime()
        var lastProgress = start
        var retried = false
        var previousFile: Pair<String, Long>? = null
        while (isActive) {
            Thread.sleep(DOWNLOAD_POLL_INTERVAL_MS)
            if (!isActive) return null
            val now = SystemClock.elapsedRealtime()
            val next = WeServiceApi.videoState(msgInfo, state.name.takeIf { state.status != null })
            if (next.status != state.status || next.current > state.current) lastProgress = now
            state = next
            if (state.complete || state.status == null || state.hasAllBytes) {
                val path = readableVideo(msgInfo, state, cache)
                if (path != null) {
                    if (state.complete) return path
                    val snapshot = path to File(path).length()
                    if (snapshot == previousFile) return path
                    previousFile = snapshot
                    lastProgress = now
                } else {
                    previousFile = null
                }
                if (state.complete && now - lastProgress >= FILE_READY_TIMEOUT_MS) {
                    WeLogger.w(TAG, "completed video unreadable: msg=${msgInfo.id}, size=${state.total}")
                    toast("视频已下载，但无法读取视频文件")
                    return null
                }
            } else {
                previousFile = null
            }
            val failed = state.status == 198 || state.status == 113
            val expired = now - start >= DOWNLOAD_TIMEOUT_MS
            if (failed || expired || now - lastProgress >= DOWNLOAD_STALL_TIMEOUT_MS) {
                WeLogger.w(TAG, "download stopped: msg=${msgInfo.id}, status=${state.status}, bytes=${state.current}/${state.total}")
                if (!retried && !expired && !state.complete && WeServiceApi.requestVideoDownload(msgInfo, state)) {
                    retried = true
                    lastProgress = now
                    continue
                }
                toast(if (failed) "视频获取失败，可能已过期或网络异常" else "视频获取超时，请检查网络后重试")
                return null
            }
        }
        return null
    }

    private fun File.hasVideoHeader(): Boolean = runCatching {
        inputStream().use { input ->
            val header = ByteArray(8)
            input.read(header) == header.size &&
                String(header, 4, 4, Charsets.US_ASCII) in setOf("ftyp", "moov", "mdat", "free", "wide")
        }
    }.getOrDefault(false)

    private fun readableVideo(msgInfo: MessageInfo, state: WeServiceApi.VideoState, cache: File): String? {
        val paths = WeServiceApi.videoPaths(msgInfo, state)
        for (path in paths) {
            val file = File(path)
            if (file.isFile && file.length() >= state.total && file.hasVideoHeader()) {
                return file.absolutePath
            }
        }
        for (path in paths) {
            val copied = runCatching {
                WeMessageApi.openVideoViaVfs(path)?.use { input ->
                    cache.outputStream().use { output -> input.copyTo(output) }
                }
            }.getOrNull() ?: continue
            if (copied >= state.total && cache.hasVideoHeader()) return cache.absolutePath
        }
        return null
    }

    private fun toast(text: String) {
        runOnUiThread { showToast(text) }
    }

    external fun encodeVideo(input: String, directory: String): Int
}
