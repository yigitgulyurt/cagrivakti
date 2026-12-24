package tr.com.cagrivakti.widget;

import android.app.*;
import android.graphics.Bitmap;
import android.graphics.BitmapRegionDecoder;
import android.graphics.Rect;
import android.appwidget.*;
import android.content.*;
import android.os.SystemClock;
import android.view.View;
import android.widget.RemoteViews;
import org.json.*;
import java.io.*;
import java.net.*;
import java.time.*;
import java.time.format.DateTimeFormatter;
import java.util.*;

public class Widget extends AppWidgetProvider {
    static final String[] KEYS={"imsak","gunes","ogle","ikindi","aksam","yatsi"};
    static final String[] NAMES={"İmsak","Güneş","Öğle","İkindi","Akşam","Yatsı"};
    static final String[] COUNTDOWN={"İmsaka","Güneşin doğuşuna","Öğleye","İkindiye","Akşama","Yatsıya"};
    static final int[] IDS={R.id.t0,R.id.t1,R.id.t2,R.id.t3,R.id.t4,R.id.t5};
    static final String BASE="https://cagrivakti.com.tr";
    static String city(Context c) {
        return c.getSharedPreferences("prefs",0).getString("city","Istanbul|TR|İstanbul|Europe/Istanbul");
    }
    static PendingIntent action(Context c,String name){
        return PendingIntent.getBroadcast(c,0,new Intent(c,Widget.class).setAction(name),PendingIntent.FLAG_IMMUTABLE);
    }
    @Override public void onReceive(Context context,Intent intent){
        PendingResult result=goAsync();
        Context c=context.getApplicationContext();
        new Thread(()->{
            try { render(c,"refresh".equals(intent.getAction())); }
            finally { result.finish(); }
        }).start();
    }
    static JSONObject day(Context c,String[] f,LocalDate d,boolean force) throws Exception {
        SharedPreferences cache=c.getSharedPreferences("schedule",0);
        String key=f[1]+"-"+f[0]+"-"+YearMonth.from(d);
        String stored=cache.getString(key,null);
        boolean partial=stored!=null && !new JSONObject(stored).has(d.toString());
        if(stored==null || force || partial){
            String url=BASE+"/api/cagri_vakitleri?sehir="+uriPart(f[0])+"&ulke="+f[1]+"&ay="+d.getMonthValue()+"&yil="+d.getYear();
            if(partial) url=BASE+"/api/cagri_vakitleri?sehir="+uriPart(f[0])+"&ulke="+f[1]+"&tarih="+d;
            HttpURLConnection conn=(HttpURLConnection)new URL(url).openConnection();
            conn.setRequestProperty("Referer",BASE+"/embed/"+uriPart(f[0]));
            conn.setRequestProperty("User-Agent","CagriVakti-Android-Widget/1.4");
            conn.setConnectTimeout(3000);
            conn.setReadTimeout(4000);
            try (BufferedReader in=new BufferedReader(new InputStreamReader(conn.getInputStream(),"UTF-8"))){
                StringBuilder buf=new StringBuilder();
                String line;
                while((line=in.readLine())!=null) buf.append(line);
                JSONObject data=new JSONObject(buf.toString()).getJSONObject("data");
                JSONObject days=stored==null?new JSONObject():new JSONObject(stored);
                if(partial){
                    days.put(data.getString("tarih"),data.getJSONObject("vakitler"));
                }else{
                    JSONArray rows=data.getJSONArray("vakitler");
                    for(int i=0;i<rows.length();i++){
                        JSONObject row=rows.getJSONObject(i);
                        days.put(row.getString("tarih"),row);
                    }
                    if(!days.has(d.toString())){
                        cache.edit().putString(key,days.toString()).apply();
                        return day(c,f,d,false);
                    }
                }
                if(days.has(d.toString())){
                    stored=days.toString();
                    cache.edit().putString(key,stored).apply();
                }
            } catch(Exception e){ if(stored==null) throw e; }
            finally {conn.disconnect();}
        }
        return new JSONObject(stored).getJSONObject(d.toString());
    }
    static String uriPart(String text){return android.net.Uri.encode(text);}
    static synchronized void render(Context c,boolean force){
        AppWidgetManager mgr=AppWidgetManager.getInstance(c);
        ComponentName provider=new ComponentName(c,Widget.class);
        AlarmManager alarms=c.getSystemService(AlarmManager.class);
        PendingIntent tick=action(c,"tick");
        if(mgr.getAppWidgetIds(provider).length==0){alarms.cancel(tick);return;}
        String[] f=city(c).split("\\|");
        LocalDate date=null;
        String[] times=new String[6];
        long target=0;
        String label=null;
        String mahya=null;
        int next=-1;
        long update=System.currentTimeMillis()+900000;
        try{
            ZoneId zone=ZoneId.of(f[3]);
            date=LocalDate.now(zone);
            JSONObject today=day(c,f,date,force);
            long now=System.currentTimeMillis();
            int fasting=Ramadan.day(date);
            boolean tomorrowFast=Ramadan.day(date.plusDays(1))>0;
            for(int i=0;i<6;i++){
                String time=today.getString(KEYS[i]);
                long at=date.atTime(LocalTime.parse(time)).atZone(zone).toInstant().toEpochMilli();
                boolean focusFast=fasting>0;
                if(next<0 && at>now && (!focusFast || i==0 || i==4)){target=at;next=i;}
                times[i]=time;
            }
            long ikindi=date.atTime(LocalTime.parse(times[3])).atZone(zone).toInstant().toEpochMilli();
            if(fasting>0){
                mahya=next==0?"Hayırlı Sahurlar":next==4?(now<ikindi?"Hayırlı Oruçlar":"Hayırlı İftarlar"):
                    tomorrowFast?"Afiyet olsun":"İyi Bayramlar";
            } else if(tomorrowFast) mahya="Hoş Geldin Ramazan";
            if(fasting>0 && next<0){
                label="Allah kabul etsin";
                target=date.plusDays(1).atStartOfDay(zone).toInstant().toEpochMilli();
            } else if(next<0){
                LocalDate tomorrow=date.plusDays(1);
                String imsak=day(c,f,tomorrow,false).getString("imsak");
                label="Yarın imsak"+" · "+imsak;
                target=tomorrow.atTime(LocalTime.parse(imsak)).atZone(zone).toInstant().toEpochMilli();
            }
            else label=NAMES[next]+" · "+times[next];
            update=Math.min(target,date.plusDays(1).atStartOfDay(zone).toInstant().toEpochMilli())+1000;
            if(fasting>0 && now<ikindi) update=Math.min(update,ikindi+1000);
        }catch(Exception e){
            label=null;
        }
        Bitmap landmark="TR".equals(f[1]) ? provinceIcon(c,f[0]) : null;
        for(int id:mgr.getAppWidgetIds(provider)){
            android.os.Bundle options=mgr.getAppWidgetOptions(id);
            int width=options.getInt(AppWidgetManager.OPTION_APPWIDGET_MIN_WIDTH,250);
            int height=options.getInt(AppWidgetManager.OPTION_APPWIDGET_MAX_HEIGHT,110);
            RemoteViews portrait=layout(c,width,height,f[2],date,times,label,next,target,mahya,landmark);
            RemoteViews landscape=layout(c,options.getInt(AppWidgetManager.OPTION_APPWIDGET_MAX_WIDTH,width),
                options.getInt(AppWidgetManager.OPTION_APPWIDGET_MIN_HEIGHT,height),f[2],date,times,label,next,target,mahya,landmark);
            mgr.updateAppWidget(id,new RemoteViews(landscape,portrait));
        }
        alarms.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP,update,tick);
    }

    // The atlas contains nine columns. Decode only this province's tile.
    private static Bitmap provinceIcon(Context c, String key) {
        Properties index=new Properties();
        try (InputStream file=c.getAssets().open("provinces.txt")) {
            index.load(file);
            int tile=Integer.parseInt(index.getProperty(key,"-1"));
            if (tile<0 || tile>=81) return null;
            try (InputStream atlas=c.getAssets().open("provinces.webp")) {
                BitmapRegionDecoder decoder=BitmapRegionDecoder.newInstance(atlas,false);
                if (decoder==null) return null;
                try {
                    int side=decoder.getWidth()/9;
                    int x=(tile%9)*side, y=(tile/9)*side;
                    return decoder.decodeRegion(new Rect(x,y,x+side,y+side),null);
                } finally {
                    decoder.recycle();
                }
            }
        } catch (IOException | IllegalArgumentException e) {
            android.util.Log.w("Widget","İl görseli yüklenemedi",e);
            return null;
        }
    }

    static RemoteViews layout(Context c,int width,int height,String city,LocalDate date,
                              String[] times,String label,int next,long target,String mahya,Bitmap landmark){
        boolean slim=height<85;
        boolean compact=width<235 && !slim;
        boolean full=!compact && height>=105;
        boolean large=full && height>=165 && width>=280;
        boolean ready=label!=null;
        RemoteViews v=new RemoteViews(c.getPackageName(),large?R.layout.expanded:R.layout.widget);
        v.setOnClickPendingIntent(R.id.panel,PendingIntent.getActivity(c,0,new Intent(c,Settings.class),PendingIntent.FLAG_IMMUTABLE));
        v.setOnClickPendingIntent(R.id.refresh,action(c,"refresh"));
        v.setViewVisibility(R.id.header,slim?View.GONE:View.VISIBLE);
        boolean inHeader=!large && !slim && width>=265 && landmark!=null;
        v.setViewVisibility(R.id.header_landmark,inHeader?View.VISIBLE:View.GONE);
        if(inHeader) v.setImageViewBitmap(R.id.header_landmark,landmark);
        if(large) v.setImageViewBitmap(R.id.landmark,landmark);
        v.setTextViewText(R.id.city,large || inHeader ? city : "☾  "+city);
        v.setViewVisibility(R.id.date,compact?View.GONE:View.VISIBLE);
        if(date!=null) v.setTextViewText(R.id.date,date.format(DateTimeFormatter.ofPattern(
            large && width>=300?"d MMMM EEEE":"d MMM",new Locale("tr"))));
        v.setViewVisibility(R.id.row,full && ready?View.VISIBLE:View.GONE);
        v.setViewVisibility(R.id.timer,!compact && ready?View.VISIBLE:View.GONE);
        if(!large) v.setViewVisibility(R.id.compact_timer,compact && ready?View.VISIBLE:View.GONE);
        if(!ready){
            v.setTextViewText(R.id.next,slim?"Vakitler alınamadı":"Yenilemek için ↻");
            if(slim) v.setOnClickPendingIntent(R.id.panel,action(c,"refresh"));
            return v;
        }
        int fasting=Ramadan.day(date);
        boolean sahur=next==0 && fasting>0;
        boolean meal=fasting>0 && next<0;
        boolean showSign=mahya!=null && (large || (full && height>=145));
        v.setViewVisibility(R.id.mahya,showSign?View.VISIBLE:View.GONE);
        if(showSign) v.setTextViewText(R.id.mahya,mahya.toUpperCase(new Locale("tr")));
        boolean iftar=next==4 && fasting>0;
        if(fasting>0 && !compact) v.setTextViewText(R.id.date,"Ramazan · "+fasting+". gün");
        if(iftar) label="İftar · "+times[4];
        if(sahur && next==0) label="Sahur sonu · "+times[0];
        if(slim) label=width>=280?city+" · "+label:label.split(" · ")[0];
        if(full && (iftar || sahur)){
            label=iftar?"İftara kalan süre":"Sahurun bitmesine";
        } else if(large){
            label=next<0?"Yarın imsak "+label.substring(label.lastIndexOf(' ')+1):COUNTDOWN[next]+" kalan süre";
        } else if(full && next>=0) label=COUNTDOWN[next]+" kalan süre";
        if(meal) label=showSign && "Afiyet olsun".equals(mahya)?"Allah kabul etsin":"Afiyet olsun · Allah kabul etsin";
        v.setTextViewText(R.id.next,label);
        int timer=compact?R.id.compact_timer:R.id.timer;
        int sp=android.util.TypedValue.COMPLEX_UNIT_SP;
        v.setTextViewTextSize(timer,sp,large?(height>=205?39:28):width<175?16:slim?18:21);
        v.setTextViewTextSize(R.id.next,sp,large?(width>=355?14:12):width<250?12:14);
        v.setTextViewTextSize(R.id.city,sp,large?18:compact?13:16);
        v.setViewVisibility(timer,meal?View.GONE:View.VISIBLE);
        v.setChronometerCountDown(timer,true);
        v.setChronometer(timer,SystemClock.elapsedRealtime()+target-System.currentTimeMillis(),null,!meal);
        if(full){
            int pad=Math.round((large?(height>=205?6:3):2)*c.getResources().getDisplayMetrics().density);
            for(int i=0;i<6;i++){
                String name=fasting>0 && i==4?"İftar":NAMES[i];
                android.text.SpannableString cell=new android.text.SpannableString(name+"\n"+times[i]);
                if(large){
                    float scale=c.getResources().getDisplayMetrics().scaledDensity/c.getResources().getDisplayMetrics().density;
                    float size=Math.min(17,(width-28)/18f)/Math.max(1,scale);
                    v.setTextViewTextSize(IDS[i],sp,size);
                    cell.setSpan(new android.text.style.RelativeSizeSpan(.79f),0,name.length(),33);
                    if(next!=i) cell.setSpan(new android.text.style.ForegroundColorSpan(0xffb6c4da),0,name.length(),33);
                }
                v.setTextViewText(IDS[i],cell);
                v.setViewPadding(IDS[i],0,pad,0,pad);
                v.setInt(IDS[i],"setBackgroundResource",next==i?R.drawable.active:0);
                v.setTextColor(IDS[i],next==i?0xffffce68:0xffe5ebf6);
            }
        }
        return v;
    }
}
