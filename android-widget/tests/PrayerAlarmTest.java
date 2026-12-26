package tr.com.cagrivakti.widget;

import java.time.*;
import java.util.*;

public class PrayerAlarmTest {
    public static void main(String[] args){
        ZoneId zone=ZoneId.of("Europe/Istanbul");
        LocalDate date=LocalDate.of(2026,12,31);
        Set<Integer> slots=new HashSet<>();
        for(int d=-1;d<PrayerAlarm.DAYS;d++)
            for(int i=0;i<6;i++) assert slots.add(PrayerAlarm.slot(date.plusDays(d),i));
        long due=PrayerAlarm.due(date,"17:34",zone,5);
        assert Instant.ofEpochMilli(due).atZone(zone).toLocalTime().equals(LocalTime.of(17,29));
        String[] times={"06:30","08:00","12:52","15:14","17:34","19:00"};
        for(int i=0;i<6;i++){
            long at=PrayerAlarm.due(date,times[i],zone,0);
            assert PrayerAlarm.nextIndex(date,times,zone,at-1)==i;
            assert PrayerAlarm.nextIndex(date,times,zone,at)==i+1;
        }
        assert PrayerAlarm.nextIndex(date.plusDays(1),times,zone,PrayerAlarm.due(date.plusDays(1),"00:00",zone,0))==0;
        assert PrayerAlarm.progress(500,500,1000)==0;
        assert PrayerAlarm.progress(500,750,1000)==500;
        assert PrayerAlarm.progress(500,1000,1000)==999;
        assert PrayerAlarm.progress(500,500,500)==0;
        long prayer=due+300000;
        assert !PrayerAlarm.eligible(due-1,due,5,0);
        assert PrayerAlarm.eligible(due,due,5,0);
        assert PrayerAlarm.eligible(prayer+120000,due,5,0);
        assert !PrayerAlarm.eligible(prayer+900000,due,5,0);
        assert !PrayerAlarm.eligible(prayer,prayer,0,prayer);
        assert PrayerAlarm.text("Güneş","08:00",0).equals("Güneş · 08:00");
        assert PrayerAlarm.text("Akşam","17:34",119999).endsWith("2 dakika kaldı");
        assert PrayerAlarm.due(date.plusDays(1),"00:05",zone,15)==PrayerAlarm.due(date,"23:50",zone,0);
    }
}
