package tr.com.cagrivakti.widget;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.webkit.*;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.widget.*;
import static android.Manifest.permission.*;
import static android.content.pm.PackageManager.PERMISSION_GRANTED;

public class MainActivity extends Activity {
    static final String SITE = "https://cagrivakti.com.tr";
    WebView web;
    LinearLayout updateBanner, controls;
    boolean screenMode;
    static final String SCREEN_PATH = "/ekran-koruyucu";

    void applyScreenMode(boolean active) {
        controls.setVisibility(active ? View.GONE : View.VISIBLE);
        web.setKeepScreenOn(active);
        View decor = getWindow().getDecorView();
        if (android.os.Build.VERSION.SDK_INT >= 30) {
            WindowInsetsController bars = getWindow().getInsetsController();
            if (bars == null) return;
            if (active) {
                bars.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
                bars.hide(WindowInsets.Type.systemBars());
            } else {
                bars.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_DEFAULT);
                bars.show(WindowInsets.Type.systemBars());
            }
        } else {
            decor.setSystemUiVisibility(active ? View.SYSTEM_UI_FLAG_FULLSCREEN |
                View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                : View.SYSTEM_UI_FLAG_VISIBLE);
        }
    }

    @Override public void onWindowFocusChanged(boolean focused) {
        super.onWindowFocusChanged(focused);
        if (focused && screenMode) applyScreenMode(true);
    }

    @Override protected void onPause() {
        web.setKeepScreenOn(false);
        super.onPause();
    }
    String origin;
    GeolocationPermissions.Callback location;
    PermissionRequest camera;

    boolean local(Uri uri) {
        return "https".equals(uri.getScheme()) && "cagrivakti.com.tr".equals(uri.getEncodedAuthority());
    }

    void external(Uri uri) {
        String scheme = uri.getScheme();
        if (!"https".equals(scheme) && !"mailto".equals(scheme) && !"tel".equals(scheme)) return;
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, uri).addCategory(Intent.CATEGORY_BROWSABLE));
        } catch (android.content.ActivityNotFoundException e) {
            Toast.makeText(this,"Bağlantı açılamadı",Toast.LENGTH_SHORT).show();
        }
    }

    final TextView[] tabs = new TextView[5];

    int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    void addTab(LinearLayout bar, int index, String label, int icon, String path) {
        TextView tab = tabs[index] = new TextView(this);
        tab.setText(label);
        tab.setTextSize(11);
        tab.setTypeface(android.graphics.Typeface.create("sans-serif-medium", 0));
        tab.setGravity(android.view.Gravity.CENTER);
        tab.setMaxLines(1);
        tab.setAutoSizeTextTypeUniformWithConfiguration(8,11,1,android.util.TypedValue.COMPLEX_UNIT_SP);
        tab.setCompoundDrawablesWithIntrinsicBounds(0,icon,0,0);
        tab.setCompoundDrawablePadding(dp(4));
        tab.setFocusable(true);
        tab.setOnClickListener(v -> {
            if (path == null) showTools();
            else web.loadUrl(SITE + path);
        });
        bar.addView(tab,new LinearLayout.LayoutParams(0,dp(55),1));
    }

    void highlight(int active) {
        for (int i=0;i<tabs.length;i++) {
            TextView tab=tabs[i];
            tab.setSelected(i==active);
            int color=i==active ? 0xffffda98 : 0xffbfd1da;
            tab.setTextColor(color);
            tab.setCompoundDrawableTintList(android.content.res.ColorStateList.valueOf(color));
            android.graphics.drawable.GradientDrawable bg=new android.graphics.drawable.GradientDrawable();
            bg.setCornerRadius(dp(16));
            bg.setColor(i==active ? 0xff202e32 : 0xff0b1d28);
            tab.setBackground(new android.graphics.drawable.RippleDrawable(
                android.content.res.ColorStateList.valueOf(0x25ffffff),bg,null));
        }
    }

    void selectPage(String url) {
        Uri uri=Uri.parse(url);
        String path=uri.getPath();
        boolean active=local(uri) && SCREEN_PATH.equals(path);
        if (active != screenMode) {
            screenMode=active;
            applyScreenMode(active);
        }
        if (path==null) path="";
        highlight(path.equals("/") ? 0 : path.contains("/imsakiye") ? 2 :
            path.startsWith("/kible-pusulasi") ? 3 :
            path.startsWith("/sehir") || path.startsWith("/ilce/") ? 1 : -1);
    }

    void showTools() {
        LinearLayout box=Panels.column(this);
        android.app.Dialog menu=Panels.sheet(this,"Diğer",box,null);
        Panels.text(box,"VAKİTLER",12,Panels.MINT);
        Panels.row(box,"Konum · "+Widget.city(this).split("[|]")[2],()->{
            menu.dismiss();
            startActivity(new Intent(this,Settings.class));
        });
        Panels.row(box,"Vakit bildirimleri",()->{menu.dismiss(); Reminders.settings(this,false);});
        Panels.row(box,"Kilit ekranı ve LiveBridge",()->{menu.dismiss(); Reminders.settings(this,true);});
        Panels.row(box,"Ekran koruyucu",()->{menu.dismiss(); web.loadUrl(SITE+SCREEN_PATH);});
        Panels.text(box,"UYGULAMA",12,Panels.MINT);
        Panels.row(box,"Hızlı ayarlara vakit ekle",()->{menu.dismiss(); PrayerTile.add(this);});
        Panels.row(box,"Widget’lar",()->{menu.dismiss(); Settings.widgets(this);});
        if(android.os.Build.VERSION.SDK_INT>=33)
            Panels.row(box,"Uygulama simgesi",()->{menu.dismiss(); Settings.iconChoice(this);});
        Panels.row(box,"Güncellemeler · "+getStringVersion(),()->{menu.dismiss(); Updates.check(this,null);});
        Panels.row(box,"Sayfayı yenile",()->{menu.dismiss(); web.reload();});
        menu.show();
    }

    String getStringVersion(){
        try {return getPackageManager().getPackageInfo(getPackageName(),0).versionName;}
        catch(android.content.pm.PackageManager.NameNotFoundException e){return "";}
    }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(0xff09151e);
        root.setOnApplyWindowInsetsListener((v,i) -> {
            v.setPadding(i.getSystemWindowInsetLeft(),i.getSystemWindowInsetTop(),
                         i.getSystemWindowInsetRight(),i.getSystemWindowInsetBottom());
            return i.consumeSystemWindowInsets();
        });
        updateBanner=new LinearLayout(this);
        updateBanner.setBackgroundColor(0xff192e40);
        updateBanner.setVisibility(android.view.View.GONE);
        web = new WebView(this);
        root.addView(web,new LinearLayout.LayoutParams(-1,0,1));
        controls = new LinearLayout(this);
        controls.setOrientation(LinearLayout.VERTICAL);
        controls.addView(updateBanner,-1,-2);
        LinearLayout bar = new LinearLayout(this);
        bar.setBackgroundColor(0xff0b1d28);
        bar.setPadding(dp(6),dp(4),dp(6),dp(4));
        addTab(bar,0,"Ana sayfa",R.drawable.tab_home,"/");
        addTab(bar,1,"Şehirler",R.drawable.tab_cities,"/sehir");
        addTab(bar,2,"İmsakiye",R.drawable.tab_calendar,"/imsakiye");
        addTab(bar,3,"Kıble",R.drawable.tab_compass,"/kible-pusulasi");
        addTab(bar,4,"Diğer",R.drawable.tab_more,null);
        highlight(-1);
        controls.addView(bar,-1,-2);
        root.addView(controls,-1,-2);
        setContentView(root);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        s.setUserAgentString(s.getUserAgentString()+" CagriVaktiAndroid/1.34 ImmersiveClock/1");
        web.setDownloadListener((url,ua,name,type,size) -> external(Uri.parse(url)));
        web.setWebViewClient(new WebViewClient() {
            @Override public void doUpdateVisitedHistory(WebView view,String url,boolean reload) {
                selectPage(url);
            }
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest r) {
                Uri uri = r.getUrl();
                if (!r.isForMainFrame() || local(uri)) return false;
                if (r.hasGesture()) external(uri);
                return true;
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
                Uri uri = r.getUrl();
                if ("js.yigitgulyurt.net.tr".equals(uri.getHost()) &&
                    "/cagrivakti/inappredirect.cagrivakti.js".equals(uri.getPath()))
                    return new WebResourceResponse("text/javascript","UTF-8",new java.io.ByteArrayInputStream(new byte[0]));
                return null;
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override public void onGeolocationPermissionsShowPrompt(String url, GeolocationPermissions.Callback cb) {
                if (!local(Uri.parse(url)) || location != null || camera != null) cb.invoke(url,false,false);
                else if (checkSelfPermission(ACCESS_COARSE_LOCATION)==PERMISSION_GRANTED) cb.invoke(url,true,false);
                else {
                    location = cb;
                    origin = url;
                    requestPermissions(new String[]{ACCESS_COARSE_LOCATION},1);
                }
            }
            @Override public void onPermissionRequest(PermissionRequest p) {
                if (!local(p.getOrigin()) || camera != null || location != null ||
                    !java.util.Arrays.asList(p.getResources()).contains(PermissionRequest.RESOURCE_VIDEO_CAPTURE)) p.deny();
                else if (checkSelfPermission(CAMERA)==PERMISSION_GRANTED)
                    p.grant(new String[]{PermissionRequest.RESOURCE_VIDEO_CAPTURE});
                else {
                    camera = p;
                    requestPermissions(new String[]{CAMERA},2);
                }
            }
            @Override public void onPermissionRequestCanceled(PermissionRequest p) {
                if (camera == p) camera = null;
            }
        });
        if (state != null && web.restoreState(state)!=null) {
            if (web.getUrl()!=null) selectPage(web.getUrl());
        } else {
            int card=getIntent().getIntExtra("card",0);
            web.loadUrl(SITE+Cards.PATHS[card>=0 && card<Cards.PATHS.length?card:0]);
            if(card==1) {
                try {
                    org.json.JSONObject daily=new org.json.JSONObject(getSharedPreferences(Cards.CACHE,0).getString("feed","{}")).getJSONObject("daily");
                    new android.app.AlertDialog.Builder(this).setTitle("Günün içeriği")
                        .setMessage(daily.getString("text")+"\n\n"+daily.getString("source"))
                        .setPositiveButton("Kapat",null).show();
                } catch(org.json.JSONException ignored) {}
            }
        }
    }

    @Override protected void onResume(){
        super.onResume();
        if (screenMode) applyScreenMode(true);
        android.content.SharedPreferences prefs=getSharedPreferences("prefs",0);
        if(prefs.getInt("mask",0)!=0 || prefs.getBoolean(LockScreen.KEY,false)) Reminders.refresh(this);
        Updates.check(this,updateBanner);
    }

    @Override public void onRequestPermissionsResult(int code,String[] permissions,int[] result) {
        boolean ok = result.length > 0 && result[0]==PERMISSION_GRANTED;
        if(code==3 && ok) Reminders.refresh(this);
        if(code==3) Toast.makeText(this,ok?"Bildirim izni verildi":"Bildirimler için Android ayarlarından izin verin",Toast.LENGTH_LONG).show();
        if (code==1 && location!=null) {
            location.invoke(origin,ok,false);
            location=null;
        }
        if (code==2 && camera!=null) {
            if (ok) camera.grant(new String[]{PermissionRequest.RESOURCE_VIDEO_CAPTURE});
            else camera.deny();
            camera=null;
        }
    }

    @Override protected void onSaveInstanceState(Bundle state) {
        super.onSaveInstanceState(state);
        web.saveState(state);
    }
    @Override public void onBackPressed() {
        if (web.canGoBack()) web.goBack();
        else if (screenMode) web.loadUrl(SITE+"/");
        else super.onBackPressed();
    }
    @Override protected void onDestroy() {
        ((LinearLayout)web.getParent()).removeView(web);
        web.destroy();
        super.onDestroy();
    }
}
