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

 static final String key=UUID.randomUUID().toString();
 static final Uri shot=Uri.parse("content://tr.fototakip.mobile.shot/shot.jpg");
 WebView web;
 TextView status;
 File data;
 String base, geoOrigin;
 ValueCallback<Uri[]> files;
 GeolocationPermissions.Callback geo;
 void fail(String msg){runOnUiThread(()->status.setText("FotoTakip açılamadı\n"+msg));}
 public void onCreate(Bundle bundle){
  super.onCreate(bundle);
  DriveBackup.cleanup(this);
  status=new TextView(this);status.setGravity(Gravity.CENTER);status.setText("FotoTakip hazırlanıyor…");setContentView(status);
  data=new File(getFilesDir(),"records");
  if(Build.VERSION.SDK_INT>=33 && checkSelfPermission("android.permission.POST_NOTIFICATIONS")!=0)
   requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"},7);
  startForegroundService(new Intent(this,ServerService.class));
  new Thread(()->{
   try{
    File ready=new File(data,"ready");
    for(int i=0;i<600;i++){
     Thread.sleep(100);
     if(ServerService.started && new File(data,"error").exists()){
      String line,last="";
      try(BufferedReader r=new BufferedReader(new FileReader(new File(data,"error")))){while((line=r.readLine())!=null)last=line;}
      fail(last);return;
     }
     if(ServerService.started && ready.exists()){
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
  web.addJavascriptInterface(new Object(){
   @JavascriptInterface public void printReport(){
    runOnUiThread(()->{
     if(web.getUrl()==null || !web.getUrl().startsWith(base+"/"))return;
     android.print.PrintManager manager=(android.print.PrintManager)getSystemService(PRINT_SERVICE);
     manager.print("FotoTakip",web.createPrintDocumentAdapter("FotoTakip"),
       new android.print.PrintAttributes.Builder().setMediaSize(android.print.PrintAttributes.MediaSize.ISO_A4).build());
    });
   }
  },"FotoPrint");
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
    if(u.toString().equals(base+"/service-options") || u.toString().equals(base+"/import-backup")){
     if(req.isForMainFrame() && req.hasGesture() && w.getUrl()!=null && w.getUrl().startsWith(base+"/")){
      if(u.getPath().equals("/service-options"))serviceOptions();
      else try{
       startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"),5);
      }catch(ActivityNotFoundException e){Toast.makeText(Main.this,"Dosya seçici bulunamadı",Toast.LENGTH_LONG).show();}
     }
     return true;
    }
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
 void stopServer(){
  startService(new Intent(this,ServerService.class).setAction("stop"));
  finishAndRemoveTask();
 }
 void serviceOptions(){
  SharedPreferences prefs=getSharedPreferences("service",0);
  boolean[] flags={prefs.getBoolean("boot",false),prefs.getBoolean("wake",false)};
  new AlertDialog.Builder(this).setTitle("Sunucu ayarları")
   .setMultiChoiceItems(new String[]{"Telefon açılınca başlat","Ekran kapalıyken işlemciyi uyanık tut (pil tüketir)"},flags,(d,k,b)->flags[k]=b)
   .setPositiveButton("Kaydet",(d,k)->{
    prefs.edit().putBoolean("boot",flags[0]).putBoolean("wake",flags[1]).apply();
    startService(new Intent(this,ServerService.class).setAction("settings"));
   }).setNegativeButton("Vazgeç",null)
   .setNeutralButton("Sunucuyu durdur",(d,k)->stopServer()).show();
 }
 void importBackup(Uri uri){
  String cookies=CookieManager.getInstance().getCookie(base);
  AlertDialog wait=new AlertDialog.Builder(this).setMessage("Yedek doğrulanıyor…").setCancelable(false).show();
  new Thread(()->{
   File tmp=new File(data,"incoming.tmp"), source=new File(data,"incoming.zip");
   java.net.HttpURLConnection conn=null;
   try{
    try(InputStream in=getContentResolver().openInputStream(uri); FileOutputStream out=new FileOutputStream(tmp)){
     byte[] buf=new byte[65536];int n;long size=0;
     long limit=Math.min(8L<<30,data.getUsableSpace()-(32L<<20));
     while((n=in.read(buf))!=-1){
      if((size+=n)>limit)throw new IOException();
      out.write(buf,0,n);
     }
    }
    if(!tmp.renameTo(source))throw new IOException();
    conn=(java.net.HttpURLConnection)new java.net.URL(base+"/api/admin/import").openConnection();
    conn.setInstanceFollowRedirects(false);
    conn.setRequestMethod("POST");
    conn.setRequestProperty("Cookie",cookies);
    conn.setRequestProperty("Content-Type","application/json");
    conn.setConnectTimeout(5000);
    conn.setReadTimeout(600000);
    conn.setDoOutput(true);
    conn.setFixedLengthStreamingMode(2);
    try(OutputStream out=conn.getOutputStream()){out.write(new byte[]{123,125});}
    if(conn.getResponseCode()!=200)throw new IOException();
    runOnUiThread(()->{
     wait.dismiss();
     web.clearCache(true);
     WebStorage.getInstance().deleteAllData();
     CookieManager.getInstance().removeAllCookies(null);
     new AlertDialog.Builder(this).setMessage("Yedek doğrulandı. Sunucuyu durdurup FotoTakip’i yeniden açın. Yedekteki hesapla giriş yapın.")
      .setCancelable(false).setPositiveButton("Durdur",(d,k)->stopServer()).show();
    });
   }catch(Exception e){
    runOnUiThread(()->{wait.dismiss();Toast.makeText(this,"İçe aktarma doğrulanamadı. Yedeği, boş alanı ve oturumu kontrol edin.",Toast.LENGTH_LONG).show();});
   }finally{if(conn!=null)conn.disconnect();tmp.delete();source.delete();}
  }).start();
 }
 protected void onActivityResult(int n,int result,Intent i){
  if(n==5){
   if(result==RESULT_OK && i!=null && i.getData()!=null && "content".equals(i.getData().getScheme()))
    new AlertDialog.Builder(this).setTitle("Yedeği geri yükle?")
     .setMessage("Yalnızca kendi güvenilir FotoTakip ZIP yedeğinizi seçin. Yeniden başlatınca mevcut kayıtlar kalıcı olarak değiştirilecek ve oturumlar kapanacak.")
     .setNegativeButton("Vazgeç",null).setPositiveButton("Geri yükle",(d,k)->importBackup(i.getData())).show();
   return;
  }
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
