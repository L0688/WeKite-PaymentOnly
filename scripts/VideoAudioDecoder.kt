package com.github.wekite.features.items.chat

import android.media.AudioFormat
import android.media.MediaCodec
import android.media.MediaExtractor
import android.media.MediaFormat
import android.os.SystemClock
import com.github.wekite.utils.WeLogger
import java.io.File
import java.io.FileInputStream
import java.io.RandomAccessFile
import java.nio.ByteBuffer
import java.nio.ByteOrder

internal object VideoAudioDecoder {
    private const val TIMEOUT_US = 10_000L
    private const val STALL_MS = 15_000L
    private const val HEADER_BYTES = 44L

    private inline fun <T> withExtractor(path: String, block: (MediaExtractor) -> T): T {
        val extractor = MediaExtractor()
        try {
            FileInputStream(path).use { extractor.setDataSource(it.fd) }
            return block(extractor)
        } finally {
            extractor.release()
        }
    }

    fun audioTracks(path: String): List<Int> = withExtractor(path) { extractor ->
        check(extractor.trackCount > 0) { "Unreadable container" }
        (0 until extractor.trackCount).filter {
            extractor.getTrackFormat(it).getString(MediaFormat.KEY_MIME)?.startsWith("audio/") == true
        }
    }

    fun decode(path: String, track: Int, wav: File, active: () -> Boolean) {
        // Reopen on each attempt so a failed track cannot advance the next one's cursor.
        withExtractor(path) { extractor ->
            extractor.selectTrack(track)
            val format = extractor.getTrackFormat(track)
            val mime = checkNotNull(format.getString(MediaFormat.KEY_MIME))
            WeLogger.i("VideoToVoice", "Android decoder: track=$track, mime=$mime")
            val codec = MediaCodec.createDecoderByType(mime)
            try {
                codec.configure(format, null, null, 0)
                codec.start()
                RandomAccessFile(wav, "rw").use { file ->
                    file.setLength(0)
                    file.seek(HEADER_BYTES)
                    val pcm = drain(extractor, codec, file, active)
                    pcm.finishWav(file)
                }
            } finally {
                codec.release()
            }
        }
    }

    private fun drain(
        extractor: MediaExtractor, codec: MediaCodec, file: RandomAccessFile, active: () -> Boolean
    ): PcmFormat {
        val info = MediaCodec.BufferInfo()
        var inputEnded = false
        var lastProgress = SystemClock.elapsedRealtime()
        var pcm: PcmFormat? = null
        var formatChanged = true
        while (active()) {
            check(SystemClock.elapsedRealtime() - lastProgress < STALL_MS) { "Decoder stalled" }
            if (!inputEnded) {
                val index = codec.dequeueInputBuffer(TIMEOUT_US)
                if (index >= 0) {
                    val buffer = checkNotNull(codec.getInputBuffer(index))
                    buffer.clear()
                    val size = extractor.readSampleData(buffer, 0)
                    if (size < 0) {
                        codec.queueInputBuffer(index, 0, 0, 0L, MediaCodec.BUFFER_FLAG_END_OF_STREAM)
                        inputEnded = true
                    } else {
                        codec.queueInputBuffer(index, 0, size, extractor.sampleTime, 0)
                        extractor.advance()
                    }
                    lastProgress = SystemClock.elapsedRealtime()
                }
            }

            val index = codec.dequeueOutputBuffer(info, TIMEOUT_US)
            if (index == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) formatChanged = true
            if (index < 0) continue
            try {
                if (info.size > 0 && (info.flags and MediaCodec.BUFFER_FLAG_CODEC_CONFIG) == 0) {
                    // The decoder's actual rate and channels can differ from the container (HE-AAC).
                    if (formatChanged) {
                        val output = codec.getOutputFormat(index)
                        val current = PcmFormat(
                            output.getInteger(MediaFormat.KEY_SAMPLE_RATE),
                            output.getInteger(MediaFormat.KEY_CHANNEL_COUNT),
                            if (output.containsKey(MediaFormat.KEY_PCM_ENCODING))
                                output.getInteger(MediaFormat.KEY_PCM_ENCODING) else AudioFormat.ENCODING_PCM_16BIT
                        )
                        check(pcm == null || pcm == current) { "PCM format changed mid-stream" }
                        pcm = current
                        formatChanged = false
                    }
                    val data = checkNotNull(codec.getOutputBuffer(index))
                    data.limit(info.offset + info.size)
                    data.position(info.offset)
                    while (data.hasRemaining()) check(file.channel.write(data) > 0)
                    lastProgress = SystemClock.elapsedRealtime()
                }
            } finally {
                codec.releaseOutputBuffer(index, false)
            }
            if ((info.flags and MediaCodec.BUFFER_FLAG_END_OF_STREAM) != 0) {
                return checkNotNull(pcm) { "No decoded samples" }
            }
        }
        error("Video to voice disabled")
    }

    // Feed the existing native WAV reader so both paths use the same downmix, resampler and SILK framing.
    private data class PcmFormat(val rate: Int, val channels: Int, val encoding: Int) {
        fun finishWav(file: RandomAccessFile) {
            val bytes = when (encoding) {
                AudioFormat.ENCODING_PCM_16BIT -> 2
                AudioFormat.ENCODING_PCM_FLOAT -> 4
                else -> error("Unsupported PCM encoding: $encoding")
            }
            check(rate in 8000..192000 && channels in 1..32)
            val frame = channels * bytes
            val size = file.length() - HEADER_BYTES
            check(size in 1L..(0xffffffffL - 36) && size % frame == 0L)
            val header = ByteBuffer.allocate(HEADER_BYTES.toInt()).order(ByteOrder.LITTLE_ENDIAN)
            header.put("RIFF".toByteArray()).putInt((size + 36).toInt())
            header.put("WAVEfmt ".toByteArray()).putInt(16)
            header.putShort((if (bytes == 4) 3 else 1).toShort()).putShort(channels.toShort())
            header.putInt(rate).putInt(rate * frame).putShort(frame.toShort()).putShort((bytes * 8).toShort())
            header.put("data".toByteArray()).putInt(size.toInt())
            file.seek(0)
            file.write(header.array())
        }
    }
}
