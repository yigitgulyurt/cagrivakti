package tr.com.cagrivakti.widget;

import android.app.*;
import android.content.*;
import android.net.Uri;
import android.widget.*;
import android.view.View;
import org.json.JSONObject;

final class Updates {
    static void check(Activity a, LinearLayout banner) {
        SharedPreferences prefs=a.getSharedPreferences("updates",0);
        long age=System.currentTimeMillis()-prefs.getLong("checked",0);
        boolean manual=banner==null;
        if(manual) Toast.makeText(a,"Sürüm kontrol ediliyor…",Toast.LENGTH_SHORT).show();
        new Thread(()->{
            try{
                JSONObject release;
                if(!manual && age>=0 && age<21600000 && prefs.contains("release")){
                    release=new JSONObject(prefs.getString("release","{}"));
                }else{
                    release=Feed.get("android-release");
                    prefs.edit().putLong("checked",System.currentTimeMillis()).putString("release",release.toString()).apply();
                }
                String version=release.getString("version");
                if(!version.matches("[0-9]+([.][0-9]+){1,2}")) throw new IllegalArgumentException();
                int installed=a.getPackageManager().getPackageInfo(a.getPackageName(),0).versionCode;
                boolean newer=release.getInt("code")>installed;
                String notes=release.getString("notes");
                a.runOnUiThread(()->{
                    if(a.isFinishing() || a.isDestroyed()) return;
                    if(!newer){
                        if(manual) Toast.makeText(a,"En güncel sürümü kullanıyorsunuz.",Toast.LENGTH_SHORT).show();
                        else banner.setVisibility(View.GONE);
                        return;
                    }
                    if(manual) show(a,version,notes);
                    else {
                        if(deferred(prefs,version)){
                            banner.setVisibility(View.GONE);
                            return;
                        }
                        banner.removeAllViews();
                        Button action=link(a,version+" hazır  ·  Güncelle",0xffffd185);
                        action.setOnClickListener(v->show(a,version,notes));
                        banner.addView(action,new LinearLayout.LayoutParams(0,-2,1));
                        Button later=link(a,"Daha sonra",0xffc1d3e2);
                        later.setOnClickListener(v->{
                            defer(a,version);
                            banner.setVisibility(View.GONE);
                        });
                        banner.addView(later,-2,-2);
                        banner.setVisibility(View.VISIBLE);
                    }
                });
            }catch(Exception e){
                if(manual) a.runOnUiThread(()->Toast.makeText(a,"Sürüm kontrol edilemedi. Tekrar deneyin.",Toast.LENGTH_SHORT).show());
            }
        }).start();
    }

    private static Button link(Activity a,String label,int color){
        Button button=new Button(a,null,android.R.attr.borderlessButtonStyle);
        button.setText(label);
        button.setAllCaps(false);
        button.setTextColor(color);
        return button;
    }

    private static boolean deferred(SharedPreferences prefs,String version){
        return version.equals(prefs.getString("laterVersion",""))
            && System.currentTimeMillis()<prefs.getLong("laterUntil",0);
    }

    private static void defer(Activity a,String version){
        a.getSharedPreferences("updates",0).edit().putString("laterVersion",version)
            .putLong("laterUntil",System.currentTimeMillis()+86400000L).apply();
        if(a instanceof MainActivity) ((MainActivity)a).updateBanner.setVisibility(View.GONE);
    }

    static void show(Activity a,String version,String notes){
        new AlertDialog.Builder(a).setTitle("Çağrı Vakti "+version)
            .setMessage(notes+"\n\nİndirme bitince APK dosyasını açıp Güncelle’ye dokunun. Mevcut uygulamayı kaldırmayın.")
            .setNegativeButton("Daha sonra",(d,i)->defer(a,version))
            .setPositiveButton("APK’yı indir",(d,i)->{
                Uri url=Uri.parse(MainActivity.SITE+"/static/data/CagriVakti-"+version+".apk");
                try { a.startActivity(new Intent(Intent.ACTION_VIEW,url)); }
                catch(ActivityNotFoundException e){ Toast.makeText(a,"Tarayıcı bulunamadı",Toast.LENGTH_LONG).show(); }
            }).show();
    }
}
