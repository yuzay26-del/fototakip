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
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.zip.*;

public class Main extends Activity {
 static native int start();

 static final String key=UUID.randomUUID().toString();
 static final Uri shot=Uri.parse("content://tr.fototakip.mobile.shot/shot.jpg");
 static final int SAVE_REPORT_CSV=8;
 WebView web;
 TextView status;
 File data;
 String base, geoOrigin;
 String pendingReportCsv;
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
    for(int i=0;i<18000;i++){
     if(isDestroyed())return;
     if(i==600){
      if(!new File(data,"restore").exists() && !ready.exists())break;
      runOnUiThread(()->status.setText("Yedek doğrulanıyor ve kurtarma kopyası hazırlanıyor…"));
     }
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
   @JavascriptInterface public void saveReportCsv(String name,String csv){
    runOnUiThread(()->{
     if(web.getUrl()==null || !web.getUrl().startsWith(base+"/") || pendingReportCsv!=null
         || name==null || !name.matches("BL-[0-9]{4}-[0-9]{6,}\\.csv") || csv==null || !csv.startsWith("\uFEFF"))return;
     pendingReportCsv=csv;
     try{
      Intent save=new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
        .setType("text/csv").putExtra(Intent.EXTRA_TITLE,name);
      startActivityForResult(save,SAVE_REPORT_CSV);
     }catch(ActivityNotFoundException e){
      pendingReportCsv=null;
      Toast.makeText(Main.this,"Dosya seçici bulunamadı",Toast.LENGTH_LONG).show();
     }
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
      backupPassword(null);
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
 EditText passwordField(String hint){
  EditText field=new EditText(this);
  field.setInputType(android.text.InputType.TYPE_CLASS_TEXT|android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD);
  field.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);
  field.setHint(hint);
  return field;
 }
 void backupPassword(Uri source){
  boolean save=source==null;
  LinearLayout fields=new LinearLayout(this);
  fields.setOrientation(LinearLayout.VERTICAL);
  fields.setPadding(40,12,40,12);
  EditText pass=passwordField("Yedek parolası"), again=passwordField("Parolayı tekrar yazın");
  fields.addView(pass);
  if(save)fields.addView(again);
  AlertDialog dialog=new AlertDialog.Builder(this).setTitle(save?"Şifreli Drive yedeği":"Yedeği geri yükle")
    .setMessage(save?"En az 12 karakter seçin. Parolayı ayrı saklayın. Unutursanız yedek açılamaz. Drive ekranında hesabı ve klasörü kontrol edin.":
      "Yalnızca kendi yedeğinizi kullanın. Eski ZIP için parola alanını boş bırakın. Yeniden başlatınca mevcut kayıtlar kalıcı olarak değiştirilecek.")
    .setView(fields).setNegativeButton("Vazgeç",null)
    .setPositiveButton(save?"Drive’ı aç":"Geri yükle",null).create();
  dialog.getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
  dialog.show();
  dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v->{
   if(save && (pass.length()<12 || !android.text.TextUtils.equals(pass.getText(),again.getText()))){
    pass.setError("En az 12 karakter ve iki alanda aynı parola gerekli.");return;
   }
   char[] secret=new char[pass.length()];
   pass.getText().getChars(0,pass.length(),secret,0);
   pass.setText("");again.setText("");dialog.dismiss();
   if(save)exportBackup(null,secret);else importBackup(source,secret);
  });
 }
 void exportBackup(Uri dest,char[] secret){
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
     archive=new File(dir,"FotoTakip-"+System.currentTimeMillis()+"-"+UUID.randomUUID()+".ftk");
    }
    try(InputStream in=conn.getInputStream(); OutputStream out=dest==null?new FileOutputStream(archive):getContentResolver().openOutputStream(dest)){
     byte[] buf=new byte[65536];int count;long total=0;
     if(dest==null)total=BackupCipher.encrypt(new BufferedInputStream(in,262144),out,secret);
     else while((count=in.read(buf))!=-1){out.write(buf,0,count);total+=count;}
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
   }finally{Arrays.fill(secret,(char)0);if(conn!=null)conn.disconnect();}
  }).start();
 }
 void shareWithDrive(File archive){
  Uri uri=new Uri.Builder().scheme("content").authority(DriveBackup.AUTHORITY).appendPath(archive.getName()).build();
  Intent upload=new Intent(Intent.ACTION_SEND).setPackage("com.google.android.apps.docs")
      .setType("application/octet-stream").putExtra(Intent.EXTRA_STREAM,uri)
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
 /** Pil optimizasyonu açıkken Android ekran kapalıyken ağı keser; ekip sunucuya ulaşamaz. */
 void askBatteryExemption(){
  if(getSystemService(PowerManager.class).isIgnoringBatteryOptimizations(getPackageName()))return;
  new AlertDialog.Builder(this).setTitle("Arka planda çalışma")
   .setMessage("Ekran kapalıyken ekibin sunucuya ulaşabilmesi için FotoTakip pil optimizasyonundan muaf tutulmalı. Samsung, Xiaomi ve Huawei'de ayrıca pil ayarlarından uygulamanın \"uyku moduna\" alınmadığını kontrol edin.")
   .setPositiveButton("İzin ver",(d,k)->{
    try{startActivity(new Intent(android.provider.Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS,Uri.parse("package:"+getPackageName())));}
    catch(ActivityNotFoundException e){Toast.makeText(this,"Pil ayarlarından FotoTakip'i \"Kısıtlanmamış\" yapın.",Toast.LENGTH_LONG).show();}
   }).setNegativeButton("Sonra",null).show();
 }
 void serviceOptions(){
  SharedPreferences prefs=getSharedPreferences("service",0);
  boolean[] flags={prefs.getBoolean("boot",false),prefs.getBoolean("wake",false)};
  new AlertDialog.Builder(this).setTitle("Sunucu ayarları")
   .setMultiChoiceItems(new String[]{"Telefon açılınca başlat","Ekran kapalıyken işlemciyi uyanık tut (pil tüketir)"},flags,(d,k,b)->flags[k]=b)
   .setPositiveButton("Kaydet",(d,k)->{
    prefs.edit().putBoolean("boot",flags[0]).putBoolean("wake",flags[1]).apply();
    startService(new Intent(this,ServerService.class).setAction("settings"));
    if(flags[0]||flags[1])askBatteryExemption();
   }).setNegativeButton("Vazgeç",null)
   .setNeutralButton("Sunucuyu durdur",(d,k)->stopServer()).show();
 }
 void importBackup(Uri uri,char[] secret){
  String cookies=CookieManager.getInstance().getCookie(base);
  AlertDialog wait=new AlertDialog.Builder(this).setMessage("Yedek doğrulanıyor…").setCancelable(false).show();
  new Thread(()->{
   File tmp=new File(data,"incoming.tmp"), source=new File(data,"incoming.zip");
   java.net.HttpURLConnection conn=null;
   try{
    try(InputStream in=getContentResolver().openInputStream(uri); FileOutputStream out=new FileOutputStream(tmp)){
     byte[] buf=new byte[65536];int n;long size=0;
     long limit=Math.min(8L<<30,data.getUsableSpace()-(32L<<20));
     if(secret.length>0)BackupCipher.decrypt(in,out,secret,limit);
     else while((n=in.read(buf))!=-1){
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
     // IndexedDB'deki bekleyen fotoğrafları silme.
     web.evaluateJavascript("navigator.serviceWorker?.controller?.postMessage('clear-private')",null);
     CookieManager.getInstance().removeAllCookies(null);
     new AlertDialog.Builder(this).setMessage("Yedek doğrulandı. Sunucuyu durdurup FotoTakip’i yeniden açın. Yedekteki hesapla giriş yapın.")
      .setCancelable(false).setPositiveButton("Durdur",(d,k)->stopServer()).show();
    });
   }catch(Exception e){
    runOnUiThread(()->{wait.dismiss();Toast.makeText(this,"İçe aktarma doğrulanamadı. Parolayı, dosyayı, boş alanı ve oturumu kontrol edin.",Toast.LENGTH_LONG).show();});
   }finally{Arrays.fill(secret,(char)0);if(conn!=null)conn.disconnect();tmp.delete();source.delete();}
  }).start();
 }
 protected void onActivityResult(int n,int result,Intent i){
  if(n==SAVE_REPORT_CSV){
   String csv=pendingReportCsv;
   pendingReportCsv=null;
   Uri dest=i==null?null:i.getData();
   if(result==RESULT_OK && csv!=null && dest!=null && "content".equals(dest.getScheme()))
    saveReportCsv(dest,csv);
   return;
  }
  if(n==5){
   if(result==RESULT_OK && i!=null && i.getData()!=null && "content".equals(i.getData().getScheme()))
    backupPassword(i.getData());
   return;
  }
  if(n==4){
   if(result==RESULT_OK && i!=null && i.getData()!=null){
    exportBackup(i.getData(),new char[0]);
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
 void saveReportCsv(Uri dest,String csv){
  new Thread(()->{
   try(OutputStream stream=getContentResolver().openOutputStream(dest)){
    if(stream==null)throw new IOException();
    try(Writer writer=new OutputStreamWriter(stream,StandardCharsets.UTF_8)){
     writer.write(csv);
    }
   }catch(IOException|SecurityException e){
    runOnUiThread(()->Toast.makeText(this,"Rapor kaydedilemedi",Toast.LENGTH_LONG).show());
    return;
   }
   runOnUiThread(()->Toast.makeText(this,"Rapor kaydedildi",Toast.LENGTH_SHORT).show());
  }).start();
 }
 public void onBackPressed(){if(web!=null&&web.canGoBack())web.goBack();else moveTaskToBack(true);}
}
