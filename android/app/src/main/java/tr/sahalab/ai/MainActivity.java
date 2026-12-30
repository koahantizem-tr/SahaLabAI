package tr.sahalab.ai;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.webkit.*;
import android.util.Base64;
import java.io.*;
import java.net.*;
import java.util.concurrent.*;

public class MainActivity extends Activity {
    WebView page;
    final ExecutorService io=Executors.newFixedThreadPool(5);
    @Override protected void onCreate(Bundle state){
        super.onCreate(state);
        getWindow().setStatusBarColor(0xff080f1a);
        page=new WebView(this);
        page.setBackgroundColor(0xff080f1a);
        page.setOnApplyWindowInsetsListener((v,in)->{
            v.setPadding(in.getSystemWindowInsetLeft(),in.getSystemWindowInsetTop(),in.getSystemWindowInsetRight(),in.getSystemWindowInsetBottom());
            return in.consumeSystemWindowInsets();
        });
        setContentView(page);
        page.getSettings().setJavaScriptEnabled(true);
        page.getSettings().setDomStorageEnabled(true);
        page.getSettings().setAllowFileAccess(false);
        page.getSettings().setAllowContentAccess(false);
        page.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView w,WebResourceRequest request){
                if(request.hasGesture()&&"https".equals(request.getUrl().getScheme())){
                    try{startActivity(new Intent(Intent.ACTION_VIEW,request.getUrl()));}catch(Exception ignored){}
                }
                return true;
            }
        });
        page.addJavascriptInterface(new Bridge(),"Device");
        page.loadUrl("file:///android_asset/radar.html");
    }
    public class Bridge {
        @JavascriptInterface public void read(int id,String address){
            io.execute(()->{
                HttpURLConnection c=null;
                int status=0;
                String result="";
                try{
                    URL url=new URL(address);
                    String h=url.getHost();
                    if(!url.getProtocol().equals("https")||!(h.equals("sportscore.com")||h.equals("api.openligadb.de")||h.equals("raw.githubusercontent.com")))return;
                    c=(HttpURLConnection)url.openConnection();
                    c.setRequestProperty("Accept","application/json");
                    c.setConnectTimeout(7000);c.setReadTimeout(14000);
                    status=c.getResponseCode();
                    if(status==200)try(InputStream in=c.getInputStream();ByteArrayOutputStream out=new ByteArrayOutputStream()){
                        byte[] buf=new byte[16384];int n;
                        while((n=in.read(buf))!=-1)out.write(buf,0,n);
                        result=Base64.encodeToString(out.toByteArray(),Base64.NO_WRAP);
                    }
                }catch(Exception ignored){}finally{if(c!=null)c.disconnect();}
                String js="receive("+id+","+status+",'"+result+"')";
                runOnUiThread(()->{if(!isDestroyed())page.evaluateJavascript(js,null);});
            });
        }
    }
    @Override public void onBackPressed(){
        page.evaluateJavascript("typeof closePanel==='function' && closePanel()",s->{if(!"true".equals(s))finish();});
    }
    @Override protected void onDestroy(){io.shutdownNow();page.destroy();super.onDestroy();}
}
