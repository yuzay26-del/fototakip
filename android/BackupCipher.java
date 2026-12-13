package tr.fototakip.mobile;

import java.io.*;
import java.nio.ByteBuffer;
import java.security.*;
import java.util.Arrays;
import javax.crypto.*;
import javax.crypto.spec.*;

/** FTK1: random salt, independently authenticated ordered chunks, mandatory empty final chunk. */
final class BackupCipher {
 private static final int MAGIC=0x46544b31, BLOCK=256*1024;
 private static SecretKey derive(char[] password, byte[] salt) throws GeneralSecurityException {
  PBEKeySpec spec=new PBEKeySpec(password,salt,600000,256);
  try{
   byte[] key=SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256").generateSecret(spec).getEncoded();
   try{return new SecretKeySpec(key,"AES");}finally{Arrays.fill(key,(byte)0);}
  }finally{spec.clearPassword();}
 }
 private static Cipher block(SecretKey key,long index,int mode)throws GeneralSecurityException{
  byte[] nonce=ByteBuffer.allocate(12).putInt(MAGIC).putLong(index).array();
  Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");
  cipher.init(mode,key,new GCMParameterSpec(128,nonce));
  return cipher;
 }
 static long encrypt(InputStream in,OutputStream dest,char[] password)throws IOException,GeneralSecurityException{
  DataOutputStream out=new DataOutputStream(dest);
  byte[] salt=new byte[16], buf=new byte[BLOCK];
  new SecureRandom().nextBytes(salt);
  SecretKey key=derive(password,salt);
  out.writeInt(MAGIC);out.write(salt);
  long total=0,index=0;
  while(true){
   int n=in.read(buf);
   if(n<0)n=0;
   byte[] sealed=block(key,index++,Cipher.ENCRYPT_MODE).doFinal(buf,0,n);
   out.writeInt(sealed.length);out.write(sealed);
   if(n==0)return total;
   total+=n;
  }
 }
 static void decrypt(InputStream src,OutputStream out,char[] password,long limit)throws IOException,GeneralSecurityException{
  DataInputStream in=new DataInputStream(src);
  if(in.readInt()!=MAGIC)throw new IOException();
  byte[] salt=new byte[16], buf=new byte[BLOCK+16];
  in.readFully(salt);
  SecretKey key=derive(password,salt);
  for(long index=0;;index++){
   int n=in.readInt();
   if(n<16 || n>buf.length || (limit-=n-16)<0)throw new IOException();
   in.readFully(buf,0,n);
   byte[] plain=block(key,index,Cipher.DECRYPT_MODE).doFinal(buf,0,n);
   if(plain.length==0){
    if(in.read()!=-1)throw new IOException();
    return;
   }
   out.write(plain);
  }
 }
 // FTL1: cihaz anahtarı yalnızca tek kullanımlık yedek parolasını sarar.
 private static char[] password(byte[] raw){
  char[] chars=new char[raw.length*2];
  for(int i=0;i<raw.length;i++){
   chars[2*i]=Character.forDigit((raw[i]>>>4)&15,16);
   chars[2*i+1]=Character.forDigit(raw[i]&15,16);
  }
  Arrays.fill(raw,(byte)0);
  return chars;
 }
 static void openLocal(File file,OutputStream out,SecretKey device)throws Exception{
  try(DataInputStream in=new DataInputStream(new BufferedInputStream(new FileInputStream(file)))){
   if(in.readInt()!=0x46544c31)throw new IOException();
   byte[] iv=new byte[12], wrapped=new byte[48];
   in.readFully(iv);in.readFully(wrapped);
   Cipher aes=Cipher.getInstance("AES/GCM/NoPadding");
   aes.init(Cipher.DECRYPT_MODE,device,new GCMParameterSpec(128,iv));
   char[] pass=password(aes.doFinal(wrapped));
   try{BackupCipher.decrypt(in,out,pass,8L<<30);}finally{Arrays.fill(pass,(char)0);}
  }
 }
 static void sealLocal(File src,File dst,SecretKey device)throws Exception{
  MessageDigest plain=MessageDigest.getInstance("SHA-256");
  try(DigestInputStream in=new DigestInputStream(new BufferedInputStream(new FileInputStream(src),262144),plain);
      DataOutputStream out=new DataOutputStream(new FileOutputStream(dst))){
   Cipher aes=Cipher.getInstance("AES/GCM/NoPadding");
   aes.init(Cipher.ENCRYPT_MODE,device);
   byte[] raw=new byte[32];
   new SecureRandom().nextBytes(raw);
   out.writeInt(0x46544c31);out.write(aes.getIV());out.write(aes.doFinal(raw));
   char[] pass=password(raw);
   try{if(BackupCipher.encrypt(in,out,pass)!=src.length())throw new IOException();}
   finally{Arrays.fill(pass,(char)0);}
  }
  MessageDigest check=MessageDigest.getInstance("SHA-256");
  openLocal(dst,new DigestOutputStream(new OutputStream(){
   public void write(int b){}
   public void write(byte[] b,int off,int len){}
  },check),device);
  if(!MessageDigest.isEqual(plain.digest(),check.digest()))throw new IOException();
 }
}
