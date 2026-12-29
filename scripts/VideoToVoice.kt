package com.github.wekite.features.items.chat

import android.content.Context
import android.net.Uri
import android.os.SystemClock
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import com.composables.icons.materialsymbols.MaterialSymbols
import com.composables.icons.materialsymbols.outlined.Mic
import com.github.wekite.features.api.core.WeDatabaseApi
import com.github.wekite.features.api.core.WeMessageApi
import com.github.wekite.features.api.core.WeServiceApi
import com.github.wekite.features.api.core.models.IWeContact
import com.github.wekite.features.api.core.models.MessageInfo
import com.github.wekite.features.api.core.models.MessageType
import com.github.wekite.features.api.ui.WeChatMessageContextMenuApi
import com.github.wekite.features.core.Feature
import com.github.wekite.features.core.SwitchFeature
import com.github.wekite.ui.content.AlertDialogContent
import com.github.wekite.ui.content.SingleContactSelector
import com.github.wekite.ui.utils.ExtensionIcon
import com.github.wekite.ui.utils.showComposeDialog
import com.github.wekite.utils.WeLogger
import com.github.wekite.utils.android.runOnUiThread
import com.github.wekite.utils.android.showToast
import com.github.wekite.utils.fs.KnownPaths
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File
import java.io.RandomAccessFile
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicLong

@Feature(
    name = "视频转语音",
    categories = ["聊天"],
    description = "长按视频消息选择「转语音」，发送到当前聊天、其他联系人或群聊"
)
object VideoToVoice : SwitchFeature(), WeChatMessageContextMenuApi.IMenuItemsProvider {

