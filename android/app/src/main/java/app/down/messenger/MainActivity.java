package app.down.messenger;
import android.Manifest;
import android.app.Activity;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.os.Build;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.Bundle;
import android.net.Uri;
import android.webkit.ValueCallback;
import android.content.ClipData;
import android.webkit.WebResourceRequest;
import android.webkit.PermissionRequest;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.webkit.JavascriptInterface;
import org.json.JSONObject;

public class MainActivity extends Activity {
 private WebView web;
 private PermissionRequest pendingRequest;
 private static final int MEDIA_PERMISSION_REQUEST=41;
 private static final int FILE_CHOOSER_REQUEST=43;
 private ValueCallback<Uri[]> pendingFileCallback;
 private static final int NOTIFICATION_PERMISSION_REQUEST=42;
 private static final String UPDATE_CHANNEL="werw_updates";
 private String pendingNotificationTitle,pendingNotificationBody;
 private static final String APP_URL="https://down-messenger.onrender.com/mobile.html";
 private boolean pageReady=false;
 private String pendingShareText;

 @Override public void onCreate(Bundle state){
  super.onCreate(state);
  getWindow().setStatusBarColor(android.graphics.Color.rgb(243,246,252));
  getWindow().getDecorView().setSystemUiVisibility(android.view.View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR);
  getWindow().setNavigationBarColor(android.graphics.Color.BLACK);
  web=new WebView(this);
  WebSettings s=web.getSettings();
  s.setJavaScriptEnabled(true);
  s.setDomStorageEnabled(true);
  s.setDatabaseEnabled(true);
  s.setMediaPlaybackRequiresUserGesture(false);
  s.setSupportZoom(false);
  web.addJavascriptInterface(new WebAppBridge(),"WerwNative");
  createNotificationChannel();
  web.setWebViewClient(new WebViewClient(){
   @Override public boolean shouldOverrideUrlLoading(WebView view,WebResourceRequest request){
    String url=request.getUrl().toString();
    if(url.startsWith("https://github.com/bdfka/Down/releases/download/")&&url.endsWith("Down-Android.apk")){
     try{startActivity(new Intent(Intent.ACTION_VIEW,Uri.parse(url)));}catch(Exception ignored){}
     return true;
    }
    return false;
   }
   @Override public void onPageFinished(WebView view,String url){pageReady=true;deliverShare();}
  });
  web.setWebChromeClient(new WebChromeClient(){
   @Override public boolean onShowFileChooser(WebView view,ValueCallback<Uri[]> callback,FileChooserParams params){
    if(pendingFileCallback!=null)pendingFileCallback.onReceiveValue(null);
    pendingFileCallback=callback;
    try{
     Intent pick;
     try{pick=params.createIntent();}catch(Exception ignored){pick=null;}
     if(pick==null){pick=new Intent(Intent.ACTION_OPEN_DOCUMENT);pick.addCategory(Intent.CATEGORY_OPENABLE);pick.setType("*/*");}
     pick.addCategory(Intent.CATEGORY_OPENABLE);
     Intent chooser=Intent.createChooser(pick,"Выберите файл");
     startActivityForResult(chooser,FILE_CHOOSER_REQUEST);
     return true;
    }catch(Exception error){pendingFileCallback=null;callback.onReceiveValue(null);return false;}
   }
   @Override public void onPermissionRequest(PermissionRequest request){
    runOnUiThread(()->{
     boolean audio=false,camera=false;
     for(String r:request.getResources()){
      if(PermissionRequest.RESOURCE_AUDIO_CAPTURE.equals(r))audio=true;
      if(PermissionRequest.RESOURCE_VIDEO_CAPTURE.equals(r))camera=true;
     }
     java.util.ArrayList<String> missing=new java.util.ArrayList<>();
     if(audio&&checkSelfPermission(Manifest.permission.RECORD_AUDIO)!=PackageManager.PERMISSION_GRANTED)missing.add(Manifest.permission.RECORD_AUDIO);
     if(camera&&checkSelfPermission(Manifest.permission.CAMERA)!=PackageManager.PERMISSION_GRANTED)missing.add(Manifest.permission.CAMERA);
     if(missing.isEmpty())request.grant(request.getResources());
     else{pendingRequest=request;requestPermissions(missing.toArray(new String[0]),MEDIA_PERMISSION_REQUEST);}
    });
   }
  });
  setContentView(web);
  if(state==null)web.loadUrl(APP_URL);else web.restoreState(state);
  receiveShare(getIntent());
 }


