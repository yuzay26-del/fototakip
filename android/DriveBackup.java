package tr.fototakip.mobile;

import android.content.*;
import android.database.*;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import java.io.*;

/** Tek bir geçici şifreli yedek için salt okunur URI. İzin yalnız Drive etkinliğine verilir. */
public class DriveBackup extends ContentProvider {
 static final String AUTHORITY="tr.fototakip.mobile.backup";
 static final long TTL=24L*60*60*1000;

 static File directory(Context context){
  return new File(context.getCacheDir(),"drive");
 }
 static void cleanup(Context context){
  File[] files=directory(context).listFiles();
  if(files!=null)for(File f:files)if(System.currentTimeMillis()-f.lastModified()>TTL)f.delete();
 }
 public boolean onCreate(){return true;}
 public String getType(Uri uri){return "application/octet-stream";}
 private File file(Uri uri){
  String name=uri.getLastPathSegment();
  if(uri.getPathSegments().size()!=1 || name==null || !name.matches("FotoTakip-[0-9]+-[a-f0-9-]{36}\\.ftk"))
   throw new IllegalArgumentException();
  File f=new File(directory(getContext()),name);
  if(!f.isFile() || System.currentTimeMillis()-f.lastModified()>TTL)throw new IllegalArgumentException();
  return f;
 }
 public ParcelFileDescriptor openFile(Uri uri,String mode)throws FileNotFoundException{
  if(!"r".equals(mode))throw new FileNotFoundException();
  return ParcelFileDescriptor.open(file(uri),ParcelFileDescriptor.MODE_READ_ONLY);
 }
 public Cursor query(Uri uri,String[] projection,String selection,String[] args,String sort){
  File f=file(uri);
  MatrixCursor rows=new MatrixCursor(new String[]{"_display_name","_size"});
  rows.addRow(new Object[]{f.getName(),f.length()});
  return rows;
 }
 public int delete(Uri u,String s,String[] a){throw new UnsupportedOperationException();}
 public int update(Uri u,ContentValues c,String s,String[] a){throw new UnsupportedOperationException();}
 public Uri insert(Uri u,ContentValues c){throw new UnsupportedOperationException();}
}
