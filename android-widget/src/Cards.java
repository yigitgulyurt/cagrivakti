package tr.com.cagrivakti.widget;

import android.app.PendingIntent;
import android.appwidget.*;
import android.content.*;
import android.widget.RemoteViews;
import java.time.*;
import java.time.format.DateTimeFormatter;
import java.util.Locale;
import org.json.JSONObject;

public class Cards extends AppWidgetProvider {
    static final String CACHE="cards16";
    public static class Daily extends Cards {}
    public static class Religious extends Cards {}
    public static class National extends Cards {}
    public static class Compass extends Cards {}
    static final Class<?>[] TYPES={Widget.class,Daily.class,Religious.class,National.class,Compass.class};
    static final String[] NAMES={"Namaz vakitleri","Günün içeriği","Dini günler","Milli günler","Kıble pusulası"};
    static final String[] PATHS={"/","/","/dini-gunler","/milli-gunler","/kible-pusulasi"};

    @Override public void onReceive(Context c,Intent intent){
        PendingResult result=goAsync();
        new Thread(()->{
            try { update(c); }
            finally { result.finish(); }
        }).start();
    }

    static synchronized JSONObject data(Context c) throws Exception {
        SharedPreferences prefs=c.getSharedPreferences(CACHE,0);
        ServerClock.sync(c);
        String day=ServerClock.today(c,ZoneId.of("Europe/Istanbul")).toString();
        if(day.equals(prefs.getString("day",""))) return new JSONObject(prefs.getString("feed","{}"));
        JSONObject feed=Feed.get("android-cards");
        prefs.edit().putString("day",feed.getString("day")).putString("feed",feed.toString()).apply();
        return feed;
    }

    void update(Context c){
        AppWidgetManager mgr=AppWidgetManager.getInstance(c);
        ComponentName component=new ComponentName(c,getClass());
        if(mgr.getAppWidgetIds(component).length==0) return;
        int i=java.util.Arrays.asList(TYPES).indexOf(getClass());
        String title=NAMES[i], body="Kıbleni bul", footer="Pusulayı aç   →";
        String detail="Konumunla Kâbe yönünü belirle.", count="";
        String following="";
        Locale tr=new Locale("tr");
        if(i!=4) try {
            JSONObject feed=data(c);
            if(i==1){
                JSONObject daily=feed.getJSONObject("daily");
                String type=daily.optString("type");
                title="ayet".equals(type)?"Günün ayeti":"hadis".equals(type)?"Günün hadisi":"Günün sözü";
                body=daily.getString("text").trim();
                if(!body.startsWith("“") && !body.startsWith("\"")) body="“"+body+"”";
                detail=feed.getString("day");
                footer=daily.getString("source");
            }else{
                JSONObject event=feed.getJSONObject(i==2?"religious":"national");
                body=event.getString("name");
                int n=event.getInt("days");
                detail=LocalDate.parse(event.getString("date")).format(DateTimeFormatter.ofPattern("d MMMM yyyy · EEEE",tr));
                count=n==0?"Bugün":n==1?"Yarın":n+"\ngün kaldı";
                JSONObject after=event.optJSONObject("following");
                footer="Takvimi aç   →";
                if(after!=null){
                    String when=LocalDate.parse(after.getString("date")).format(DateTimeFormatter.ofPattern("d MMM",tr));
                    following="Sırada   ·   "+when+"   "+after.getString("name");
                }
            }
        } catch(Exception e){
            body="İçerik alınamadı";
            detail="";
            footer="Uygulamayı aç  →";
        }
        Intent open=new Intent(c,MainActivity.class).putExtra("card",i);
        PendingIntent tap=PendingIntent.getActivity(c,i,open,PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
        for(int id:mgr.getAppWidgetIds(component)){
            android.os.Bundle options=mgr.getAppWidgetOptions(id);
            int w=options.getInt(AppWidgetManager.OPTION_APPWIDGET_MIN_WIDTH,240);
            int h=options.getInt(AppWidgetManager.OPTION_APPWIDGET_MAX_HEIGHT,115);
            String line=following.isEmpty()?footer:following;
            RemoteViews portrait=render(c,i,w,h,title,body,detail,count,line,tap);
            RemoteViews landscape=render(c,i,options.getInt(AppWidgetManager.OPTION_APPWIDGET_MAX_WIDTH,w),
                options.getInt(AppWidgetManager.OPTION_APPWIDGET_MIN_HEIGHT,h),title,body,detail,count,line,tap);
            mgr.updateAppWidget(id,new RemoteViews(landscape,portrait));
        }
    }

    RemoteViews render(Context c,int i,int w,int h,String title,String body,String detail,String count,String line,PendingIntent tap){
        boolean full=i!=1 && w>=260 && h>=145;
        int layout = full ? R.layout.feature : R.layout.card;
        if (i == 1) layout = R.layout.daily;
        if (i == 3) layout = full ? R.layout.national_feature : R.layout.national_card;
        RemoteViews v = new RemoteViews(c.getPackageName(), layout);
        if(i==1){
            if(!detail.isEmpty() && w>=245){
                String pattern=w>=340?"d MMMM EEEE":"d MMM";
                v.setTextViewText(R.id.date,LocalDate.parse(detail).format(
                    DateTimeFormatter.ofPattern(pattern,new Locale("tr"))));
            }
            v.setViewVisibility(R.id.book,w>=220 && h>=130?0:8);
            v.setViewVisibility(R.id.ornament,h>=165 && body.length()<155?0:8);
            if(w>=340 && h>=180) v.setTextViewTextSize(R.id.heading,android.util.TypedValue.COMPLEX_UNIT_SP,18);
        }else{
            v.setInt(R.id.panel,"setBackgroundResource",i==2?R.drawable.religious:i==3?R.drawable.national:R.drawable.compass);
            v.setTextColor(R.id.heading,i==2?0xffffda81:i==3?0xffffa7aa:0xff8ef0e4);
            if(full){
                v.setImageViewResource(R.id.art,i==2?R.drawable.religious_dial:i==3?R.drawable.national_dial:R.drawable.compass_dial);
                v.setTextViewText(R.id.detail,detail);
                android.text.SpannableString badge=new android.text.SpannableString(count);
                int split=count.indexOf('\n');
                if(split>0) badge.setSpan(new android.text.style.RelativeSizeSpan(2.25f),0,split,33);
                v.setTextViewTextSize(R.id.days,android.util.TypedValue.COMPLEX_UNIT_SP,
                    Math.min(w/28f,(h-60)/10f));
                v.setTextViewText(R.id.days,badge);
                if(i==4) v.setTextColor(R.id.footer,0xff8ef0e4);
            }else if(!count.isEmpty()){
                line=detail.split(" · ")[0]+" · "+count.replace('\n',' ');
            }
        }
        v.setTextViewText(R.id.heading,title);
        v.setTextViewText(R.id.body,body);
        v.setTextViewText(R.id.footer,line);
        v.setOnClickPendingIntent(R.id.panel,tap);
        return v;
    }
}
