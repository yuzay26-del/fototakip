package tr.fototakip.mobile;
import android.content.*;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.database.*;
import java.io.*;
public class Shot extends ContentProvider {
 public boolean onCreate(){return true;}
 public String getType(Uri u){return "image/jpeg";}
 public ParcelFileDescriptor openFile(Uri u,String mode)throws FileNotFoundException{
  return ParcelFileDescriptor.open(new File(getContext().getCacheDir(),"shot.jpg"),ParcelFileDescriptor.parseMode(mode));
 }
 public Cursor query(Uri u,String[] p,String s,String[] a,String o){
  MatrixCursor m=new MatrixCursor(new String[]{"_display_name","_size"});
  m.addRow(new Object[]{"shot.jpg",new File(getContext().getCacheDir(),"shot.jpg").length()});return m;
 }
 public int delete(Uri u,String s,String[] a){return 0;}
 public int update(Uri u,ContentValues c,String s,String[] a){return 0;}
 public Uri insert(Uri u,ContentValues c){return null;}
}
