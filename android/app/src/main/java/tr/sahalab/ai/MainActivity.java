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
    static volatile boolean visible;
    @Override protected void onResume(){super.onResume();visible=true;}
    @Override protected void onPause(){visible=false;super.onPause();}
    WebView page;
    final ExecutorService io=Executors.newFixedThreadPool(5);
    @Override protected void onCreate(Bundle state){
        super.onCreate(state);
        getWindow().addFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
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
        private synchronized String installation() throws Exception{
            String id=vault("read","","installation10");
            if(id==null){
                byte[] random=new byte[32];
                new java.security.SecureRandom().nextBytes(random);
                StringBuilder b=new StringBuilder();
                for(byte x:random)b.append(String.format(java.util.Locale.ROOT,"%02x",x&255));
                id=b.toString();
                if(!"ok".equals(vault("save",id,"installation10")))throw new IOException();
            }
            return id;
        }
        private synchronized String vault(String op,String value,String scope)throws Exception{
            String alias="sahalab."+scope;
            android.content.SharedPreferences prefs=getSharedPreferences(scope,MODE_PRIVATE);
            java.security.KeyStore ks=java.security.KeyStore.getInstance("AndroidKeyStore");
            ks.load(null);
            if(op.equals("erase")){
                ks.deleteEntry(alias);
                return prefs.edit().clear().commit()?"ok":"missing";
            }
            boolean save=op.equals("save");
            if(!ks.containsAlias(alias)){
                if(!save)return null;
                javax.crypto.KeyGenerator gen=javax.crypto.KeyGenerator.getInstance("AES","AndroidKeyStore");
                gen.init(new android.security.keystore.KeyGenParameterSpec.Builder(alias,3)
                    .setBlockModes("GCM").setEncryptionPaddings("NoPadding").build());
                gen.generateKey();
            }
            java.security.Key key=ks.getKey(alias,null);
            javax.crypto.Cipher c=javax.crypto.Cipher.getInstance("AES/GCM/NoPadding");
            if(save){
                c.init(javax.crypto.Cipher.ENCRYPT_MODE,key);
                String text=Base64.encodeToString(c.doFinal(value.getBytes("UTF-8")),Base64.NO_WRAP);
                return prefs.edit().putString("iv",Base64.encodeToString(c.getIV(),Base64.NO_WRAP)).putString("val",text).commit()?"ok":"missing";
            }
            if(!prefs.contains("val"))return null;
            c.init(javax.crypto.Cipher.DECRYPT_MODE,key,new javax.crypto.spec.GCMParameterSpec(128,Base64.decode(prefs.getString("iv",""),0)));
            return new String(c.doFinal(Base64.decode(prefs.getString("val",""),0)),"UTF-8");
        }
        @JavascriptInterface public void ai(int id,String op,String value){
            if(op.equals("goals")){runOnUiThread(()->configureGoals(id,value));return;}
            io.execute(()->{
                String result="missing";
                HttpURLConnection c=null;
                try{
                    boolean license=op.equals("license"),journal=op.equals("journal")||license;
                    String key=license?installation():journal?value.substring(0,value.indexOf('|')):vault(op,value,"nim");
                    if(key!=null&&(op.equals("ask")||journal)){
                        c=(HttpURLConnection)new URL(journal?"https://sahalabai.onrender.com/v1/journal":"https://integrate.api.nvidia.com/v1/chat/completions").openConnection();
                        c.setInstanceFollowRedirects(false);
                        c.setConnectTimeout(10000);c.setReadTimeout(50000);
                        c.setRequestMethod("POST");c.setDoOutput(true);
                        c.setRequestProperty("Authorization","Bearer "+key);
                        c.setRequestProperty("Content-Type","application/json");
                        try(OutputStream stream=c.getOutputStream()){stream.write((journal&&!license?value.substring(value.indexOf('|')+1):value).getBytes("UTF-8"));}
                        int status=c.getResponseCode();result="http-"+status;
                        if(status==200)try(InputStream in=c.getInputStream();ByteArrayOutputStream out=new ByteArrayOutputStream()){
                            byte[] buf=new byte[8192];int n;
                            while((n=in.read(buf))!=-1)out.write(buf,0,n);
                            result=out.toString("UTF-8");
                        }
                    }else if(key!=null)result=op.equals("save")||op.equals("erase")?key:"ok";
                }catch(Exception e){result="http-0";}finally{if(c!=null)c.disconnect();}
                String js="receive("+id+",200,'"+Base64.encodeToString(result.getBytes(java.nio.charset.StandardCharsets.UTF_8),Base64.NO_WRAP)+"')";
                runOnUiThread(()->{if(!isDestroyed())page.evaluateJavascript(js,null);});
            });
        }
        @JavascriptInterface public void read(int id,String address){
            io.execute(()->{
                HttpURLConnection c=null;
                int status=0;
                String result="";
                try{
                    URL url=new URL(address);
                    String h=url.getHost();
                    if(!url.getProtocol().equals("https")||!(h.equals("sahalabai.onrender.com")||h.equals("sportscore.com")||h.equals("api.openligadb.de")||h.equals("raw.githubusercontent.com")))return;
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
    int permissionReply;
    void goalReply(int id,boolean ok){
        String value=Base64.encodeToString((ok?"ok":"denied").getBytes(),Base64.NO_WRAP);
        page.evaluateJavascript("receive("+id+",200,'"+value+"')",null);
    }
    void configureGoals(int id,String value){
        try{
            boolean enabled=Goals.configure(this,value);
            if(enabled&&android.os.Build.VERSION.SDK_INT>=33&&checkSelfPermission("android.permission.POST_NOTIFICATIONS")!=0){
                permissionReply=id;
                requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"},71);
            }else goalReply(id,!enabled||getSystemService(android.app.NotificationManager.class).areNotificationsEnabled());
        }catch(Exception e){goalReply(id,false);}
    }
    @Override public void onRequestPermissionsResult(int code,String[] p,int[] results){
        super.onRequestPermissionsResult(code,p,results);
        if(code==71)goalReply(permissionReply,results.length>0&&results[0]==0);
    }
}
