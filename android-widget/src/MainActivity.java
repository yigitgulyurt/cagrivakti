package tr.com.cagrivakti.widget;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.webkit.*;
import android.widget.*;
import static android.Manifest.permission.*;
import static android.content.pm.PackageManager.PERMISSION_GRANTED;

public class MainActivity extends Activity {
    static final String SITE = "https://cagrivakti.com.tr";
    WebView web;
    LinearLayout updateBanner;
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

    void button(LinearLayout bar, String text, Runnable action) {
        Button b = new Button(this, null, android.R.attr.borderlessButtonStyle);
        b.setAllCaps(false);
        b.setText(text);
        b.setTextColor(0xffabefda);
        b.setOnClickListener(v -> action.run());
        bar.addView(b,new LinearLayout.LayoutParams(0,-2,1));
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
        root.addView(updateBanner,-1,-2);
        LinearLayout bar = new LinearLayout(this);
        button(bar,"Ana sayfa",() -> web.loadUrl(SITE+"/"));
        button(bar,"Widget",() -> startActivity(new Intent(this,Settings.class)));
        button(bar,"Bildirim",() -> Reminders.settings(this));
        button(bar,"Yenile",web::reload);
        root.addView(bar,-1,-2);
        setContentView(root);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        s.setUserAgentString(s.getUserAgentString()+" CagriVaktiAndroid/1.17");
        web.setDownloadListener((url,ua,name,type,size) -> external(Uri.parse(url)));
        web.setWebViewClient(new WebViewClient() {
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
        if (state == null || web.restoreState(state)==null) {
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
        if(getSharedPreferences("prefs",0).getInt("mask",0)!=0) Reminders.refresh(this);
        Updates.check(this,updateBanner);
    }

    @Override public void onRequestPermissionsResult(int code,String[] permissions,int[] result) {
        boolean ok = result.length > 0 && result[0]==PERMISSION_GRANTED;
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
        else super.onBackPressed();
    }
    @Override protected void onDestroy() {
        ((LinearLayout)web.getParent()).removeView(web);
        web.destroy();
        super.onDestroy();
    }
}
