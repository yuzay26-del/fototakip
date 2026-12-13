package tr.fototakip.mobile;

import java.io.*;
import java.util.Arrays;
import java.security.*;

public class BackupCipherTest {
 static final char[] PASS="Örnek test parolası".toCharArray();
 static void reject(byte[] data,char[] pass,long limit)throws Exception{
  try{
   BackupCipher.decrypt(new ByteArrayInputStream(data),new ByteArrayOutputStream(),pass,limit);
   throw new AssertionError("Invalid archive accepted");
  }catch(IOException|GeneralSecurityException expected){}
 }
 public static void main(String[] args)throws Exception{
  byte[] input=new byte[600001];
  new SecureRandom().nextBytes(input);
  ByteArrayOutputStream encrypted=new ByteArrayOutputStream(), restored=new ByteArrayOutputStream();
  if(BackupCipher.encrypt(new ByteArrayInputStream(input),encrypted,PASS)!=input.length)throw new AssertionError();
  byte[] data=encrypted.toByteArray();
  BackupCipher.decrypt(new ByteArrayInputStream(data),restored,PASS,input.length);
  if(!Arrays.equals(input,restored.toByteArray()))throw new AssertionError();
  reject(data,"incorrect".toCharArray(),input.length);
  reject(data,PASS,input.length-1);
  reject(Arrays.copyOf(data,data.length-20),PASS,input.length);
  reject(Arrays.copyOf(data,data.length+1),PASS,input.length);
  data[123]^=1;
  reject(data,PASS,input.length);
  System.out.println("BackupCipher OK");
 }
}
