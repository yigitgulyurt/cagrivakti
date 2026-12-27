package tr.com.cagrivakti.widget;

import android.content.Context;
import android.content.SharedPreferences;
import android.os.SystemClock;
import android.provider.Settings;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

/** UTC anchored to elapsedRealtime, including sleep. Sync only on a background thread. */
final class ServerClock {
    private static final String STORE = "server_clock";
    private static volatile long offset = Long.MIN_VALUE;
    private static volatile long retryAt;

    private static int boot(Context c) {
        return Settings.Global.getInt(c.getContentResolver(), Settings.Global.BOOT_COUNT, -1);
    }

    private static final long DEVICE = Long.MIN_VALUE + 1;

    private static long offset(Context c) {
        if (offset == Long.MIN_VALUE) {
            synchronized (ServerClock.class) {
                if (offset == Long.MIN_VALUE) {
                    SharedPreferences p = c.getSharedPreferences(STORE, 0);
                    int boot = boot(c);
                    offset = boot >= 0 && p.getInt("boot", -1) == boot
                        ? p.getLong("offset", DEVICE) : DEVICE;
                }
            }
        }
        return offset;
    }

    static long now(Context c) {
        long current = offset(c);
        return current == DEVICE ? System.currentTimeMillis() : current + SystemClock.elapsedRealtime();
    }

    static LocalDate today(Context c, ZoneId zone) {
        return Instant.ofEpochMilli(now(c)).atZone(zone).toLocalDate();
    }

    static long elapsed(Context c, long utc) {
        long current = offset(c);
        return current == DEVICE ? SystemClock.elapsedRealtime() + (utc - System.currentTimeMillis()) : utc - current;
    }

    static long wall(Context c, long utc) {
        long current = offset(c);
        return current == DEVICE ? utc : System.currentTimeMillis() + (utc - current - SystemClock.elapsedRealtime());
    }

    private static final Object syncLock = new Object();

    static void sync(Context c) {
        synchronized (syncLock) { sample(c); }
    }

    private static void sample(Context c) {
        long start = SystemClock.elapsedRealtime();
        if (start < retryAt) return;
        offset(c);
        retryAt = start + 60000;
        long next = DEVICE;
        try {
            long utc = Feed.get("time").getLong("utc_ms");
            long end = SystemClock.elapsedRealtime();
            if (utc >= 1700000000000L && end - start <= 3500) {
                next = utc - (start + end) / 2;
                retryAt = end + 300000;
            }
        } catch (Exception offline) {
            // Fall back to the live wall clock until the next successful sample.
        }
        offset = next;
        c.getSharedPreferences(STORE,0).edit().clear().putInt("boot",boot(c))
            .putLong("offset",next).apply();
    }
}
