package tr.sahalab.ai;

import android.app.*;
import android.content.*;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.*;
import android.text.*;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.concurrent.*;
import org.json.*;

public class MainActivity extends Activity {
    static final int BG=0xff09141f, CARD=0xff152838, WHITE=0xffeef7ff, MINT=0xff68edc1, GRAY=0xffb3c7d9;
    final String[] paths={"live","today","tomorrow"};
    final Button[] tabs=new Button[3];
    final Handler ui=new Handler(Looper.getMainLooper());
    final ExecutorService io=Executors.newFixedThreadPool(4);
    final Locale tr=new Locale("tr","TR");
    final Runnable poll=()->load(false);
    int tab, epoch;
    boolean active;
    String server;
    TextView status;
    EditText search;
    ListView list;
    JSONArray games=new JSONArray();
    final List<JSONObject> visible=new ArrayList<>();
    final Map<String,String> details=new HashMap<>();
    final Set<String> loading=new HashSet<>();
    int dp(int v){return Math.round(getResources().getDisplayMetrics().density*v);}
    LinearLayout box(int orientation){
        LinearLayout v=new LinearLayout(this);v.setOrientation(orientation);v.setGravity(Gravity.CENTER_VERTICAL);return v;
    }
    GradientDrawable bg(int color){
        GradientDrawable drawable=new GradientDrawable();drawable.setColor(color);drawable.setCornerRadius(dp(12));return drawable;
    }
    TextView text(String value,int size,int color){
        TextView t=new TextView(this);t.setText(value);t.setTextColor(color);t.setTextSize(size);t.setPadding(dp(5),dp(4),dp(5),dp(4));return t;
    }
    LinearLayout.LayoutParams flex(){return new LinearLayout.LayoutParams(0,-2,1);}
    Button button(String title){
        Button b=new Button(this);b.setText(title);b.setAllCaps(false);b.setMinWidth(0);b.setMinimumWidth(0);
        b.setTextColor(MINT);b.setBackground(bg(CARD));return b;
    }
    TextView link(String title,String url){
        TextView t=text(title,13,MINT);
        t.setOnClickListener(v->{
            if(!url.startsWith("https://"))return;
            try{ startActivity(new Intent(Intent.ACTION_VIEW,Uri.parse(url))); }
            catch(ActivityNotFoundException ex){status.setText("Tarayıcı bulunamadı");}
        });
        return t;
    }
    @Override protected void onCreate(Bundle state){
        super.onCreate(state);
        server=getPreferences(0).getString("server","");
        tab=state==null?0:state.getInt("tab",0);
        LinearLayout root=box(LinearLayout.VERTICAL);root.setBackgroundColor(BG);
        root.setOnApplyWindowInsetsListener((v,in)->{
            v.setPadding(dp(14)+in.getSystemWindowInsetLeft(),dp(8)+in.getSystemWindowInsetTop(),dp(14)+in.getSystemWindowInsetRight(),in.getSystemWindowInsetBottom());return in.consumeSystemWindowInsets();
        });
        LinearLayout head=box(LinearLayout.HORIZONTAL);
        TextView title=text("◉ SahaLabAI",23,WHITE);title.setTypeface(Typeface.DEFAULT_BOLD);head.addView(title,flex());
        Button config=button("Sunucu");config.setOnClickListener(v->settings());head.addView(config);root.addView(head);
        LinearLayout nav=box(LinearLayout.HORIZONTAL);
        String[] labels={"● Canlı","Bugün","Yarın"};
        for(int i=0;i<3;i++){
            final int k=i;tabs[i]=button(labels[i]);tabs[i].setOnClickListener(v->{tab=k;load(true);});
            LinearLayout.LayoutParams lp=flex();lp.setMargins(dp(2),dp(8),dp(2),dp(8));nav.addView(tabs[i],lp);
        }
        root.addView(nav);
        search=new EditText(this);search.setHint("Takım veya lig ara");search.setSingleLine(true);
        search.addTextChangedListener(new TextWatcher(){
            public void beforeTextChanged(CharSequence s,int a,int b,int c){}
            public void onTextChanged(CharSequence s,int a,int b,int c){}
            public void afterTextChanged(Editable e){filter();}
        });
        root.addView(search);
        LinearLayout sources=box(LinearLayout.HORIZONTAL);
        sources.addView(link("Powered by SportScore","https://sportscore.com/"),flex());
        sources.addView(link("OpenLigaDB · ODbL","https://openligadb.de/lizenz"));
        root.addView(sources);status=text("",14,GRAY);root.addView(status);
        list=new ListView(this);list.setAdapter(adapter);list.setDividerHeight(dp(8));
        root.addView(list,new LinearLayout.LayoutParams(-1,0,1));setContentView(root);
        if(server.isEmpty())settings();
    }
    void settings(){
        EditText input=new EditText(this);input.setHint("https://…onrender.com");input.setText(server);input.setSingleLine(true);
        AlertDialog dialog=new AlertDialog.Builder(this).setTitle("Render HTTPS adresi").setView(input)
            .setPositiveButton("Bağlan",null).setNegativeButton("Kapat",null).show();
        dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v->{
            String base=input.getText().toString().trim().replaceAll("/+$","");
            try{
                URI u=new URI(base);
                if(!"https".equals(u.getScheme())||u.getHost()==null||u.getUserInfo()!=null||!u.getPath().isEmpty()||u.getQuery()!=null||u.getFragment()!=null)throw new IllegalArgumentException();
                server=base;getPreferences(0).edit().putString("server",base).apply();dialog.dismiss();load(true);
            }catch(Exception e){input.setError("Geçerli bir HTTPS adresi girin");}
        });
    }
    JSONObject get(String url)throws Exception{
        HttpURLConnection c=(HttpURLConnection)new URL(url).openConnection();
        c.setConnectTimeout(15000);c.setReadTimeout(90000);c.setUseCaches(false);c.setInstanceFollowRedirects(false);
        try{
            if(c.getResponseCode()!=200)throw new IOException();
            try(BufferedReader reader=new BufferedReader(new InputStreamReader(c.getInputStream(),StandardCharsets.UTF_8))){
                StringBuilder out=new StringBuilder();String line;
                while((line=reader.readLine())!=null)out.append(line);
                return new JSONObject(out.toString());
            }
        }finally{c.disconnect();}
    }
    void load(boolean clear){
        ui.removeCallbacks(poll);int seq=++epoch;
        for(int i=0;i<3;i++){tabs[i].setTextColor(tab==i?BG:WHITE);tabs[i].setBackground(bg(tab==i?MINT:CARD));}
        if(clear){games=new JSONArray();filter();}
        if(server.isEmpty()){status.setText("Sunucu adresini girin");return;}
        String url=server+"/feed/"+paths[tab];status.setText("Güncelleniyor…");
        io.execute(()->{
            JSONObject result;
            try{result=get(url);}catch(Exception e){result=null;}
            final JSONObject data=result;
            ui.post(()->{
                if(!active||seq!=epoch)return;
                details.clear();loading.clear();
                games=data==null?null:data.optJSONArray("matches");
                if(games==null){status.setText("Bağlantı kurulamadı. Tekrar denenecek.");games=new JSONArray();}
                else status.setText(games.length()+" maç · TSİ"+(data.optBoolean("partial")?" · Eksik veri olabilir":""));
                filter();ui.postDelayed(poll,tab==0?60000:300000);
            });
        });
    }
    void filter(){
        visible.clear();String q=search.getText().toString().toLowerCase(tr);
        for(int i=0;i<games.length();i++){
            JSONObject m=games.optJSONObject(i);
            if(m!=null&&(m.optString("home")+" "+m.optString("away")+" "+m.optString("league")).toLowerCase(tr).contains(q))visible.add(m);
        }
        adapter.notifyDataSetChanged();
    }
    void stats(String id){
        if(!loading.add(id))return;
        String url=server+"/detail/"+Uri.encode(id);int seq=epoch;
        adapter.notifyDataSetChanged();
        io.execute(()->{
            String result;
            try{result=get(url).getString("summary");}catch(Exception e){result="Detay alınamadı. Yeniden deneyin.";}
            final String msg=result;
            ui.post(()->{if(seq==epoch&&active){details.put(id,msg);loading.remove(id);adapter.notifyDataSetChanged();}});
        });
    }
    final BaseAdapter adapter=new BaseAdapter(){
        public int getCount(){return visible.size();}
        public JSONObject getItem(int i){return visible.get(i);}
        public long getItemId(int i){return i;}
        public View getView(int i,View old,ViewGroup group){
            JSONObject m=getItem(i);LinearLayout card=box(LinearLayout.VERTICAL);
            card.setPadding(dp(9),dp(9),dp(9),dp(9));card.setBackground(bg(CARD));
            card.addView(text(m.optString("league"),13,GRAY));
            LinearLayout row=box(LinearLayout.HORIZONTAL);
            row.addView(text(m.optString("home")+"\n"+m.optString("away"),17,WHITE),flex());
            row.addView(text(m.optString("label"),15,MINT));card.addView(row);
            if(!m.optString("summary").isEmpty())card.addView(text(m.optString("summary"),14,WHITE));
            JSONArray src=m.optJSONArray("sources");StringBuilder label=new StringBuilder();
            if(src!=null)for(int k=0;k<src.length();k++){if(k>0)label.append(" · ");label.append(src.optString(k));}
            card.addView(link(label+" ↗",m.optString("url")));
            if(!m.isNull("detail")){
                String id=m.optString("detail");
                Button b=button(loading.contains(id)?"Yükleniyor…":"Maç istatistikleri");
                b.setOnClickListener(v->stats(id));card.addView(b);
                if(details.containsKey(id))card.addView(text(details.get(id),14,WHITE));
            }
            return card;
        }
    };
    @Override protected void onSaveInstanceState(Bundle b){super.onSaveInstanceState(b);b.putInt("tab",tab);}
    @Override protected void onResume(){super.onResume();active=true;load(true);}
    @Override protected void onPause(){active=false;epoch++;ui.removeCallbacks(poll);super.onPause();}
    @Override protected void onDestroy(){io.shutdownNow();super.onDestroy();}
}
