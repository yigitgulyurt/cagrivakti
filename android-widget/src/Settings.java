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
        help.setText("Şehir seçimi namaz vakitleri içindir. Diğer kartlar Türkiye takvimini kullanır.");
        help.setPadding(0,dp(12),0,dp(12));
        help.setTextColor(0xffc9dbe2);
        box.addView(help);
        TextView selected = new TextView(this);
        selected.setTextColor(0xff8adecb);
        selected.setTextSize(18);
        selected.setText("Seçili şehir · "+Widget.city(this).split("\\|")[2]);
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
        EditText search = new EditText(this);
        search.setHint("Şehir ara");
        search.setSingleLine();
        box.addView(search);
        ListView list = new ListView(this);
        box.addView(list,new LinearLayout.LayoutParams(-1,0,1));
        Map<String,String> cities = new LinkedHashMap<>();
        try (BufferedReader reader = new BufferedReader(new InputStreamReader(getAssets().open("cities.txt"),"UTF-8"))) {
            String line;
            while ((line=reader.readLine())!=null) {
                String[] f=line.split("\\|");
                cities.put(f[2]+" · "+f[1],line);
            }
        } catch(IOException ex) { help.setText("Şehirler okunamadı."); }
        ArrayAdapter<String> adapter = new ArrayAdapter<>(this,android.R.layout.simple_list_item_1,new ArrayList<>(cities.keySet()));
        list.setAdapter(adapter);
        search.addTextChangedListener(new android.text.TextWatcher(){
            public void beforeTextChanged(CharSequence s,int start,int count,int after){}
            public void onTextChanged(CharSequence s,int start,int before,int count){}
            public void afterTextChanged(android.text.Editable text){
                String q=normalize(text.toString().trim());
                adapter.clear();
                for(String name:cities.keySet()) if(normalize(name).contains(q)) adapter.add(name);
            }
        });
        list.setOnItemClickListener((parent,v,pos,id)->{
            String name=adapter.getItem(pos);
            getSharedPreferences("prefs",0).edit().putString("city",cities.get(name)).apply();
            selected.setText("Seçili şehir · "+name);
            sendBroadcast(new Intent(this,Widget.class).setAction("city"));
            Toast.makeText(this,"Şehir kaydedildi",Toast.LENGTH_SHORT).show();
        });
    }
    String normalize(String s){
        return java.text.Normalizer.normalize(s.toLowerCase(Locale.ROOT),java.text.Normalizer.Form.NFD)
                .replaceAll("\\p{M}","").replace('ı','i');
    }
}
