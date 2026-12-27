package tr.com.cagrivakti.widget;

import android.app.*;
import android.content.*;
import android.util.Log;
import java.time.*;
import org.json.JSONObject;

/** An optional silent notification, independent of reminder offsets. */
final class LockScreen {
    static final String KEY="lockScreen";
    static final String CHANNEL="next_prayer";
    static final int ID=71;
    static final String BRIDGE="liveBridge";
    // The Samsung edition of LiveBridge 2.1.4 uses a different package.
    // Discovery is only for the shortcut, never a prerequisite for progress.
    static Intent bridgeLauncher(Context c){
        android.content.pm.PackageManager pm=c.getPackageManager();
        for(String pkg:new String[]{"com.locnall.KimGiSa","com.appsfolder.livebridge"}){
            try {
                android.content.pm.ApplicationInfo app=pm.getApplicationInfo(pkg,0);
                String label=pm.getApplicationLabel(app).toString().replace(" ","");
                if(!app.enabled || !label.equalsIgnoreCase("LiveBridge")) continue;
                Intent launch=pm.getLaunchIntentForPackage(pkg);
                if(launch!=null) return launch;
            } catch(android.content.pm.PackageManager.NameNotFoundException ignored){}
        }
        return null;
    }

    private static long intervalStart(Context c,String[] f,LocalDate today,ZoneId zone,String[] times,int next){
        if(next>0) return PrayerAlarm.due(today,times[next-1],zone,0);
        // Avoid an extra network request when the previous month's data is missing.
        LocalDate yesterday=today.minusDays(1);
        String key=f[1]+"-"+f[0]+"-"+YearMonth.from(yesterday);
        try {
            String cached=c.getSharedPreferences("schedule",0).getString(key,"{}");
            String yatsi=new JSONObject(cached).getJSONObject(yesterday.toString()).getString("yatsi");
            return PrayerAlarm.due(yesterday,yatsi,zone,0);
        } catch(Exception missing){return today.atStartOfDay(zone).toInstant().toEpochMilli();}
    }

    static NotificationChannel channel(NotificationManager nm){
        NotificationChannel channel=new NotificationChannel(CHANNEL,"Kilit ekranı",NotificationManager.IMPORTANCE_LOW);
        channel.setShowBadge(false);
        channel.setSound(null,null);
        channel.setLockscreenVisibility(Notification.VISIBILITY_PUBLIC);
        nm.createNotificationChannel(channel);
        return nm.getNotificationChannel(CHANNEL);
    }

    static synchronized void update(Context c){
        SharedPreferences prefs=c.getSharedPreferences("prefs",0);
        NotificationManager nm=c.getSystemService(NotificationManager.class);
        AlarmManager alarms=c.getSystemService(AlarmManager.class);
        PendingIntent tick=Reminders.token(c,ID,new Intent(c,Reminders.class).setAction("lockScreen"));
        PendingIntent progressTick=Reminders.token(c,ID+1,new Intent(c,Reminders.class).setAction(BRIDGE));
        alarms.cancel(progressTick);
        if(!prefs.getBoolean(KEY,false) || !nm.areNotificationsEnabled() ||
                channel(nm).getImportance()==NotificationManager.IMPORTANCE_NONE){
            alarms.cancel(tick);
            nm.cancel(ID);
            return;
        }
        ServerClock.sync(c);
        String city=Widget.city(c);
        String[] f=city.split("\\|");
        try {
            ZoneId zone=ZoneId.of(f[3]);
            LocalDate today=ServerClock.today(c,zone);
            JSONObject data=Widget.day(c,f,today,false);
            String[] times=new String[6];
            for(int i=0;i<6;i++) times[i]=data.getString(Widget.KEYS[i]);
            int next=PrayerAlarm.nextIndex(today,times,zone,ServerClock.now(c));
            boolean tomorrow=next==6;
            String time=tomorrow ? Widget.day(c,f,today.plusDays(1),false).getString("imsak") : times[next];
            long at=PrayerAlarm.due(tomorrow?today.plusDays(1):today,time,zone,0);
            long midnight=today.plusDays(1).atStartOfDay(zone).toInstant().toEpochMilli();
            long change=Math.min(midnight,at);
            long now=ServerClock.now(c);
            if(!prefs.getBoolean(KEY,false) || !city.equals(Widget.city(c))) return;
            Reminders.arm(c,alarms,Math.max(now+1000,change+500),tick);
            if(change<=now){nm.cancel(ID);return;}
            PendingIntent open=PendingIntent.getActivity(c,ID,new Intent(c,MainActivity.class)
                .addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP|Intent.FLAG_ACTIVITY_SINGLE_TOP),PendingIntent.FLAG_IMMUTABLE);
            Notification.Builder card=new Notification.Builder(c,CHANNEL)
                .setSmallIcon(R.drawable.notification).setContentIntent(open)
                .setContentTitle((tomorrow?"Yarın İmsak":Widget.NAMES[next])+" · "+time)
                .setContentText("Seçili konumda sıradaki vakit")
                .setVisibility(Notification.VISIBILITY_PUBLIC).setOngoing(true).setOnlyAlertOnce(true)
                .setWhen(ServerClock.wall(c,at)).setUsesChronometer(true).setChronometerCountDown(true)
                .setTimeoutAfter(change-now);
            if(prefs.getBoolean(BRIDGE,false)){
                long start=intervalStart(c,f,today,zone,times,next);
                card.setCategory(Notification.CATEGORY_PROGRESS)
                    .setProgress(1000,PrayerAlarm.progress(start,now,at),false)
                    .setContentText("Sıradaki vakit · "+(tomorrow?"Yarın İmsak":Widget.NAMES[next])+" "+time);
                nm.notify(ID,card.build());
                // Non-wakeup refreshes keep the actual prayer alarm independent.
                long refresh=now+Math.max(60000L,Math.min(300000L,(at-start)/100));
                if(refresh<change) alarms.set(AlarmManager.ELAPSED_REALTIME,ServerClock.elapsed(c,refresh),progressTick);
                return;
            }
            // Android 16+ decides whether this same ongoing card can be promoted.
            // Use the public EXTRA_REQUEST_PROMOTED_ONGOING key with compile SDK 35.
            if(android.os.Build.VERSION.SDK_INT>=36 &&
                    nm.getNotificationChannel(CHANNEL).getImportance()>=NotificationManager.IMPORTANCE_LOW){
                android.os.Bundle extras=new android.os.Bundle();
                extras.putBoolean("android.requestPromotedOngoing",true);
                card.addExtras(extras);
                try {
                    nm.notify(ID,card.build());
                    return;
                } catch(SecurityException | IllegalArgumentException denied){
                    card.getExtras().remove("android.requestPromotedOngoing");
                }
            }
            nm.notify(ID,card.build());
        } catch(Exception error){
            nm.cancel(ID);
            Log.w("LockScreen","Vakit kartı hazırlanamadı",error);
            if(prefs.getBoolean(KEY,false))
                alarms.setAndAllowWhileIdle(AlarmManager.ELAPSED_REALTIME_WAKEUP,android.os.SystemClock.elapsedRealtime()+900000,tick);
        }
    }
}
