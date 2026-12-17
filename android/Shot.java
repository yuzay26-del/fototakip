package tr.fototakip.mobile;
import android.content.*;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.database.*;
import java.io.*;
public class Shot extends ContentProvider {
 static boolean valid(String name){return name!=null && name.matches("shot-[0-9a-f-]{36}[.]jpg");}
 private File photo(Uri uri){
  String name=uri.getLastPathSegment();
  if(!valid(name))throw new IllegalArgumentException();
  return new File(getContext().getCacheDir(),name);
 }
 public boolean onCreate(){return true;}
 public String getType(Uri u){return "image/jpeg";}
 public ParcelFileDescriptor openFile(Uri u,String mode)throws FileNotFoundException{
  return ParcelFileDescriptor.open(photo(u),ParcelFileDescriptor.parseMode(mode));
 }
 public Cursor query(Uri u,String[] p,String s,String[] a,String o){
  MatrixCursor m=new MatrixCursor(new String[]{"_display_name","_size"});
  m.addRow(new Object[]{photo(u).getName(),photo(u).length()});return m;
 }
 public int delete(Uri u,String s,String[] a){return 0;}
 public int update(Uri u,ContentValues c,String s,String[] a){return 0;}
 public Uri insert(Uri u,ContentValues c){return null;}
}
