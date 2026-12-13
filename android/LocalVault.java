package tr.fototakip.mobile;

import android.os.FileObserver;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import java.io.*;
import java.security.*;
import java.util.concurrent.*;
import javax.crypto.*;

/** Private, single-use file jobs. Only APK-owned paths are accepted. */
final class LocalVault extends FileObserver {
 private static final String ALIAS="FotoTakip.daily.v1";
 private final File root;
 private final ExecutorService worker=Executors.newSingleThreadExecutor();
 LocalVault(File root){super(root.getPath(),MOVED_TO);this.root=root;}

 public void onEvent(int event,String name){
  if(name!=null && name.matches("vault-[a-f0-9]{32}\\.job"))
   worker.execute(()->runJob(name));
 }
 private SecretKey deviceKey(boolean create)throws Exception{
  KeyStore store=KeyStore.getInstance("AndroidKeyStore");
  store.load(null);
  if(store.containsAlias(ALIAS))return (SecretKey)store.getKey(ALIAS,null);
  if(!create)throw new GeneralSecurityException();
  KeyGenerator gen=KeyGenerator.getInstance("AES","AndroidKeyStore");
  gen.init(new KeyGenParameterSpec.Builder(ALIAS,KeyProperties.PURPOSE_ENCRYPT|KeyProperties.PURPOSE_DECRYPT)
   .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
   .setKeySize(256).build());
  return gen.generateKey();
 }
 private void runJob(String name){
  File job=new File(root,name), dir=new File(root,name.substring(0,name.length()-4));
  File src=new File(dir,"input"), dst=new File(dir,"output");
  try{
   File expected=new File(root.getCanonicalFile(),dir.getName());
   if(!dir.getCanonicalFile().equals(expected) ||
      !src.getCanonicalFile().equals(new File(expected,"input")) ||
      !dst.createNewFile())throw new IOException();
   if(new File(dir,"seal").exists())BackupCipher.sealLocal(src,dst,deviceKey(true));
   else try(FileOutputStream out=new FileOutputStream(dst)){BackupCipher.openLocal(src,out,deviceKey(false));}
   new File(dir,"ok").createNewFile();
  }catch(Exception e){
   try{new File(dir,"failed").createNewFile();}catch(IOException ignored){}
  }finally{job.delete();}
 }
}
