package tr.fototakip.mobile;

import android.app.*;
import android.content.*;
import android.os.*;
import android.system.Os;
import java.io.*;
import java.util.zip.*;

public final class ServerService extends Service {
 static volatile boolean started;
 private PowerManager.WakeLock wake;
 private File data;
 private static LocalVault vault;
 private final Handler handler=new Handler(Looper.getMainLooper());
 private final Runnable renew=new Runnable(){
  public void run(){
   if(wake!=null){
    wake.acquire(60*60*1000L);
    handler.postDelayed(this,45*60*1000L);
   }
  }
 };
 public IBinder onBind(Intent intent){return null;}
 public void onCreate(){
  super.onCreate();
  data=new File(getFilesDir(),"records");
  NotificationManager nm=getSystemService(NotificationManager.class);
  nm.createNotificationChannel(new NotificationChannel("server",getString(R.string.server_name),NotificationManager.IMPORTANCE_LOW));
  PendingIntent open=PendingIntent.getActivity(this,0,new Intent(this,Main.class),PendingIntent.FLAG_IMMUTABLE);
  PendingIntent stop=PendingIntent.getService(this,1,new Intent(this,ServerService.class).setAction("stop"),PendingIntent.FLAG_IMMUTABLE);
  Notification note=new Notification.Builder(this,"server")
    .setSmallIcon(getApplicationInfo().icon).setContentTitle(getString(R.string.server_name))
    .setContentText(getString(R.string.server_running)).setContentIntent(open).setOngoing(true)
    .addAction(new Notification.Action.Builder(null,getString(R.string.server_stop),stop).build()).build();
  startForeground(12,note);
  if(!started){
   new File(data,"ready").delete();
   new File(data,"error").delete();
   new File(data,"stop").delete();
   started=true;
   new Thread(null,this::boot,"FotoTakip",8388608).start();
  }
  updateWake();
 }
 void updateWake(){
  release();
  if(getSharedPreferences("service",0).getBoolean("wake",false)){
   wake=getSystemService(PowerManager.class).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK,"FotoTakip:Server");
   wake.setReferenceCounted(false);
   renew.run();
  }
 }
 void release(){
  handler.removeCallbacks(renew);
  if(wake!=null && wake.isHeld())wake.release();
  wake=null;
 }
 public int onStartCommand(Intent intent,int flags,int startId){
  String action=intent==null?null:intent.getAction();
  if("settings".equals(action))updateWake();
  if("stop".equals(action)){
   try{new File(data,"stop").createNewFile();}catch(IOException ignored){}
   new Thread(()->{
    for(int count=0;new File(data,"stop").exists() && !new File(data,"error").exists();count++){
     try{Thread.sleep(100);}catch(InterruptedException ignored){break;}
    }
    handler.post(()->{release();stopForeground(STOP_FOREGROUND_REMOVE);stopSelf();android.os.Process.killProcess(android.os.Process.myPid());});
   }).start();
   return START_NOT_STICKY;
  }
  return START_STICKY;
 }
 public void onDestroy(){release();super.onDestroy();}
 void boot(){
  try{
   File home=new File(getFilesDir(),"runtime-"+getPackageManager().getPackageInfo(getPackageName(),0).versionCode);
   data.mkdirs();
   new File(data,"ready").delete();
   new File(data,"error").delete();
   File marker=new File(home,"complete");
   if(!marker.exists()){
    try(ZipInputStream z=new ZipInputStream(new BufferedInputStream(getAssets().open("runtime.zip")))){
     ZipEntry e;byte[] buf=new byte[65536];
     while((e=z.getNextEntry())!=null){
      File f=new File(home,e.getName());
      if(!f.getCanonicalPath().startsWith(home.getCanonicalPath()+"/"))throw new IOException();
      f.getParentFile().mkdirs();
      try(FileOutputStream out=new FileOutputStream(f)){
       int n;while((n=z.read(buf))>0)out.write(buf,0,n);
      }
     }
    }
    marker.createNewFile();
   }
   Os.setenv("PYTHONHOME",home.getPath(),true);
   Os.setenv("PYTHONPATH",home.getPath()+":"+home+"/lib/python3.14:"+home+"/lib/python3.14/lib-dynload",true);
   Os.setenv("PYTHONDONTWRITEBYTECODE","1",true);
   Os.setenv("TMPDIR",getCacheDir().getPath(),true);
   Os.setenv("HOME",getFilesDir().getPath(),true);
   Os.setenv("FT_DATA",data.getPath(),true);
   vault=new LocalVault(data);
   vault.startWatching();
   Os.setenv("FT_VAULT","1",true);
   Os.setenv("FT_KEY",Main.key,true);
   File cf=new File(getApplicationInfo().nativeLibraryDir,"libcloudflared.so");
   if(cf.canExecute()) Os.setenv("FOTOTAKIP_CLOUDFLARED",cf.getAbsolutePath(),true);
   Os.setenv("SSL_CERT_DIR","/system/etc/security/cacerts",true);
   System.loadLibrary("entry");
   Main.start();
  }catch(Throwable t){
   try(FileWriter out=new FileWriter(new File(data,"error"))){out.write(getString(R.string.server_failed));}
   catch(IOException ignored){}
  }
 }
}
