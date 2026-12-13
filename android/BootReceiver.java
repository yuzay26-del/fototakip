package tr.fototakip.mobile;
import android.content.*;

public final class BootReceiver extends BroadcastReceiver {
 public void onReceive(Context context,Intent intent){
  String a=intent.getAction();
  // Güncellemeden sonra da başlat: yoksa sunucu, biri uygulamayı açana kadar kapalı kalır.
  if((Intent.ACTION_BOOT_COMPLETED.equals(a) || Intent.ACTION_MY_PACKAGE_REPLACED.equals(a)) &&
      context.getSharedPreferences("service",0).getBoolean("boot",false)){
   context.startForegroundService(new Intent(context,ServerService.class));
  }
 }
}
