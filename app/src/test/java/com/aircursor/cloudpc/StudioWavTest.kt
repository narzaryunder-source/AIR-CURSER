package com.aircursor.cloudpc

import java.nio.ByteBuffer
import java.nio.ByteOrder
import org.junit.Assert.*
import org.junit.Test

class StudioWavTest {
    @Test fun oneSecondMonoPcm() {
        val bytes = StudioWav.header(88200)
        val h = ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN)
        assertEquals("RIFF", String(bytes, 0, 4))
        assertEquals(88236, h.getInt(4))
        assertEquals("WAVEfmt ", String(bytes, 8, 8))
        assertEquals(1, h.getShort(20).toInt())
        assertEquals(1, h.getShort(22).toInt())
        assertEquals(44100, h.getInt(24))
        assertEquals(16, h.getShort(34).toInt())
        assertEquals("data", String(bytes, 36, 4))
        assertEquals(88200, h.getInt(40))
    }

    @Test fun rejectsInvalidSizes() {
        for (size in listOf(-2L, 1L, 1L shl 32)) {
            assertTrue(runCatching { StudioWav.header(size) }.isFailure)
        }
    }
}
