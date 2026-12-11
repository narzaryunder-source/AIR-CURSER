package com.aircursor.cloudpc

import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import java.io.File
import java.io.RandomAccessFile
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.nio.file.Files

/** PCM mono WAV is directly editable in Audacity without optional codec packs. */
internal object StudioWav {
    const val RATE = 44100
    const val MAX_BYTES = 0xFFFFFFFFL - 37

    fun header(bytes: Long): ByteArray {
        require(bytes in 0..MAX_BYTES && bytes % 2 == 0L)
        return ByteBuffer.allocate(44).order(ByteOrder.LITTLE_ENDIAN).apply {
            put("RIFF".toByteArray()); putInt((bytes + 36).toInt()); put("WAVEfmt ".toByteArray())
            putInt(16); putShort(1); putShort(1); putInt(RATE); putInt(RATE * 2)
            putShort(2); putShort(16); put("data".toByteArray()); putInt(bytes.toInt())
        }.array()
    }
}

internal class StudioTake {
    @Volatile private var stopped = false
    fun stop() { stopped = true }

    // Runs on a worker. No audio buffers accumulate while recording long takes.
    fun capture(root: File): File {
        val dir = File(root.canonicalFile, "root/Music/AirCursor Studio")
        check(dir.canonicalFile == dir && (dir.isDirectory || dir.mkdirs())) { "Studio folder unavailable" }
        val min = AudioRecord.getMinBufferSize(StudioWav.RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)
        check(min > 0) { "Microphone format unavailable" }
        val mic = AudioRecord(MediaRecorder.AudioSource.MIC, StudioWav.RATE, AudioFormat.CHANNEL_IN_MONO,
            AudioFormat.ENCODING_PCM_16BIT, maxOf(min, 8192))
        try {
            check(mic.state == AudioRecord.STATE_INITIALIZED) { "Microphone unavailable" }
            check(!stopped) { "Recording stopped" }
            val part = File.createTempFile("Take-", ".part", dir)
            try {
                RandomAccessFile(part, "rw").use { output ->
                    output.write(StudioWav.header(0))
                    mic.startRecording()
                    check(mic.recordingState == AudioRecord.RECORDSTATE_RECORDING) { "Microphone did not start" }
                    val buffer = ByteArray(8192)
                    while (!stopped && output.length() - 44 <= StudioWav.MAX_BYTES - buffer.size) {
                        val count = mic.read(buffer, 0, buffer.size, AudioRecord.READ_NON_BLOCKING)
                        check(count >= 0) { "Microphone read failed ($count)" }
                        if (count > 0) output.write(buffer, 0, count) else Thread.sleep(20)
                    }
                    val size = output.length() - 44
                    check(size > 0) { "No audio captured" }
                    output.seek(0)
                    output.write(StudioWav.header(size))
                }
                val wav = File(dir, part.nameWithoutExtension + ".wav")
                Files.move(part.toPath(), wav.toPath())
                return wav
            } finally {
                part.delete()
            }
        } finally {
            try {
                if (mic.recordingState == AudioRecord.RECORDSTATE_RECORDING) mic.stop()
            } finally {
                mic.release()
            }
        }
    }
}
