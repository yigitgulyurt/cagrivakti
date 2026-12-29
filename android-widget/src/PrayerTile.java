package tr.com.cagrivakti.widget;

import android.app.PendingIntent;
import android.app.StatusBarManager;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.graphics.drawable.Icon;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.service.quicksettings.Tile;
import android.service.quicksettings.TileService;
import android.widget.Toast;

import java.time.LocalDate;
import java.time.ZoneId;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONObject;

public final class PrayerTile extends TileService {
    private final Handler main = new Handler(Looper.getMainLooper());
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private boolean listening, loading;
    private final Runnable refresh = this::load;

    static void add(MainActivity activity) {
        String manual = "Hızlı ayarlar panelini açın, Düzenle’ye dokunun ve Çağrı Vakti’ni ekleyin.";
        if (Build.VERSION.SDK_INT >= 33) {
            try {
                activity.getSystemService(StatusBarManager.class).requestAddTileService(
                    new ComponentName(activity, PrayerTile.class), "Çağrı Vakti",
                    Icon.createWithResource(activity, R.drawable.notification),
                    activity.getMainExecutor(), result -> {
                        String text = result == StatusBarManager.TILE_ADD_REQUEST_RESULT_TILE_ADDED
                            ? "Vakit kutucuğu eklendi."
                            : result == StatusBarManager.TILE_ADD_REQUEST_RESULT_TILE_ALREADY_ADDED
                            ? "Kutucuk zaten ekli." : manual;
                        Toast.makeText(activity, text, Toast.LENGTH_LONG).show();
                    });
                return;
            } catch (RuntimeException ignored) { }
        }
        Toast.makeText(activity, manual, Toast.LENGTH_LONG).show();
    }

    @Override public void onStartListening() {
        super.onStartListening();
        listening = true;
        load();
    }

    @Override public void onStopListening() {
        listening = false;
        main.removeCallbacks(refresh);
        super.onStopListening();
    }

    @Override public void onDestroy() {
        listening = false;
        main.removeCallbacks(refresh);
        worker.shutdownNow();
        super.onDestroy();
    }

    private void load() {
        if (!listening || loading) return;
        loading = true;
        Context c = getApplicationContext();
        String location = Widget.city(c);
        worker.execute(() -> {
            try {
                ServerClock.sync(c);
                String[] fields = location.split("\\|");
                ZoneId zone = ZoneId.of(fields[3]);
                LocalDate day = ServerClock.today(c, zone);
                JSONObject data = Widget.day(c, fields, day, false);
                String[] times = new String[6];
                for (int i=0; i<times.length; i++) times[i] = data.getString(Widget.KEYS[i]);
                int index = PrayerAlarm.nextIndex(day, times, zone, ServerClock.now(c));
                boolean tomorrow = index == times.length;
                if (tomorrow) day = day.plusDays(1);
                String time = tomorrow ? Widget.day(c,fields,day,false).getString("imsak") : times[index];
                String name = tomorrow ? "İmsak" : Widget.NAMES[index];
                long due = PrayerAlarm.due(day,time,zone,0);
                main.post(() -> display(location, name+" "+time, fields[2], due));
            } catch (Exception unavailable) {
                main.post(() -> display(location, "Çağrı Vakti", "Vakit alınamadı", 0));
            }
        });
    }

    private void display(String location, String title, String city, long due) {
        loading = false;
        if (!listening) return;
        long left = due - ServerClock.now(this);
        if (!location.equals(Widget.city(this)) || (due != 0 && left <= 0)) {
            main.postDelayed(refresh, 500);
            return;
        }
        Tile tile = getQsTile();
        if (tile == null) return;
        String detail = city;
        if (due != 0) {
            long minutes = (left+59999)/60000;
            detail = (minutes>=60 ? minutes/60+" sa " : "")+minutes%60+" dk · "+city;
        }
        tile.setLabel(title);
        if (Build.VERSION.SDK_INT >= 29) tile.setSubtitle(detail);
        tile.setContentDescription(title+" · "+detail);
        tile.setState(due == 0 ? Tile.STATE_INACTIVE : Tile.STATE_ACTIVE);
        tile.updateTile();
        main.postDelayed(refresh, due == 0 ? 30000 : (left-1)%60000+250);
    }

    @Override public void onClick() {
        super.onClick();
        Intent open = new Intent(this, MainActivity.class)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        if (Build.VERSION.SDK_INT >= 34)
            startActivityAndCollapse(PendingIntent.getActivity(this, 74, open, PendingIntent.FLAG_IMMUTABLE));
        else startActivityAndCollapse(open);
    }
}
