package tr.com.cagrivakti.widget;

import android.appwidget.AppWidgetManager;
import android.app.*;
import android.os.Bundle;
import android.widget.*;
import android.content.*;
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
        title.setText("☾  Çağrı Vakti");
        title.setTextSize(26);
        title.setTextColor(0xffffd18a);
        box.addView(title);
        TextView help = new TextView(this);
        help.setText("İl seçip merkez veya ilçeye dokunun. İlçe adını doğrudan da arayabilirsiniz. Seçim namaz vakitleri için geçerlidir.");
        help.setPadding(0,dp(12),0,dp(12));
        help.setTextColor(0xffc9dbe2);
        box.addView(help);
        TextView selected = new TextView(this);
        selected.setTextColor(0xff8adecb);
        selected.setTextSize(18);
        selected.setText("Seçili konum · "+Widget.city(this).split("\\|")[2]);
        box.addView(selected);
        AppWidgetManager mgr = getSystemService(AppWidgetManager.class);
        Button updates=new Button(this);
        updates.setAllCaps(false);
        updates.setText("Güncellemeleri kontrol et");
        updates.setOnClickListener(v->Updates.check(this,null));
        box.addView(updates);
        if (mgr.isRequestPinAppWidgetSupported()) {
            Button add = new Button(this);
            add.setText("Widget seç ve ekle");
            add.setOnClickListener(v -> new AlertDialog.Builder(this).setTitle("Ana ekrana ekle")
                .setItems(Cards.NAMES,(d,i)->mgr.requestPinAppWidget(new ComponentName(this,Cards.TYPES[i]),null,null))
                .show());
            box.addView(add);
        }
        addPicker(this,box,help,row->saveLocation(row,selected));
    }

    static void addPicker(Activity activity,LinearLayout box,TextView help,java.util.function.Consumer<String> choose){
        EditText search = new EditText(activity);
        search.setHint("İl, ilçe veya şehir ara");
        search.setSingleLine();
        box.addView(search);
        ListView list = new ListView(activity);
        box.addView(list,new LinearLayout.LayoutParams(-1,0,1));
        Map<String,String> cities = new LinkedHashMap<>();
        Map<String,List<String>> districts = new HashMap<>();
        try (BufferedReader reader = new BufferedReader(new InputStreamReader(activity.getAssets().open("cities.txt"),"UTF-8"))) {
            String line;
            while ((line=reader.readLine())!=null) {
                String[] f=line.split("\\|");
                String name=f[2]+" · "+f[1];
                cities.put(name,line);
                int sep=f[2].indexOf(" › ");
                if(sep>=0) districts.computeIfAbsent(f[2].substring(0,sep)+" · "+f[1],
                        ignored -> new ArrayList<>()).add(name);
            }
        } catch(IOException ex) { help.setText("Şehirler okunamadı."); }
        ArrayAdapter<String> adapter = new ArrayAdapter<>(activity,android.R.layout.simple_list_item_1,new ArrayList<>());
        list.setAdapter(adapter);
        search.addTextChangedListener(new android.text.TextWatcher(){
            public void beforeTextChanged(CharSequence s,int start,int count,int after){}
            public void onTextChanged(CharSequence s,int start,int before,int count){}
            public void afterTextChanged(android.text.Editable text){
                String q=normalize(text.toString().trim());
                adapter.clear();
                for(String name:cities.keySet()) {
                    if(q.isEmpty() && name.contains(" › ")) continue;
                    if(normalize(name).contains(q)) adapter.add(name);
                }
            }
        });
        search.setText("");
        list.setOnItemClickListener((parent,v,pos,id)->{
            String name=adapter.getItem(pos);
            List<String> children=districts.get(name);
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
            new AlertDialog.Builder(activity).setTitle(name.split(" · ")[0]+" · İlçe seç")
                .setItems(choices,(dialog,index)->choose.accept(
                    cities.get(index==0?name:children.get(index-1))))
                .setNegativeButton("Vazgeç",null).show();
        });
    }
    void saveLocation(String row, TextView selected){
        getSharedPreferences("prefs",0).edit().putString("city",row).apply();
        selected.setText("Seçili konum · "+row.split("\\|")[2]);
        sendBroadcast(new Intent(this,Widget.class).setAction("city"));
        Reminders.refresh(this);
        Toast.makeText(this,"Konum kaydedildi",Toast.LENGTH_SHORT).show();
    }
    static String normalize(String s){
        return java.text.Normalizer.normalize(s.toLowerCase(Locale.ROOT),java.text.Normalizer.Form.NFD)
                .replaceAll("\\p{M}","").replace('ı','i').replaceAll("[^a-z0-9]", "");
    }
}
