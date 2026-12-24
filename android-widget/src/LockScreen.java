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

    static NotificationChannel channel(NotificationManager nm){
        NotificationChannel channel=new NotificationChannel(CHANNEL,"Kilit ekranı",NotificationManager.IMPORTANCE_LOW);
        channel.setShowBadge(false);
        channel.setSound(null,null);
        channel.setLockscreenVisibility(Notification.VISIBILITY_PUBLIC);
        nm.createNotificationChannel(channel);
        return nm.getNotificationChannel(CHANNEL);
    }

    static void update(Context c){
        SharedPreferences prefs=c.getSharedPreferences("prefs",0);
        NotificationManager nm=c.getSystemService(NotificationManager.class);
        AlarmManager alarms=c.getSystemService(AlarmManager.class);
        PendingIntent tick=Reminders.token(c,ID,new Intent(c,Reminders.class).setAction("lockScreen"));
        if(!prefs.getBoolean(KEY,false) || !nm.areNotificationsEnabled() ||
                channel(nm).getImportance()==NotificationManager.IMPORTANCE_NONE){
            alarms.cancel(tick);
            nm.cancel(ID);
            return;
        }
        String city=Widget.city(c);
        String[] f=city.split("\\|");
        try {
            ZoneId zone=ZoneId.of(f[3]);
            LocalDate today=LocalDate.now(zone);
            JSONObject data=Widget.day(c,f,today,false);
            String[] times=new String[6];
            for(int i=0;i<6;i++) times[i]=data.getString(Widget.KEYS[i]);
            int next=PrayerAlarm.nextIndex(today,times,zone,System.currentTimeMillis());
            boolean tomorrow=next==6;
            String time=tomorrow ? Widget.day(c,f,today.plusDays(1),false).getString("imsak") : times[next];
            long at=PrayerAlarm.due(tomorrow?today.plusDays(1):today,time,zone,0);
            long midnight=today.plusDays(1).atStartOfDay(zone).toInstant().toEpochMilli();
            long change=Math.min(midnight,at);
            long now=System.currentTimeMillis();
            if(!prefs.getBoolean(KEY,false) || !city.equals(Widget.city(c))) return;
            Reminders.arm(alarms,Math.max(now+1000,change+500),tick);
            if(change<=now){nm.cancel(ID);return;}
            PendingIntent open=PendingIntent.getActivity(c,ID,new Intent(c,MainActivity.class)
                .addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP|Intent.FLAG_ACTIVITY_SINGLE_TOP),PendingIntent.FLAG_IMMUTABLE);
            Notification.Builder card=new Notification.Builder(c,CHANNEL)
                .setSmallIcon(R.drawable.notification).setContentIntent(open)
                .setContentTitle((tomorrow?"Yarın İmsak":Widget.NAMES[next])+" · "+time)
                .setContentText("Seçili konumda sıradaki vakit")
                .setVisibility(Notification.VISIBILITY_PUBLIC).setOngoing(true).setOnlyAlertOnce(true)
                .setWhen(at).setUsesChronometer(true).setChronometerCountDown(true)
                .setTimeoutAfter(change-now);
            nm.notify(ID,card.build());
        } catch(Exception error){
            nm.cancel(ID);
            Log.w("LockScreen","Vakit kartı hazırlanamadı",error);
            if(prefs.getBoolean(KEY,false))
                alarms.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP,System.currentTimeMillis()+900000,tick);
        }
    }
}
