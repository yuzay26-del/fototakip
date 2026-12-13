package tr.fototakip.mobile;
import android.app.*;
import android.content.*;
import android.net.Uri;
import android.os.*;
import android.system.Os;
import android.view.*;
import android.webkit.*;
import android.widget.*;
import android.provider.MediaStore;
import java.io.*;
import java.util.*;
import java.util.zip.*;

public class Main extends Activity {
 static native int start();
 static boolean running;
 static final String key=UUID.randomUUID().toString();
 static final Uri shot=Uri.parse("content://tr.fototakip.mobile.shot/shot.jpg");
 WebView web;
 TextView status;
 File data;
 String base, geoOrigin;
 ValueCallback<Uri[]> files;
 GeolocationPermissions.Callback geo;
 void fail(String msg){runOnUiThread(()->status.setText("FotoTakip açılamadı\n"+msg));}
 void boot(){
  try{
   File home=new File(getFilesDir(),"runtime3");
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
   Os.setenv("FT_KEY",key,true);
   File cf=new File(getApplicationInfo().nativeLibraryDir,"libcloudflared.so");
   if(cf.canExecute()) Os.setenv("FOTOTAKIP_CLOUDFLARED",cf.getAbsolutePath(),true);
   Os.setenv("SSL_CERT_DIR","/system/etc/security/cacerts",true);
   System.loadLibrary("entry");
   start();
  }catch(Throwable t){fail(t.toString());}
 }
 public void onCreate(Bundle bundle){
  super.onCreate(bundle);
  DriveBackup.cleanup(this);
  status=new TextView(this);status.setGravity(Gravity.CENTER);status.setText("FotoTakip hazırlanıyor…");setContentView(status);
  data=new File(getFilesDir(),"records");
  if(!running){
   new File(data,"ready").delete(); new File(data,"error").delete();
   running=true;
   new Thread(null,this::boot,"FotoTakip",8388608).start();
  }
  new Thread(()->{
   try{
    File ready=new File(data,"ready");
    for(int i=0;i<600;i++){
     Thread.sleep(100);
     if(new File(data,"error").exists()){
      String line,last="";
      try(BufferedReader r=new BufferedReader(new FileReader(new File(data,"error")))){while((line=r.readLine())!=null)last=line;}
      fail(last);return;
     }
     if(ready.exists()){
      try(BufferedReader r=new BufferedReader(new FileReader(ready))){
       String[] v=r.readLine().split(" ");
       runOnUiThread(()->open(v));return;
      }
     }
    }
    fail("Başlatma zaman aşımına uğradı.");
   }catch(Exception e){fail(e.toString());}
  }).start();
 }
 void open(String[] v){
  if(isFinishing()||isDestroyed())return;
  base="http://127.0.0.1:"+v[0];
  web=new WebView(this);
  web.setOnApplyWindowInsetsListener((view,in)->{
   view.setPadding(in.getSystemWindowInsetLeft(),in.getSystemWindowInsetTop(),in.getSystemWindowInsetRight(),in.getSystemWindowInsetBottom());return in;
  });
  setContentView(web);
  WebSettings s=web.getSettings();s.setJavaScriptEnabled(true);s.setDomStorageEnabled(true);s.setAllowFileAccess(false);s.setAllowContentAccess(false);
  web.setDownloadListener((url,agent,disposition,mime,size)->{
   if(url.equals(base+"/api/backup")){
    Intent save=new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
        .setType("application/zip").putExtra(Intent.EXTRA_TITLE,"FotoTakip-"+System.currentTimeMillis()+".zip");
    startActivityForResult(save,4);
   }
  });
  web.setWebViewClient(new WebViewClient(){
   public boolean shouldOverrideUrlLoading(WebView w,WebResourceRequest req){
    Uri u=req.getUrl();
    if(u.toString().equals(base+"/drive-backup")){
     if(req.isForMainFrame() && req.hasGesture() && w.getUrl().startsWith(base+"/")){
      new AlertDialog.Builder(Main.this).setTitle("Google Drive’a yedekle")
       .setMessage("ZIP dosyası müşteri bilgilerini, fotoğrafları ve imzaları içerir. Dosya şifrelenmez. Google Drive ekranında hesabı ve klasörü kontrol edip Kaydet’e dokunun.")
       .setNegativeButton("Vazgeç",null)
       .setPositiveButton("Drive’ı aç",(dialog,which)->exportBackup(null)).show();
     }
     return true;
    }
    if(u.toString().startsWith(base+"/"))return false;
    if("https".equals(u.getScheme())||"tel".equals(u.getScheme()))try{startActivity(new Intent(Intent.ACTION_VIEW,u));}catch(Exception ignored){}
    return true;
   }
   public void onPageFinished(WebView w,String url){
    if(v.length>1&&url.equals(base+"/")&&v[1].matches("[A-Za-z0-9-]+"))
     w.evaluateJavascript("(function fill(n){let el=document.getElementById('su-code');if(el){el.value='"+v[1]+"';el.closest('label').hidden=true;document.querySelector('#setup-form .hint').hidden=true;document.getElementById('su-name').focus()}else if(n)setTimeout(()=>fill(n-1),100)})(100)",null);
   }
  });
  web.setWebChromeClient(new WebChromeClient(){
   public boolean onShowFileChooser(WebView w,ValueCallback<Uri[]> cb,FileChooserParams p){
    if(files!=null)files.onReceiveValue(null);
    files=cb;
    try{
     if(p.isCaptureEnabled()){
      new File(getCacheDir(),"shot.jpg").delete();
      startActivityForResult(new Intent(MediaStore.ACTION_IMAGE_CAPTURE).putExtra(MediaStore.EXTRA_OUTPUT,shot).addFlags(3),1);
     }else startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("image/*").putExtra(Intent.EXTRA_ALLOW_MULTIPLE,p.getMode()==FileChooserParams.MODE_OPEN_MULTIPLE),2);
    }catch(Exception e){files=null;cb.onReceiveValue(null);Toast.makeText(Main.this,"Kamera veya galeri açılamadı",Toast.LENGTH_SHORT).show();}
    return true;
   }
   public void onGeolocationPermissionsShowPrompt(String origin,GeolocationPermissions.Callback cb){
    if(!origin.equals(base)&&!origin.equals(base+"/")){cb.invoke(origin,false,false);return;}
    geoOrigin=origin;geo=cb;requestPermissions(new String[]{"android.permission.ACCESS_COARSE_LOCATION","android.permission.ACCESS_FINE_LOCATION"},3);
   }
  });
  CookieManager.getInstance().setCookie(base,"gate="+key+"; Path=/; HttpOnly; SameSite=Strict",ok->web.loadUrl(base+"/"));
 }
 public void onRequestPermissionsResult(int n,String[] p,int[] g){
  if(n==3&&geo!=null){geo.invoke(geoOrigin,g.length>0&&g[0]==0,false);geo=null;}
 }
 void exportBackup(Uri dest){
  String cookies=CookieManager.getInstance().getCookie(base);
  Toast.makeText(this,"Yedek hazırlanıyor…",Toast.LENGTH_SHORT).show();
  new Thread(()->{
   File archive=null;
   java.net.HttpURLConnection conn=null;
   try{
    conn=(java.net.HttpURLConnection)new java.net.URL(base+"/api/backup").openConnection();
    conn.setInstanceFollowRedirects(false);
    conn.setRequestProperty("Cookie",cookies);
    if(conn.getResponseCode()!=200 || !"application/zip".equals(conn.getContentType()))throw new IOException();
    if(dest==null){
     File dir=DriveBackup.directory(this);
     dir.mkdirs();
     archive=new File(dir,"FotoTakip-"+System.currentTimeMillis()+"-"+UUID.randomUUID()+".zip");
    }
    try(InputStream in=conn.getInputStream(); OutputStream out=dest==null?new FileOutputStream(archive):getContentResolver().openOutputStream(dest)){
     byte[] buf=new byte[65536];int count;long total=0;
     while((count=in.read(buf))!=-1){out.write(buf,0,count);total+=count;}
     if(total!=conn.getContentLengthLong())throw new IOException();
    }
    if(dest!=null){
     runOnUiThread(()->Toast.makeText(this,"Yedek kaydedildi",Toast.LENGTH_LONG).show());
    }else{
     File ready=archive;
     runOnUiThread(()->shareWithDrive(ready));
    }
   }catch(Exception e){
    if(archive!=null)archive.delete();
    runOnUiThread(()->Toast.makeText(this,"Yedek hazırlanamadı. Oturumu ve boş alanı kontrol edin.",Toast.LENGTH_LONG).show());
   }finally{if(conn!=null)conn.disconnect();}
  }).start();
 }
 void shareWithDrive(File archive){
  Uri uri=new Uri.Builder().scheme("content").authority(DriveBackup.AUTHORITY).appendPath(archive.getName()).build();
  Intent upload=new Intent(Intent.ACTION_SEND).setPackage("com.google.android.apps.docs")
      .setType("application/zip").putExtra(Intent.EXTRA_STREAM,uri)
      .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
  upload.setClipData(ClipData.newRawUri("FotoTakip",uri));
  try{startActivity(upload);}
  catch(ActivityNotFoundException e){
   archive.delete();
   Toast.makeText(this,"Google Drive uygulamasını yükleyin veya etkinleştirin.",Toast.LENGTH_LONG).show();
  }
 }
 protected void onActivityResult(int n,int result,Intent i){
  if(n==4){
   if(result==RESULT_OK && i!=null && i.getData()!=null){
    exportBackup(i.getData());
   }
   return;
  }
  if(files==null)return;
  ArrayList<Uri> list=new ArrayList<>();
  if(result==RESULT_OK){
   if(n==1)list.add(shot);
   else if(i!=null&&i.getClipData()!=null){
    ClipData c=i.getClipData();for(int k=0;k<c.getItemCount();k++)list.add(c.getItemAt(k).getUri());
   }else if(i!=null&&i.getData()!=null)list.add(i.getData());
  }
  list.removeIf(u->u==null||!"content".equals(u.getScheme()));
  files.onReceiveValue(list.isEmpty()?null:list.toArray(new Uri[0]));files=null;
 }
 public void onBackPressed(){if(web!=null&&web.canGoBack())web.goBack();else moveTaskToBack(true);}
}
