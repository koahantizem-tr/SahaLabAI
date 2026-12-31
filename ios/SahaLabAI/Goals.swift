import UIKit
import WebKit
import BackgroundTasks
import UserNotifications

struct Watch: Codable {
    let id:String
    let time:Double
    let home:String
    let away:String
    let score:String?
}
struct Options: Codable {
    let enabled:Bool
    let background:Bool?
    let lang:String
    let sound:String
    let watches:[Watch]
}
enum Goals {
    static let name="tr.sahalab.ai.goals"
    static let defaults=UserDefaults.standard
    static var prefs:Options? {
        guard let data=defaults.data(forKey:"watch") else {return nil}
        return try? JSONDecoder().decode(Options.self,from:data)
    }
    static func schedule(){
        let now=Date().timeIntervalSince1970
        guard let config=prefs,config.enabled,config.background != false,
              let start=config.watches.map({$0.time/1000}).filter({$0>now-14400}).min() else {
            BGTaskScheduler.shared.cancel(taskRequestWithIdentifier:name)
            return
        }
        let job=BGAppRefreshTaskRequest(identifier:name)
        job.earliestBeginDate=Date(timeIntervalSince1970:max(now+60,start))
        try? BGTaskScheduler.shared.submit(job)
    }
    static func configure(_ text:String,id:Int,page:WKWebView?){
        let data=Data(text.utf8)
        guard let config=try? JSONDecoder().decode(Options.self,from:data) else {return}
        defaults.set(data,forKey:"watch")
        if !config.enabled || config.background == false || config.watches.isEmpty || UIApplication.shared.applicationState != .active {schedule()}
        func reply(_ ok:Bool){
            let s=Data((ok ? "ok" : "denied").utf8).base64EncodedString()
            DispatchQueue.main.async {page?.evaluateJavaScript("receive(\(id),200,'\(s)')",completionHandler:nil)}
        }
        if !config.enabled {reply(true);return}
        UNUserNotificationCenter.current().requestAuthorization(options:[.alert,.sound]) {ok,_ in
            reply(ok)
            if ok {DispatchQueue.main.async {check(config.watches)}}
        }
    }
    static func check(_ list:[Watch]){
        guard let config=prefs,config.enabled else {return}
        let ids=Set(config.watches.map{$0.id})
        var scores=defaults.dictionary(forKey:"scores") as? [String:String] ?? [:]
        scores=scores.filter{ids.contains($0.key)}
        for w in list where ids.contains(w.id) {
            guard let score=w.score else {continue}
            let nums=score.split(separator:"-").compactMap{Int($0)}
            guard nums.count==2 else {continue}
            let prior=scores[w.id]?.split(separator:"-").compactMap{Int($0)}
            scores[w.id]=score
            guard let old=prior,old.count==2,nums[0]+nums[1]>old[0]+old[1] else {continue}
            let note=UNMutableNotificationContent()
            note.title=config.lang=="en" ? "Goal! · SahaLabAI" : "Gol! · SahaLabAI"
            note.body="\(w.home)  \(score)  \(w.away)"
            if config.sound=="radar" {note.sound=UNNotificationSound(named:UNNotificationSoundName(rawValue:"radar.wav"))}
            else if config.sound != "silent" {note.sound = .default}
            UNUserNotificationCenter.current().add(UNNotificationRequest(identifier:w.id+score,content:note,trigger:nil))
        }
        defaults.set(scores,forKey:"scores")
    }
    static func background(_ task:BGTask){
        schedule()
        guard prefs?.enabled==true,prefs?.background != false else {task.setTaskCompleted(success:true);return}
        let url=URL(string:"https://sportscore.com/api/v1/football/live/")!
        let req=URLRequest(url:url,cachePolicy:.reloadIgnoringLocalCacheData,timeoutInterval:14)
        let work=URLSession.shared.dataTask(with:req){ data,_,_ in
            guard let data=data,let json=try? JSONSerialization.jsonObject(with:data) as? [String:Any],
                  let rows=json["matches"] as? [[String:Any]] else {task.setTaskCompleted(success:false);return}
            let list:[Watch]=rows.compactMap{ m in
                guard let path=m["url"] as? String,let key=path.split(separator:"/").last,
                      let a=m["home_score"],let b=m["away_score"] else {return nil}
                return Watch(id:String(key),time:0,home:m["home"] as? String ?? "",away:m["away"] as? String ?? "",score:"\(a)-\(b)")
            }
            DispatchQueue.main.async {if prefs?.background != false {check(list)};task.setTaskCompleted(success:true)}
        }
        task.expirationHandler={work.cancel()}
        work.resume()
    }
}
final class GoalDelegate:NSObject,UIApplicationDelegate,UNUserNotificationCenterDelegate{
    func application(_ application:UIApplication,didFinishLaunchingWithOptions launchOptions:[UIApplication.LaunchOptionsKey:Any]?=nil)->Bool{
        UNUserNotificationCenter.current().delegate=self
        BGTaskScheduler.shared.register(forTaskWithIdentifier:Goals.name,using:.main){task in Goals.background(task)}
        Goals.schedule()
        return true
    }
    func userNotificationCenter(_ center:UNUserNotificationCenter,willPresent notification:UNNotification,withCompletionHandler completionHandler:@escaping (UNNotificationPresentationOptions)->Void){
        completionHandler([.banner,.list,.sound])
    }
}
