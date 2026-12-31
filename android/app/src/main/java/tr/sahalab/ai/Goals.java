package tr.sahalab.ai;
import android.app.*;
import android.app.job.*;
import android.content.*;
import android.net.Uri;
import android.media.*;
import org.json.*;
import java.io.*;
import java.net.*;
import java.util.*;

public class Goals extends JobService {
    static final int JOB=799;
    static SharedPreferences prefs(Context c){return c.getSharedPreferences("goals",0);}
    static synchronized boolean configure(Context c,String value)throws Exception{
        JSONObject opt=new JSONObject(value);
        JSONArray items=opt.getJSONArray("watches");
        boolean enabled=opt.optBoolean("enabled");
        SharedPreferences p=prefs(c);
        p.edit().putString("config",value).apply();
        JobScheduler sched=c.getSystemService(JobScheduler.class);
        if(enabled)check(c,items);
        Intent intent=new Intent(c,WatchService.class);
        if(!enabled||!opt.optBoolean("background",true)||items.length()==0){
            sched.cancel(JOB);
            c.stopService(intent);
        }
        else{
            if(sched.getPendingJob(JOB)==null)
                sched.schedule(new JobInfo.Builder(JOB,new ComponentName(c,Goals.class))
                    .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).setPeriodic(900000L).build());
            if(WatchService.active(opt)) {
                try{c.startForegroundService(intent);}catch(IllegalStateException ignored){}
            }else c.stopService(intent);
        }
        return enabled;
    }
    static synchronized void check(Context c,JSONArray list)throws Exception{
        SharedPreferences p=prefs(c);
        JSONObject config=new JSONObject(p.getString("config","{}"));
        if(c instanceof Service&&!config.optBoolean("background",true))return;
        if(!config.optBoolean("enabled"))return;
        JSONArray favorites=config.getJSONArray("watches");
        Set<String> ids=new HashSet<>();
        for(int i=0;i<favorites.length();i++)ids.add(favorites.getJSONObject(i).getString("id"));
        for(int i=0;i<list.length();i++){
            JSONObject r=list.getJSONObject(i);
            String id=r.has("url")?Uri.parse(r.optString("url")).getLastPathSegment():r.optString("id");
            if(!ids.contains(id))continue;
            String score=r.has("url")?r.optString("home_score")+"-"+r.optString("away_score"):r.optString("score");
            if(!score.matches("[0-9]{1,2}-[0-9]{1,2}"))continue;
            String[] nums=score.split("-");
            int total=Integer.parseInt(nums[0])+Integer.parseInt(nums[1]);
            int old=p.getInt("total"+id,-1);
            p.edit().putInt("total"+id,total).apply();
            if(old<0||total<=old)continue;
            NotificationManager nm=c.getSystemService(NotificationManager.class);
            if(!nm.areNotificationsEnabled())continue;
            String sound=config.optString("sound","default"),channel="goals-"+sound;
            NotificationChannel ch=new NotificationChannel(channel,"SahaLabAI · "+sound,NotificationManager.IMPORTANCE_HIGH);
            if(sound.equals("silent"))ch.setSound(null,null);
            if(sound.equals("radar"))ch.setSound(Uri.parse("android.resource://"+c.getPackageName()+"/raw/radar"),new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_NOTIFICATION).build());
            nm.createNotificationChannel(ch);
            PendingIntent open=PendingIntent.getActivity(c,0,new Intent(c,MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP),PendingIntent.FLAG_IMMUTABLE);
            nm.notify(id.hashCode(),new Notification.Builder(c,channel)
                .setSmallIcon(android.R.drawable.ic_dialog_info)
                .setContentTitle(config.optString("lang").equals("en")?"Goal!":"Gol!")
                .setContentText(r.optString("home")+"  "+score+"  "+r.optString("away"))
                .setContentIntent(open).setAutoCancel(true).build());
        }
    }
    volatile boolean stopped;
    @Override public boolean onStartJob(JobParameters jp){
        stopped=false;
        new Thread(()->{
            HttpURLConnection con=null;
            try{
                con=(HttpURLConnection)new URL("https://sportscore.com/api/v1/football/live/").openConnection();
                con.setConnectTimeout(7000);con.setReadTimeout(12000);
                try(Scanner s=new Scanner(con.getInputStream(),"UTF-8")){
                    JSONArray list=new JSONObject(s.useDelimiter("\\A").next()).getJSONArray("matches");
                    if(!stopped){check(this,list);if(WatchService.active(new JSONObject(prefs(this).getString("config","{}"))))try{startForegroundService(new Intent(this,WatchService.class));}catch(IllegalStateException ignored){}}
                }
            }catch(Exception ignored){}finally{
                if(con!=null)con.disconnect();
                if(!stopped)jobFinished(jp,false);
            }
        }).start();
        return true;
    }
    @Override public boolean onStopJob(JobParameters jp){stopped=true;return false;}
}