 private void createNotificationChannel(){
  if(Build.VERSION.SDK_INT>=Build.VERSION_CODES.O){
   NotificationChannel channel=new NotificationChannel(UPDATE_CHANNEL,"Обновления Werw",NotificationManager.IMPORTANCE_DEFAULT);
   channel.setDescription("Уведомления о новых версиях Werw");
   getSystemService(NotificationManager.class).createNotificationChannel(channel);
  }
 }
 private void postUpdateNotification(String title,String body){
  NotificationManager manager=(NotificationManager)getSystemService(NOTIFICATION_SERVICE);
  Intent intent=new Intent(this,MainActivity.class);intent.addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP|Intent.FLAG_ACTIVITY_SINGLE_TOP);
  PendingIntent pending=PendingIntent.getActivity(this,7,intent,PendingIntent.FLAG_UPDATE_CURRENT|(Build.VERSION.SDK_INT>=23?PendingIntent.FLAG_IMMUTABLE:0));
  Notification.Builder builder=Build.VERSION.SDK_INT>=Build.VERSION_CODES.O?new Notification.Builder(this,UPDATE_CHANNEL):new Notification.Builder(this);
  builder.setSmallIcon(getApplicationInfo().icon).setContentTitle(title).setContentText(body).setStyle(new Notification.BigTextStyle().bigText(body)).setContentIntent(pending).setAutoCancel(true);
  manager.notify(7001,builder.build());
 }
 private class WebAppBridge{
  @JavascriptInterface public void showNotification(String title,String body){
   runOnUiThread(()->{
    pendingNotificationTitle=title==null?"Werw":title;pendingNotificationBody=body==null?"":body;
    if(Build.VERSION.SDK_INT>=33&&checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)!=PackageManager.PERMISSION_GRANTED){requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS},NOTIFICATION_PERMISSION_REQUEST);return;}
    postUpdateNotification(pendingNotificationTitle,pendingNotificationBody);
   });
  }
 }

 private void receiveShare(Intent intent){
  if(intent==null||!Intent.ACTION_SEND.equals(intent.getAction()))return;
  CharSequence shared=intent.getCharSequenceExtra(Intent.EXTRA_TEXT);
  String text=shared==null?"":shared.toString();
  String subject=intent.getStringExtra(Intent.EXTRA_SUBJECT);
  if(subject!=null&&!subject.trim().isEmpty()&&!text.startsWith(subject))text=subject+"\n"+text;
  if(!text.trim().isEmpty()){pendingShareText=text;deliverShare();}
 }

 private void deliverShare(){
  if(!pageReady||web==null||pendingShareText==null)return;
  String text=pendingShareText;
  pendingShareText=null;
  web.evaluateJavascript("window.dispatchEvent(new CustomEvent('werw-share',{detail:{text:"+JSONObject.quote(text)+"}}));",null);
 }

 @Override protected void onNewIntent(Intent intent){
  super.onNewIntent(intent);
  setIntent(intent);
  receiveShare(intent);
 }

 @Override public void onRequestPermissionsResult(int code,String[] permissions,int[] results){
  super.onRequestPermissionsResult(code,permissions,results);
  if(code==NOTIFICATION_PERMISSION_REQUEST){if(results.length>0&&results[0]==PackageManager.PERMISSION_GRANTED&&pendingNotificationTitle!=null)postUpdateNotification(pendingNotificationTitle,pendingNotificationBody);return;}
  if(code==MEDIA_PERMISSION_REQUEST&&pendingRequest!=null){
   boolean ok=true;
   for(int r:results)if(r!=PackageManager.PERMISSION_GRANTED)ok=false;
   if(ok)pendingRequest.grant(pendingRequest.getResources());else pendingRequest.deny();
   pendingRequest=null;
  }
 }

 @Override protected void onActivityResult(int requestCode,int resultCode,Intent data){
  super.onActivityResult(requestCode,resultCode,data);
  if(requestCode==FILE_CHOOSER_REQUEST){
   if(pendingFileCallback==null)return;
   Uri[] results=null;
   if(resultCode==RESULT_OK&&data!=null){
    if(data.getClipData()!=null){
     ClipData clip=data.getClipData();results=new Uri[clip.getItemCount()];
     for(int i=0;i<clip.getItemCount();i++)results[i]=clip.getItemAt(i).getUri();
    }else if(data.getData()!=null)results=new Uri[]{data.getData()};
   }
   pendingFileCallback.onReceiveValue(results);pendingFileCallback=null;
  }
 }
 @Override protected void onSaveInstanceState(Bundle out){
  if(web!=null)web.saveState(out);
  super.onSaveInstanceState(out);
 }

 @Override public void onBackPressed(){
  if(web!=null)web.evaluateJavascript("(function(){var r=document.getElementById('root');if(r&&r.classList.contains('open')){var b=document.querySelector('.bk');if(b)b.click();else history.back();}else if(history.length>1){history.back();}})()",null);
  else super.onBackPressed();
 }

 @Override protected void onDestroy(){
  if(pendingFileCallback!=null){pendingFileCallback.onReceiveValue(null);pendingFileCallback=null;}\n  if(web!=null){web.destroy();web=null;}
  super.onDestroy();
 }
}
