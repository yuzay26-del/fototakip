package tr.fototakip.mobile;
import android.content.*;

public final class BootReceiver extends BroadcastReceiver {
 public void onReceive(Context context,Intent intent){
  if(Intent.ACTION_BOOT_COMPLETED.equals(intent.getAction()) &&
      context.getSharedPreferences("service",0).getBoolean("boot",false)){
   context.startForegroundService(new Intent(context,ServerService.class));
  }
 }
}
