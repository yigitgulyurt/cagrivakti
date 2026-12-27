package tr.com.cagrivakti.widget;

import android.app.*;
import android.content.*;
import android.os.Build;
import android.widget.*;
import java.time.*;
import org.json.JSONObject;

public class Reminders extends BroadcastReceiver {
    static final String CHANNEL="prayer";
    static final int[] LEADS={0,5,10,15,30};

    static void settings(MainActivity a,boolean screen){
        SharedPreferences prefs=a.getSharedPreferences("prefs",0);
        LinearLayout box=new LinearLayout(a);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(40,12,40,12);
        NotificationManager nm=channel(a);
        Panels.text(box,"KONUM · "+Widget.city(a).split("[|]")[2],13,Panels.MINT);
        TextView status=new TextView(a);
        status.setTextSize(16);
        status.setPadding(0,16,0,16);
        box.addView(status);
        Button permission=new Button(a);
        permission.setText("Bildirim izni ve ses ayarları");
        permission.setOnClickListener(v->{
            String pkg=a.getPackageName();
            Intent settings=new Intent(android.provider.Settings.ACTION_APP_NOTIFICATION_SETTINGS)
                .putExtra(android.provider.Settings.EXTRA_APP_PACKAGE,pkg);
            if(nm.areNotificationsEnabled()) settings.setAction(android.provider.Settings.ACTION_CHANNEL_NOTIFICATION_SETTINGS)
                .putExtra(android.provider.Settings.EXTRA_CHANNEL_ID,CHANNEL);
            try {a.startActivity(settings);}
            catch(ActivityNotFoundException e){Toast.makeText(a,"Android ayarlarından uygulama bildirimlerini açın.",Toast.LENGTH_LONG).show();}
        });
        if(!screen) box.addView(permission);
        CheckBox lock=new CheckBox(a);
        lock.setText("Kilit ekranında sıradaki vakti göster");
        lock.setChecked(prefs.getBoolean(LockScreen.KEY,false));
        CheckBox bridge=new CheckBox(a);
        if(screen){
            box.addView(lock);
            TextView hint=new TextView(a);
            hint.setText("Saat ve geri sayım kilit ekranında ve bildirim panelinde sessizce görünür. Şehir adı gizlenir. Android kilit ekranı ayarları geçerlidir.");
            if(Build.VERSION.SDK_INT>=36){
                hint.append(" Telefonunuz destekliyorsa bu kart canlı bildirim olarak da görünür.");
            }
            box.addView(hint);

            bridge.setText("LiveBridge için ilerleme çubuğu");
            bridge.setChecked(prefs.getBoolean(LockScreen.BRIDGE,false));
            bridge.setEnabled(lock.isChecked());
            lock.setOnCheckedChangeListener((v,checked)->bridge.setEnabled(checked));
            if(Build.VERSION.SDK_INT>=27){
                box.addView(bridge);
                TextView info=new TextView(a);
                info.setText("LiveBridge’de ilerleme bildirimleri için Çağrı Vakti’ni seçin. Dönüştürme için LiveBridge’in bildirim erişimi açık olmalı.");
                box.addView(info);
                Intent launch=LockScreen.bridgeLauncher(a);
                if(launch!=null){
                    Button open=new Button(a);
                    open.setAllCaps(false);
                    open.setText("LiveBridge’i aç");
                    open.setOnClickListener(v->{
                        try {a.startActivity(launch);}
                        catch(ActivityNotFoundException gone){Toast.makeText(a,"LiveBridge açılamadı",Toast.LENGTH_SHORT).show();}
                    });
                    box.addView(open);
                }
            }
            if(Build.VERSION.SDK_INT>=36){
                Button live=new Button(a);
                live.setAllCaps(false);
                live.setText("Canlı bildirim ayarları");
                live.setOnClickListener(v->{
                    try {
                        a.startActivity(new Intent(android.provider.Settings.ACTION_APP_NOTIFICATION_SETTINGS)
                            .putExtra(android.provider.Settings.EXTRA_APP_PACKAGE,a.getPackageName()));
                    } catch(ActivityNotFoundException missing){permission.performClick();}
                });
                box.addView(live);
            }
            Button lockSettings=new Button(a);
            lockSettings.setText("Kilit ekranı bildirim ayarları");
            lockSettings.setOnClickListener(v->{
                LockScreen.channel(nm);
                try {
                    a.startActivity(new Intent(android.provider.Settings.ACTION_CHANNEL_NOTIFICATION_SETTINGS)
                        .putExtra(android.provider.Settings.EXTRA_APP_PACKAGE,a.getPackageName())
                        .putExtra(android.provider.Settings.EXTRA_CHANNEL_ID,LockScreen.CHANNEL));
                } catch(ActivityNotFoundException e){permission.performClick();}
            });
            box.addView(lockSettings);
        }
        CheckBox[] checks=new CheckBox[6];
        Spinner lead=new Spinner(a);
        if(!screen){
            Panels.text(box,"VAKİTLER",13,Panels.MINT);
            for(int i=0;i<6;i++){
                checks[i]=new CheckBox(a);
                checks[i].setText(Widget.NAMES[i]);
                checks[i].setChecked((prefs.getInt("mask",0)&(1<<i))!=0);
                box.addView(checks[i]);
            }
            Panels.text(box,"HATIRLATMA ZAMANI",13,Panels.MINT);
            lead.setMinimumHeight(Panels.dp(box,48));
            lead.setAdapter(new ArrayAdapter<String>(a,android.R.layout.simple_spinner_dropdown_item,
                new String[]{"Vaktinde","5 dakika önce","10 dakika önce","15 dakika önce","30 dakika önce"}));
            lead.setSelection(prefs.getInt("leadIndex",0));
            box.addView(lead);
            TextView help=new TextView(a);
            help.setText("Pil tasarrufu bildirimleri geciktirebilir. Kapatmak için tüm seçimleri kaldırın.");
            box.addView(help);
            if(Build.VERSION.SDK_INT>=31 && !a.getSystemService(AlarmManager.class).canScheduleExactAlarms()){
                Button exact=new Button(a);
                exact.setText("Dakik bildirimler için Alarmlar ve hatırlatıcılar iznini aç");
                exact.setOnClickListener(v->{
                    try {
                        a.startActivity(new Intent(android.provider.Settings.ACTION_REQUEST_SCHEDULE_EXACT_ALARM,
                            android.net.Uri.parse("package:"+a.getPackageName())));
                    } catch(ActivityNotFoundException e){
                        Toast.makeText(a,"Ayarlar → Özel erişim → Alarmlar ve hatırlatıcılar",Toast.LENGTH_LONG).show();
                    }
                });
                box.addView(exact);
            }
            Button test=new Button(a);
            test.setText("1 dakika sonra dene");
            test.setOnClickListener(v->{
                if(!enabled(nm)){
                    if(Build.VERSION.SDK_INT>=33 && a.checkSelfPermission("android.permission.POST_NOTIFICATIONS")!=0)
                        a.requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"},3);
                    else permission.performClick();
                    return;
                }
                long due=ServerClock.now(a)+60000;
                Intent probe=new Intent(a,Reminders.class).setAction("probe").putExtra("due",due);
                arm(a,a.getSystemService(AlarmManager.class),due,token(a,50,probe));
                test.setText("Deneme kuruldu · Ekranı kilitleyebilirsiniz");
                test.setEnabled(false);
            });
            box.addView(test);
        }
        for(int i=0;i<box.getChildCount();i++){
            android.view.View child=box.getChildAt(i);
            if(child instanceof Button) Panels.style((Button)child,false);
            else if(child instanceof TextView && ((TextView)child).getCurrentTextColor()!=Panels.MINT)
                ((TextView)child).setTextColor(Panels.MUTED);
        }
        Dialog panel=Panels.sheet(a,screen?"Kilit ekranı":"Vakit bildirimleri",box,()->{
            SharedPreferences.Editor edit=prefs.edit();
            boolean active;
            if(screen){
                active=lock.isChecked();
                edit.putBoolean(LockScreen.KEY,active).putBoolean(LockScreen.BRIDGE,bridge.isChecked());
            }else{
                int mask=0;
                for(int i=0;i<6;i++) if(checks[i].isChecked()) mask|=1<<i;
                active=mask!=0;
                edit.remove("plan").putInt("mask",mask).putInt("leadIndex",lead.getSelectedItemPosition());
            }
            edit.apply();
            refresh(a);
            if(active && Build.VERSION.SDK_INT>=33 && a.checkSelfPermission("android.permission.POST_NOTIFICATIONS")!=0)
                a.requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"},3);
            else Toast.makeText(a,"Seçimler kaydedildi",Toast.LENGTH_SHORT).show();
        });
        panel.show();
        Runnable update=()->{
            boolean exact=Build.VERSION.SDK_INT<31 || a.getSystemService(AlarmManager.class).canScheduleExactAlarms();
            String state=prefs.getInt("mask",0)==0?"Hatırlatmalar kapalı":!enabled(nm)?"Bildirim izni veya Vakitler kanalı kapalı":
                prefs.getString("plan","Plan hazırlanıyor…");
            if(screen){
                status.setText(!prefs.getBoolean(LockScreen.KEY,false)?"Kilit ekranı kapalı":
                    nm.areNotificationsEnabled() && LockScreen.channel(nm).getImportance()!=NotificationManager.IMPORTANCE_NONE
                    ?"Kilit ekranı açık":"Kilit ekranı için bildirim izni gerekli");
                return;
            }
            status.setText(state+"\n"+(exact?"Dakik alarm izni açık":"Yaklaşık zamanlama · Gecikme olabilir")
                +"\n"+prefs.getString("history","Henüz bildirim yok"));
        };
        SharedPreferences.OnSharedPreferenceChangeListener listener=(p,key)->update.run();
        prefs.registerOnSharedPreferenceChangeListener(listener);
        panel.setOnDismissListener(d->prefs.unregisterOnSharedPreferenceChangeListener(listener));
        box.getViewTreeObserver().addOnWindowFocusChangeListener(focused->{if(focused) update.run();});
        update.run();
    }