    private const val TAG = "VideoToVoice"
    private const val MENU_ITEM_ID = 0x574B5654
    private const val MAX_VOICE_MS = 60_000
    private const val SEND_INTERVAL_MS = 600L
    private const val DOWNLOAD_TIMEOUT_MS = 180_000L
    private const val DOWNLOAD_POLL_INTERVAL_MS = 500L
    private const val DOWNLOAD_STALL_TIMEOUT_MS = 15_000L
    private const val DOWNLOAD_FAILURE_GRACE_MS = 3_000L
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
        onClick = { view, _, msg -> chooseRecipient(view.context, msg) },
        showModuleSuffix = false
    )

    override fun getMenuItems(): List<WeChatMessageContextMenuApi.MenuItem> = listOf(menuItem)

    override fun onEnable() {
        WeChatMessageContextMenuApi.addProvider(this)
    }

    override fun onDisable() {
        WeChatMessageContextMenuApi.removeProvider(this)
    }

    private fun chooseRecipient(context: Context, msg: MessageInfo) {
        showComposeDialog(context) {
            var choosing by remember { mutableStateOf(false) }
            var contacts by remember { mutableStateOf<List<IWeContact>?>(null) }
            if (choosing) {
                LaunchedEffect(Unit) {
                    try {
                        val loaded = withContext(Dispatchers.IO) {
                            (WeDatabaseApi.getFriends() + WeDatabaseApi.getGroups())
                                .filter { it.wxId.isNotBlank() && it.wxId != msg.talker }
                                .distinctBy { it.wxId }
                        }
                        if (loaded.isEmpty()) {
                            toast("没有可选的其他联系人或群聊")
                            choosing = false
                        } else {
                            contacts = loaded
                        }
                    } catch (e: CancellationException) {
                        throw e
                    } catch (e: Exception) {
                        WeLogger.e(TAG, "load recipients failed", e)
                        toast("无法加载联系人和群聊")
                        choosing = false
                    }
                }
            }
            val recipients = contacts
            if (choosing && recipients != null) {
                SingleContactSelector(
                    title = "发送语音给",
                    contacts = recipients,
                    initialSelectedWxId = null,
                    onDismiss = onDismiss
                ) { recipient ->
                    onDismiss()
                    enqueue(msg, recipient)
                }
            } else {
                AlertDialogContent(
                    title = { Text("转语音") },
                    text = {
                        if (choosing) Text("正在加载联系人和群聊…") else Column {
                            TextButton(onClick = {
                                onDismiss()
                                enqueue(msg, msg.talker)
                            }) { Text("发送到当前聊天") }
                            TextButton(onClick = { choosing = true }) { Text("选择其他联系人或群聊") }
                        }
                    },
                    dismissButton = { TextButton(onClick = onDismiss) { Text("取消") } }
                )
            }
        }
    }

    private fun enqueue(msgInfo: MessageInfo, recipient: String) {
        if (!isActive) return
        if (recipient.isBlank()) {
            toast("无法确定接收人")
            return
        }

        val key = "${msgInfo.talker}:${msgInfo.id}:${msgInfo.serverId}:$recipient"
        if (!pending.add(key)) {
            toast("该视频正在转换为语音")
            return
        }

        toast("正在处理视频…")
        worker.execute {
            try {
                convertAndSend(msgInfo, recipient)
            } catch (t: Throwable) {
                WeLogger.e(TAG, "video to voice failed", t)
                toast("视频转语音失败：${t.message ?: "未知错误"}")
            } finally {
                pending.remove(key)
            }
        }
    }

    private fun convertAndSend(msgInfo: MessageInfo, recipient: String) {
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
            val (totalMs, parts) = extractAudio(readyVideoPath, workDir) ?: return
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
                    WeMessageApi.sendVoice(recipient, file.absolutePath, durationMs)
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

    private data class VoiceParts(val totalMs: Int, val files: List<File>)

    private fun encodeParts(input: String, directory: File): VoiceParts? {
        check(directory.mkdir()) { "无法创建语音目录" }
        val totalMs = try {
            encodeVideo(input, directory.absolutePath)
        } catch (e: Exception) {
            WeLogger.e(TAG, "native encoding failed: ${directory.name}", e)
            return null
        }
        if (totalMs <= 0) return null
        val count = (totalMs - 1) / MAX_VOICE_MS + 1
        val files = List(count) { File(directory, "$it.silk") }
        if (files.any { !it.isFile || it.length() <= 10L }) return null
        return VoiceParts(totalMs, files)
    }

    private fun extractAudio(path: String, workDir: File): VoiceParts? {
        encodeParts(path, File(workDir, "native"))?.let { return it }
        if (!isActive) return null
        WeLogger.w(TAG, "native extraction failed, trying Android audio tracks")
        val tracks = try {
            VideoAudioDecoder.audioTracks(path)
        } catch (e: Exception) {
            WeLogger.e(TAG, "cannot read video tracks", e)
            toast("无法读取视频音轨，请检查视频文件是否完整")
            return null
        }
        if (tracks.isEmpty()) {
            toast("未检测到音轨")
            return null
        }
        val wav = File(workDir, "audio.wav")
        var decoded = false
        for (track in tracks) {
            if (!isActive) return null
            try {
                VideoAudioDecoder.decode(path, track, wav) { isActive }
                if (!isActive) return null
                decoded = true
                encodeParts(wav.absolutePath, File(workDir, "track-$track"))?.let { return it }
            } catch (e: Exception) {
                WeLogger.e(TAG, "Android audio track $track failed", e)
            } finally {
                wav.delete()
            }
        }
        if (isActive) toast(if (decoded) "语音编码失败" else "检测到音轨，但音频解码失败")
        return null
    }

    private fun obtainVideo(msgInfo: MessageInfo, workDir: File): String? {
        var state = WeServiceApi.videoState(msgInfo)
        val cache = File(workDir, "input.mp4")
        var paths = WeServiceApi.videoPaths(msgInfo, state)
        var files = localFiles(paths)
        readableVideo(files, state)?.let { return it }
        var vfsSize = probeVfs(paths, state, cache)
        if (vfsSize == VFS_READY) return cache.absolutePath
        if (!isActive) return null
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
        var lastVfsCheck = start
        var sizes = files.associateWith { it.length() }
        var retried = false
        while (isActive) {
            Thread.sleep(DOWNLOAD_POLL_INTERVAL_MS)
            if (!isActive) return null
            val now = SystemClock.elapsedRealtime()
            val next = WeServiceApi.videoState(msgInfo, state.name.takeIf { state.status != null })
            val changed = next.status != state.status || next.name != state.name || next.path != state.path
            val bytesReady = next.hasAllBytes && !state.hasAllBytes
            if (changed || next.current > state.current) lastProgress = now
            if (changed || bytesReady) {
                paths = WeServiceApi.videoPaths(msgInfo, next)
                files = localFiles(paths)
            }
            state = next
            // WeChat may write the file without updating the video record until the download ends.
            val currentSizes = files.associateWith { it.length() }
            if (currentSizes.any { (file, size) -> size > (sizes[file] ?: 0L) }) lastProgress = now
            sizes = currentSizes
            readableVideo(files, state)?.let { return it }

            val idle = now - lastProgress
            val failed = (state.status == 198 || state.status == 113) && idle >= DOWNLOAD_FAILURE_GRACE_MS
            val expired = now - start >= DOWNLOAD_TIMEOUT_MS
            val unreadable = state.complete && idle >= FILE_READY_TIMEOUT_MS
            val stopped = failed || expired || unreadable || idle >= DOWNLOAD_STALL_TIMEOUT_MS
            // A VFS probe can copy the entire video. Avoid doing that on every progress tick.
            val checkCache = (state.complete || state.hasAllBytes || state.status == null) &&
                now - lastVfsCheck >= FILE_READY_TIMEOUT_MS
            if (stopped || bytesReady || (changed && state.complete) || checkCache) {
                if (!changed && !bytesReady) {
                    paths = WeServiceApi.videoPaths(msgInfo, state)
                    files = localFiles(paths)
                    readableVideo(files, state)?.let { return it }
                }
                val previous = vfsSize
                vfsSize = probeVfs(paths, state, cache)
                if (vfsSize == VFS_READY) return cache.absolutePath
                if (!isActive) return null
                lastVfsCheck = SystemClock.elapsedRealtime()
                if (vfsSize > previous && !expired) {
                    lastProgress = lastVfsCheck
                    continue
                }
            }
            if (stopped) {
                val reason = when {
                    unreadable -> "completed video unreadable"
                    failed -> "download failed"
                    expired -> "download deadline"
                    else -> "download stalled"
                }
                WeLogger.w(TAG, "$reason: msg=${msgInfo.id}, status=${state.status}, bytes=${state.current}/${state.total}, " +
                    "local=${sizes.values.maxOrNull() ?: 0L}, vfs=$vfsSize, paths=${paths.size}, idle=${idle}ms, retried=$retried")
                if (unreadable) {
                    toast("视频已下载，但无法读取视频文件")
                    return null
                }
                if (!retried && !expired && !state.complete && WeServiceApi.requestVideoDownload(msgInfo, state)) {
                    retried = true
                    lastProgress = SystemClock.elapsedRealtime()
                    continue
                }
                toast(if (failed) "视频获取失败，可能已过期或网络异常" else "视频获取超时，请检查网络后重试")
                return null
            }
        }
        return null
    }

    private fun localFiles(paths: List<String>): List<File> = paths.mapNotNull { path ->
        when {
            path.startsWith('/') -> File(path)
            path.startsWith("file://") -> Uri.parse(path).path?.let { File(it) }
            else -> null
        }
    }.distinct()

    private fun File.isReadyVideo(state: WeServiceApi.VideoState): Boolean {
        if (!isFile || length() < maxOf(8L, state.total)) return false
        // Inspect top-level MP4 boxes without reading the payload. A fast-start MP4 can
        // already have a readable track index while its media data is still incomplete.
        return runCatching {
            RandomAccessFile(this, "r").use { input ->
                val end = input.length()
                var index = false
                var media = false
                val type = ByteArray(4)
                var offset = 0L
                var boxes = 0
                while (offset < end) {
                    if (++boxes > 4096 || end - offset < 8L) return@use false
                    input.seek(offset)
                    val size = input.readInt().toLong() and 0xffffffffL
                    input.readFully(type)
                    val name = String(type, Charsets.US_ASCII)
                    if (offset == 0L) {
                        if (name !in setOf("ftyp", "moov", "mdat", "free", "wide")) return@use false
                        if (state.complete) return@use true
                    }
                    val length = when (size) {
                        0L -> if (state.hasAllBytes) end - offset else return@use false
                        1L -> input.readLong()
                        else -> size
                    }
                    val header = input.filePointer - offset
                    if (length < header || length > end - offset) return@use false
                    if (name == "moov" && length > header) index = true
                    if (name == "mdat" && length > header) media = true
                    offset += length
                }
                index && media && input.length() == end
            }
        }.getOrDefault(false)
    }

    private fun readableVideo(files: List<File>, state: WeServiceApi.VideoState): String? =
        files.firstOrNull { it.isReadyVideo(state) }?.absolutePath

    private const val VFS_READY = -1L

    private fun probeVfs(paths: List<String>, state: WeServiceApi.VideoState, cache: File): Long {
        var largest = 0L
        for (path in paths) {
            if (!isActive) break
            val copied = runCatching {
                WeMessageApi.openVideoViaVfs(path)?.use { input ->
                    cache.outputStream().use { output -> input.copyTo(output) }
                }
            }.getOrNull() ?: continue
            if (copied >= state.total && cache.isReadyVideo(state)) return VFS_READY
            largest = maxOf(largest, copied)
        }
        return largest
    }

    private fun toast(text: String) {
        runOnUiThread { showToast(text) }
    }

    external fun encodeVideo(input: String, directory: String): Int
}
