package tr.sahalab.ai;
import android.app.*;
import android.content.Intent;
import android.os.IBinder;
import java.net.*;
import java.util.Scanner;
import java.util.concurrent.*;
import org.json.*;

public final class WatchService extends Service {
    private final ScheduledExecutorService worker=Executors.newSingleThreadScheduledExecutor();
    private volatile boolean stopped;
    static boolean active(JSONObject config) throws JSONException {
        if(!config.optBoolean("enabled")||!config.optBoolean("background",true))return false;
        JSONArray items=config.getJSONArray("watches");
        for(int i=0;i<items.length();i++){
            long age=System.currentTimeMillis()-items.getJSONObject(i).optLong("time");
            if(age>=-300000L&&age<14400000L)return true;
        }
        return false;
    }
    @Override public IBinder onBind(Intent intent){return null;}
    @Override public void onCreate(){
        super.onCreate();
        String channel="favorite_tracking";
        getSystemService(NotificationManager.class).createNotificationChannel(
            new NotificationChannel(channel,"Favori takibi",NotificationManager.IMPORTANCE_LOW));
        PendingIntent open=PendingIntent.getActivity(this,0,new Intent(this,MainActivity.class)
            .addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP),PendingIntent.FLAG_IMMUTABLE);
        startForeground(791,new Notification.Builder(this,channel).setSmallIcon(android.R.drawable.ic_menu_recent_history)
            .setContentTitle("SahaLabAI").setContentText("Favori maçlar takip ediliyor")
            .setContentIntent(open).setOngoing(true).build());
        worker.schedule(this::poll,10,TimeUnit.SECONDS);
    }
    private void poll(){
        HttpURLConnection con=null;
        long delay=61;
        try{
            if(!active(new JSONObject(Goals.prefs(this).getString("config","{}")))){stopSelf();return;}
            if(!MainActivity.visible){
                con=(HttpURLConnection)new URL("https://sportscore.com/api/v1/football/live/").openConnection();
                con.setUseCaches(false);con.setConnectTimeout(7000);con.setReadTimeout(12000);
                if(con.getResponseCode()==429)delay=Math.max(300,con.getHeaderFieldInt("Retry-After",300));
                else try(Scanner input=new Scanner(con.getInputStream(),"UTF-8")){
                    JSONArray rows=new JSONObject(input.useDelimiter("\\A").next()).getJSONArray("matches");
                    if(!stopped)Goals.check(this,rows);
                }
            }
        }catch(Exception ignored){delay=120;}
        finally{if(con!=null)con.disconnect();}
        if(!stopped)worker.schedule(this::poll,delay,TimeUnit.SECONDS);
    }
    @Override public int onStartCommand(Intent intent,int flags,int id){return START_NOT_STICKY;}
    @Override public void onTimeout(int startId,int fgsType){stopSelf();}
    @Override public void onDestroy(){stopped=true;worker.shutdownNow();super.onDestroy();}
}