    static void refresh(Context c){
        c.sendBroadcast(new Intent(c,Reminders.class));
    }

    static NotificationManager channel(Context c){
        NotificationManager nm=c.getSystemService(NotificationManager.class);
        nm.createNotificationChannel(new NotificationChannel(CHANNEL,"Vakitler",NotificationManager.IMPORTANCE_DEFAULT));
        return nm;
    }

    static boolean enabled(NotificationManager nm){
        return nm.areNotificationsEnabled() && nm.getNotificationChannel(CHANNEL).getImportance()!=NotificationManager.IMPORTANCE_NONE;
    }

    static PendingIntent token(Context c,int id,Intent intent){
        return PendingIntent.getBroadcast(c,id,intent,PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
    }

    static String config(Context c,SharedPreferences p){
        return Widget.city(c)+":"+p.getInt("mask",0)+":"+LEADS[p.getInt("leadIndex",0)];
    }

    static String stamp(long millis,ZoneId zone){
        return Instant.ofEpochMilli(millis).atZone(zone).format(java.time.format.DateTimeFormatter.ofPattern("dd.MM HH:mm"));
    }

    @Override public void onReceive(Context c,Intent intent){
        // Deliver before any network work, even if a schedule refresh is in progress.
        boolean probe="probe".equals(intent.getAction());
        if(probe || "prayer".equals(intent.getAction())) deliver(c,intent,probe);
        if(probe) return;
        PendingResult result=goAsync();
        new Thread(()->{
            try {
                if(LockScreen.BRIDGE.equals(intent.getAction())) LockScreen.update(c.getApplicationContext());
                else schedule(c.getApplicationContext());
            }
            finally { result.finish(); }
        }).start();
    }

    static void deliver(Context c,Intent intent,boolean probe){
        SharedPreferences prefs=c.getSharedPreferences("prefs",0);
        int lead=LEADS[prefs.getInt("leadIndex",0)];
        long due=intent.getLongExtra("due",0), now=ServerClock.now(c);
        int i=intent.getIntExtra("index",-1);
        if(!probe && (i<0 || i>=6 || !config(c,prefs).equals(intent.getStringExtra("config")))) return;
        String[] city=Widget.city(c).split("\\|");
        ZoneId zone=ZoneId.of(city[3]);
        String name=probe?"Deneme":Widget.NAMES[i];
        if(probe && now-due>900000) return;
        if(!probe && !PrayerAlarm.eligible(now,due,lead,prefs.getLong("posted"+i,0))){
            if(now>=due+lead*60000L+900000)
                prefs.edit().putString("history",name+" · Alarm çok geç ulaştı").apply();
            return;
        }
        NotificationManager nm=channel(c);
        if(!enabled(nm)){
            prefs.edit().putString("history",name+" · Bildirim izni kapalı").apply();
            return;
        }
        long prayer=due+lead*60000L;
        String body=probe?"Deneme bildirimi · "+stamp(now,zone):PrayerAlarm.text(name,intent.getStringExtra("time"),prayer-now);
        PendingIntent open=PendingIntent.getActivity(c,0,new Intent(c,MainActivity.class),PendingIntent.FLAG_IMMUTABLE);
        try {
            nm.notify(probe?60:31+i,new Notification.Builder(c,CHANNEL).setSmallIcon(R.drawable.notification)
                .setContentTitle(city[2]+" · Çağrı Vakti").setContentText(body)
                .setCategory(Notification.CATEGORY_REMINDER).setTimeoutAfter(probe?300000:prayer-now+1800000)
                .setContentIntent(open).setAutoCancel(true).build());
            SharedPreferences.Editor edit=prefs.edit().putString("history","Son bildirim · "+name+" · "+stamp(now,zone));
            if(!probe) edit.putLong("posted"+i,prayer);
            edit.apply();
        } catch(SecurityException denied){prefs.edit().putString("history","Bildirim izni gerekli").apply();}
    }

    static synchronized void schedule(Context c){
        SharedPreferences prefs=c.getSharedPreferences("prefs",0);
        int mask=prefs.getInt("mask",0), lead=LEADS[prefs.getInt("leadIndex",0)];
        String config=config(c,prefs);
        String[] f=Widget.city(c).split("\\|");
        AlarmManager alarms=c.getSystemService(AlarmManager.class);
        Intent base=new Intent(c,Reminders.class).setAction("prayer");
        PendingIntent retry=token(c,0,new Intent(c,Reminders.class).setAction("retry"));
        PendingIntent repair=token(c,1,new Intent(c,Reminders.class).setAction("repair"));
        if(!config.equals(prefs.getString("configured",""))){
            for(int i=0;i<=6;i++) alarms.cancel(token(c,i,base));
            for(int i=100;i<100+6*(PrayerAlarm.DAYS+1);i++) alarms.cancel(token(c,i,base));
            for(int i=0;i<6;i++) c.getSystemService(NotificationManager.class).cancel(31+i);
            prefs.edit().putString("configured",config).remove("plan").apply();
        }
        alarms.cancel(retry);
        if(mask!=0) ServerClock.sync(c);
        LockScreen.update(c);
        if(mask==0){alarms.cancel(repair);return;}
        long now=ServerClock.now(c);
        alarms.setInexactRepeating(AlarmManager.ELAPSED_REALTIME,android.os.SystemClock.elapsedRealtime()+21600000,21600000,repair);
        ZoneId zone=ZoneId.of(f[3]);
        LocalDate today=ServerClock.today(c,zone);
        long first=Long.MAX_VALUE;
        String label="";
        boolean incomplete=false;
        for(int d=0;d<PrayerAlarm.DAYS;d++){
            LocalDate date=today.plusDays(d);
            JSONObject day;
            try { day=Widget.day(c,f,date,false); }
            catch(Exception unavailable){incomplete=true;break;}
            if(!config.equals(config(c,prefs))) return;
            for(int i=0;i<6;i++){
                if((mask&(1<<i))==0) continue;
                String time=day.optString(Widget.KEYS[i]);
                if(!time.matches("([01][0-9]|2[0-3]):[0-5][0-9]")){incomplete=true;continue;}
                long at=PrayerAlarm.due(date,time,zone,lead);
                if(at<=now) continue;
                Intent event=new Intent(base).putExtra("config",config).putExtra("due",at)
                    .putExtra("index",i).putExtra("time",time);
                arm(c,alarms,at,token(c,PrayerAlarm.slot(date,i),event));
                if(at<first){first=at;label=Widget.NAMES[i];}
            }
        }
        String state=first==Long.MAX_VALUE?"Vakitler bekleniyor":"Sıradaki bildirim · "+label+" · "+stamp(first,zone);
        if(incomplete){
            state+="\nEksik vakitler 15 dakika sonra tekrar alınacak.";
            alarms.setAndAllowWhileIdle(AlarmManager.ELAPSED_REALTIME_WAKEUP,android.os.SystemClock.elapsedRealtime()+900000,retry);
        }
        prefs.edit().putString("plan",state).apply();
    }

    static void arm(Context c,AlarmManager alarms,long utc,PendingIntent alarm){
        long at=ServerClock.elapsed(c,utc);
        try {
            if(Build.VERSION.SDK_INT<31 || alarms.canScheduleExactAlarms()){
                alarms.setExactAndAllowWhileIdle(AlarmManager.ELAPSED_REALTIME_WAKEUP,at,alarm);
                return;
            }
        } catch(SecurityException revoked){ /* Permission changed during scheduling. */ }
        alarms.setAndAllowWhileIdle(AlarmManager.ELAPSED_REALTIME_WAKEUP,at,alarm);
    }
}
