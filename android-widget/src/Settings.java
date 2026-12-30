package tr.com.cagrivakti.widget;

import android.appwidget.AppWidgetManager;
import android.app.*;
import android.os.Bundle;
import android.widget.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.view.*;
import java.io.*;
import java.util.*;

public class Settings extends Activity {
    int dp(int value) { return Math.round(value * getResources().getDisplayMetrics().density); }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setBackgroundColor(0xff09151e);
        box.setPadding(dp(20),dp(20),dp(20),dp(16));
        box.setOnApplyWindowInsetsListener((v,insets) -> {
            v.setPadding(dp(20),dp(20)+insets.getSystemWindowInsetTop(),dp(20),dp(16)+insets.getSystemWindowInsetBottom());
            return insets;
        });
        setContentView(box);
        TextView title = new TextView(this);
        title.setText("Konum");
        title.setTextSize(26);
        title.setTypeface(getResources().getFont(R.font.aycatamga_bold));
        title.setTextColor(0xffffd18a);
        box.addView(title);
        TextView help = new TextView(this);
        help.setText("Widget, bildirimler ve kilit ekranı için şehir veya ilçe seçin.");
        help.setPadding(0,dp(12),0,dp(12));
        help.setTextColor(0xffc9dbe2);
        box.addView(help);
        TextView selected = new TextView(this);
        selected.setTextColor(0xff8adecb);
        selected.setTextSize(18);
        selected.setText("Seçili konum · "+Widget.city(this).split("\\|")[2]);
        box.addView(selected);
        addPicker(this,box,help,row->saveLocation(row,selected));
    }

    static void widgets(Activity a){
        AppWidgetManager mgr=a.getSystemService(AppWidgetManager.class);
        LinearLayout box=Panels.column(a);
        boolean pin=mgr.isRequestPinAppWidgetSupported();
        Panels.text(box,pin?"Ana ekrana eklemek istediğiniz widget’ı seçin.":"Ana ekrana basılı tutup Widget’lar bölümünden Çağrı Vakti’ni seçin.",15,Panels.MUTED);
        Dialog panel=Panels.sheet(a,"Widget’lar",box,null);
        for(int i=0;i<Cards.NAMES.length;i++){
            Class<?> type=Cards.TYPES[i];
            if(pin) Panels.row(box,Cards.NAMES[i],()->{
                if(mgr.requestPinAppWidget(new ComponentName(a,type),null,null)) panel.dismiss();
                else Toast.makeText(a,"Ana ekrandaki Widget’lar menüsünü kullanın.",Toast.LENGTH_LONG).show();
            });
            else Panels.text(box,Cards.NAMES[i],16,Panels.WHITE);
        }
        panel.show();
    }

    @android.annotation.TargetApi(33)
    static void iconChoice(Activity a) {
        LinearLayout box=Panels.column(a);
        Panels.text(box,"Varsayılan simge orijinal renklerini kullanır. Temalı simgenin renklerini telefonunuz belirler.",15,Panels.MUTED);
        PackageManager pm=a.getPackageManager();
        ComponentName color=new ComponentName(a,a.getPackageName()+".ColorLauncher");
        ComponentName theme=new ComponentName(a,a.getPackageName()+".ThemeLauncher");
        CheckBox option=new CheckBox(a);
        option.setText("Telefon temasına uyumlu simge");
        option.setChecked(pm.getComponentEnabledSetting(theme)==PackageManager.COMPONENT_ENABLED_STATE_ENABLED);
        option.setOnClickListener(v->{
            boolean themed=option.isChecked();
            int flags=PackageManager.DONT_KILL_APP;
            try {
                // Change both aliases together. Widget and notification intents still target MainActivity.
                pm.setComponentEnabledSettings(Arrays.asList(
                    new PackageManager.ComponentEnabledSetting(themed?theme:color,PackageManager.COMPONENT_ENABLED_STATE_ENABLED,flags),
                    new PackageManager.ComponentEnabledSetting(themed?color:theme,PackageManager.COMPONENT_ENABLED_STATE_DISABLED,flags)));
                Toast.makeText(a,themed?"Temalı simge seçildi":"Renkli simge seçildi",Toast.LENGTH_SHORT).show();
            } catch(IllegalArgumentException | SecurityException error) {
                option.setChecked(!themed);
                Toast.makeText(a,"Simge değiştirilemedi",Toast.LENGTH_SHORT).show();
            }
        });
        Panels.style(option,false);
        box.addView(option);
        Panels.sheet(a,"Uygulama simgesi",box,null).show();
    }

    static void addPicker(Activity activity,LinearLayout box,TextView help,java.util.function.Consumer<String> choose){
        EditText search = new EditText(activity);
        search.setHint("İl, ilçe, şehir veya ülke ara");
        search.setSingleLine();
        Panels.style(search,false);
        search.setHintTextColor(Panels.MUTED);
        box.addView(search);
        ListView list = new ListView(activity);
        box.addView(list,new LinearLayout.LayoutParams(-1,0,1));
        final CityPicker picker;
        try (BufferedReader labels = new BufferedReader(new InputStreamReader(activity.getAssets().open("countries.txt"),"UTF-8"));
             BufferedReader rows = new BufferedReader(new InputStreamReader(activity.getAssets().open("cities.txt"),"UTF-8"))) {
            picker=new CityPicker(labels,rows);
        } catch(IOException ex) { help.setText("Şehirler okunamadı."); return; }
        Map<String,String> cities=picker.cities;
        final int[] previous={0,0};
        final String back="‹  Tüm konumlar";
        ArrayAdapter<String> adapter = new ArrayAdapter<>(activity,android.R.layout.simple_list_item_1,new ArrayList<>());
        list.setDivider(new android.graphics.drawable.ColorDrawable(0xff203743));
        list.setDividerHeight(1);
        list.setAdapter(adapter);
        search.addTextChangedListener(new android.text.TextWatcher(){
            public void beforeTextChanged(CharSequence s,int start,int count,int after){}
            public void onTextChanged(CharSequence s,int start,int before,int count){}
            public void afterTextChanged(android.text.Editable text){
                adapter.clear();
                adapter.addAll(picker.results(text.toString()));
                list.setSelection(0);
            }
        });
        search.setText("");
        list.setOnItemClickListener((parent,v,pos,id)->{
            String name=adapter.getItem(pos);
            if (back.equals(name)) {
                adapter.clear();
                adapter.addAll(picker.root);
                list.setSelectionFromTop(previous[0],previous[1]);
                return;
            }
            if (picker.groups.containsKey(name)) {
                previous[0]=list.getFirstVisiblePosition();
                previous[1]=list.getChildAt(0).getTop();
                adapter.clear();
                adapter.add(back);
                adapter.addAll(picker.groups.get(name));
                list.setSelection(0);
                return;
            }
            List<String> children=picker.districts.get(name);
            if(children==null){
                choose.accept(cities.get(name));
                return;
            }
            String[] choices=new String[children.size()+1];
            choices[0]="Merkez";
            for(int j=0;j<children.size();j++){
                String display=children.get(j);
                choices[j+1]=display.substring(display.indexOf(" › ")+3,display.lastIndexOf(" · "));
            }
            LinearLayout options=Panels.column(activity);
            Dialog panel=Panels.sheet(activity,name.split(" · ")[0]+" · İlçe seç",options,null);
            for(int i=0;i<choices.length;i++){
                String row=cities.get(i==0?name:children.get(i-1));
                Panels.row(options,choices[i],()->{choose.accept(row); panel.dismiss();});
            }
            panel.show();
        });
    }
    void saveLocation(String row, TextView selected){
        getSharedPreferences("prefs",0).edit().putString("city",row).apply();
        selected.setText("Seçili konum · "+row.split("\\|")[2]);
        sendBroadcast(new Intent(this,Widget.class).setAction("city"));
        Reminders.refresh(this);
        Toast.makeText(this,"Konum kaydedildi",Toast.LENGTH_SHORT).show();
    }
}
