package com.aircursor.cloudpc

import android.Manifest
import android.content.pm.PackageManager
import android.media.AudioFormat
import android.media.AudioManager
import android.media.AudioTrack
import android.os.SystemClock
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.*
import org.junit.Test
import java.nio.file.Files
import java.util.concurrent.FutureTask
import java.util.concurrent.TimeUnit

class StudioPhoneTest {
    @Test fun deniedMicThenRecordAndPlayTake() {
        val instrumentation = InstrumentationRegistry.getInstrumentation()
        val context = instrumentation.targetContext
        val root = Files.createTempDirectory(context.cacheDir.toPath(), "studio-test-").toFile()
        try {
            assertEquals(PackageManager.PERMISSION_DENIED, context.checkSelfPermission(Manifest.permission.RECORD_AUDIO))
            assertTrue(runCatching { StudioTake().capture(root) }.isFailure)
            assertTrue(root.walk().none { it.extension == "wav" })
            instrumentation.uiAutomation.grantRuntimePermission(context.packageName, Manifest.permission.RECORD_AUDIO)
            val take = StudioTake()
            val task = FutureTask { take.capture(root) }
            Thread(task).start()
            try {
                val deadline = SystemClock.elapsedRealtime() + 6000
                while (!task.isDone && SystemClock.elapsedRealtime() < deadline &&
                    root.walk().none { it.extension == "part" && it.length() >= 32768 }) {
                    SystemClock.sleep(30)
                }
            } finally {
                take.stop()
            }
            val wav = task.get(5, TimeUnit.SECONDS).readBytes()
            assertTrue(wav.size >= 32768)
            assertArrayEquals(StudioWav.header(wav.size - 44L), wav.copyOfRange(0, 44))
            @Suppress("DEPRECATION")
            val speaker = AudioTrack(AudioManager.STREAM_MUSIC, StudioWav.RATE,
                AudioFormat.CHANNEL_OUT_MONO, AudioFormat.ENCODING_PCM_16BIT, wav.size - 44, AudioTrack.MODE_STATIC)
            try {
                assertEquals(wav.size - 44, speaker.write(wav, 44, wav.size - 44))
                speaker.play()
                val deadline = SystemClock.elapsedRealtime() + 3000
                while (speaker.playbackHeadPosition == 0 && SystemClock.elapsedRealtime() < deadline) SystemClock.sleep(20)
                assertTrue("Android consumed PCM frames", speaker.playbackHeadPosition > 0)
            } finally {
                speaker.release()
            }
        } finally {
            root.deleteRecursively()
        }
    }
}
