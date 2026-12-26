package tr.com.cagrivakti.widget;

import android.app.*;
import android.content.*;
import android.content.pm.PackageInstaller;
import android.net.Uri;
import android.os.*;
import android.widget.*;
import java.io.*;
import java.net.*;
import java.security.MessageDigest;
import org.json.JSONObject;

public class UpdateActivity extends Activity {
    private static final int ACCESS=41, MAX_BYTES=32*1024*1024;
    private TextView message;
    private ProgressBar progress;
    private Button button;
    private volatile boolean cancelled;
    private boolean running;

    @Override public void onCreate(Bundle state){
        super.onCreate(state);
        requestWindowFeature(android.view.Window.FEATURE_NO_TITLE);
        getWindow().setBackgroundDrawable(new android.graphics.drawable.ColorDrawable(0));
        LinearLayout box=Panels.column(this);
        box.setBackground(Panels.surface(box,Panels.INK,22));
        Panels.text(box,"Güncelleme",22,Panels.WHITE);
        message=Panels.text(box,"",16,Panels.MUTED);
        progress=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);
        box.addView(progress,-1,-2);
        button=new Button(this);
        Panels.style(button,true);
        box.addView(button);
        setContentView(box);
        start();
    }

    private void start(){
        if(running) return;
        if(!getPackageManager().canRequestPackageInstalls()){
            message.setText("Güncelleme için Android ayarlarında Çağrı Vakti’ne bu kaynaktan uygulama yükleme izni verin. Ardından buraya dönün.");
            progress.setVisibility(android.view.View.GONE);
            button.setText("Ayarları aç");
            button.setOnClickListener(v->{
                try {
                    startActivityForResult(new Intent(android.provider.Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                        Uri.parse("package:"+getPackageName())),ACCESS);
                } catch(ActivityNotFoundException e){fallback();}
            });
            return;
        }
        running=true;
        progress.setVisibility(android.view.View.VISIBLE);
        progress.setIndeterminate(true);
        message.setText("Güncelleme kontrol ediliyor…");
        button.setText("İptal");
        button.setOnClickListener(v->{cancelled=true;finish();});
        new Thread(()->{
            try {
                install();
                runOnUiThread(this::finish);
            } catch(Exception e){
                runOnUiThread(()->{if(!cancelled && !isFinishing()) fallback();});
            }
        }).start();
    }

    @Override protected void onActivityResult(int request,int result,Intent data){
        super.onActivityResult(request,result,data);
        if(request==ACCESS) start();
    }

    @Override protected void onDestroy(){
        cancelled=true;
        super.onDestroy();
    }

    private void fallback(){
        message.setText("Güncelleme tamamlanamadı. Bağlantınızı ve yükleme iznini kontrol edin veya indirme sayfasını kullanın.");
        progress.setVisibility(android.view.View.GONE);
        button.setText("İndirme sayfasını aç");
        button.setOnClickListener(v->{
            try {startActivity(new Intent(Intent.ACTION_VIEW,Uri.parse(MainActivity.SITE+"/indir")));}
            catch(ActivityNotFoundException e){Toast.makeText(this,"cagrivakti.com.tr/indir",Toast.LENGTH_LONG).show();}
            finish();
        });
    }

    private void install() throws Exception {
        JSONObject release=Feed.get("android-release");
        String version=release.getString("version");
        int size=release.getInt("bytes");
        String digest=release.getString("sha256");
        if(!version.equals(getIntent().getStringExtra("version")) || !version.matches("[0-9]+([.][0-9]+){1,2}")
                || size<=0 || size>MAX_BYTES || !digest.matches("[a-f0-9]{64}")
                || release.getInt("code")<=getPackageManager().getPackageInfo(getPackageName(),0).versionCode)
            throw new IOException();
        PackageInstaller installer=getPackageManager().getPackageInstaller();
        PackageInstaller.SessionParams params=new PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL);
        params.setAppPackageName(getPackageName());
        params.setSize(size);
        if(Build.VERSION.SDK_INT>=31) params.setRequireUserAction(PackageInstaller.SessionParams.USER_ACTION_REQUIRED);
        HttpURLConnection conn=(HttpURLConnection)new URL(MainActivity.SITE+"/static/data/CagriVakti-"+version+".apk").openConnection();
        conn.setInstanceFollowRedirects(false);
        conn.setConnectTimeout(8000);
        conn.setReadTimeout(15000);
        conn.setRequestProperty("Accept-Encoding","identity");
        int id=-1;
        boolean committed=false;
        try {
            if(conn.getResponseCode()!=200 || cancelled) throw new IOException();
            id=installer.createSession(params);
            try(PackageInstaller.Session session=installer.openSession(id)){
                MessageDigest hash=MessageDigest.getInstance("SHA-256");
                runOnUiThread(()->{
                    message.setText("Sürüm "+version+" indiriliyor…");
                    progress.setIndeterminate(false);
                    progress.setMax(size);
                });
                try(InputStream in=conn.getInputStream(); OutputStream out=session.openWrite("base.apk",0,size)){
                    byte[] buf=new byte[16384];
                    int count,total=0;
                    while((count=in.read(buf))!=-1){
                        total+=count;
                        if(cancelled || total>size) throw new IOException();
                        hash.update(buf,0,count);
                        out.write(buf,0,count);
                        int done=total;
                        runOnUiThread(()->progress.setProgress(done));
                    }
                    if(total!=size || !digest.equals(String.format(java.util.Locale.ROOT,"%064x",
                            new java.math.BigInteger(1,hash.digest())))) throw new IOException();
                    session.fsync(out);
                }
                if(cancelled) throw new IOException();
                Intent callback=new Intent(this,Result.class);
                int flags=PendingIntent.FLAG_UPDATE_CURRENT;
                if(Build.VERSION.SDK_INT>=31) flags|=PendingIntent.FLAG_MUTABLE;
                session.commit(PendingIntent.getBroadcast(this,id,callback,flags).getIntentSender());
                committed=true;
            }
        } finally {
            conn.disconnect();
            if(id>=0 && !committed) installer.abandonSession(id);
        }
    }

    public static class Result extends BroadcastReceiver {
        @Override public void onReceive(Context c,Intent intent){
            int status=intent.getIntExtra(PackageInstaller.EXTRA_STATUS,PackageInstaller.STATUS_FAILURE);
            if(status==PackageInstaller.STATUS_PENDING_USER_ACTION){
                Intent confirm=intent.getParcelableExtra(Intent.EXTRA_INTENT);
                if(confirm!=null){
                    try {c.startActivity(confirm.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));return;}
                    catch(ActivityNotFoundException | SecurityException ignored){}
                }
            }
            String text=status==PackageInstaller.STATUS_SUCCESS?"Çağrı Vakti güncellendi":
                status==PackageInstaller.STATUS_FAILURE_ABORTED?"Güncelleme iptal edildi":
                status==PackageInstaller.STATUS_FAILURE_STORAGE?"Güncelleme için yeterli boş alan yok":
                "Güncelleme kurulamadı. Widget menüsünden tekrar deneyin.";
            Toast.makeText(c,text,Toast.LENGTH_LONG).show();
        }
    }
}
