package tr.com.cagrivakti.widget;

import java.net.*;
import java.io.*;
import org.json.JSONObject;

final class Feed {
    static JSONObject get(String path) throws Exception {
        HttpURLConnection conn=(HttpURLConnection)new URL(MainActivity.SITE+"/api/"+path).openConnection();
        conn.setRequestProperty("Referer",MainActivity.SITE+"/");
        conn.setRequestProperty("User-Agent","CagriVakti-Android/1.34");
        boolean clock = path.equals("time");
        conn.setConnectTimeout(clock ? 1300 : 3000);
        conn.setReadTimeout(clock ? 1500 : 4000);
        conn.setUseCaches(false);
        conn.setInstanceFollowRedirects(false);
        try(BufferedReader in=new BufferedReader(new InputStreamReader(conn.getInputStream(),"UTF-8"))){
            StringBuilder body=new StringBuilder();
            String line;
            while((line=in.readLine())!=null) body.append(line);
            return new JSONObject(body.toString());
        } finally { conn.disconnect(); }
    }
}
