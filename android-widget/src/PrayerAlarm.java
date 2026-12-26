package tr.com.cagrivakti.widget;

import java.time.*;

final class PrayerAlarm {
    static final int DAYS=3;
    static long due(LocalDate day,String time,ZoneId zone,int lead){
        return day.atTime(LocalTime.parse(time)).atZone(zone).minusMinutes(lead).toInstant().toEpochMilli();
    }
    static int nextIndex(LocalDate date,String[] times,ZoneId zone,long now){
        for(int i=0;i<times.length;i++)
            if(due(date,times[i],zone,0)>now) return i;
        return times.length;
    }
    static int progress(long start,long now,long end){
        if(end<=start || now<=start) return 0;
        return (int)Math.min(999,1000L*(now-start)/(end-start));
    }
    static int slot(LocalDate day,int index){
        // Keep yesterday's slots distinct even when an alarm arrives after midnight.
        return 100+6*Math.floorMod((int)day.toEpochDay(),DAYS+1)+index;
    }
    static boolean eligible(long now,long due,int lead,long lastPrayer){
        long prayer=due+lead*60000L;
        return now>=due && now<prayer+15*60000L && prayer>lastPrayer;
    }
    static String text(String name,String time,long remaining){
        if(remaining<=0) return name+" · "+time;
        return name+" · "+time+" · "+((remaining+59999)/60000)+" dakika kaldı";
    }
}
