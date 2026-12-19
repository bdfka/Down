package app.down.messenger;
import android.Manifest;
import android.app.Activity;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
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
 private static final String MESSAGE_CHANNEL="justus_messages";
 private String pendingNotificationTitle,pendingNotificationBody;
 private static final String APP_URL="https://down-messenger.onrender.com/mobile.html";
 private boolean pageReady=false;
 private boolean offlinePageShowing=false;
 private final Handler mainHandler=new Handler(Looper.getMainLooper());
 private final Runnable pageLoadWatchdog=()->{if(!pageReady&&!offlinePageShowing)showOfflinePage(isNetworkAvailable());};
 private ConnectivityManager.NetworkCallback networkCallback;
 private String pendingShareText;

 @Override public void onCreate(Bundle state){
  super.onCreate(state);
  getWindow().setStatusBarColor(android.graphics.Color.BLACK);
  getWindow().getDecorView().setSystemUiVisibility(0);
  getWindow().setNavigationBarColor(android.graphics.Color.BLACK);
  web=new WebView(this);
  WebSettings s=web.getSettings();
  s.setJavaScriptEnabled(true);
  s.setDomStorageEnabled(true);
  s.setDatabaseEnabled(true);
  s.setMediaPlaybackRequiresUserGesture(false);
  s.setSupportZoom(false);
  s.setAllowFileAccess(false);
  s.setAllowFileAccessFromFileURLs(false);
  s.setAllowUniversalAccessFromFileURLs(false);
  s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
  web.addJavascriptInterface(new WebAppBridge(),"WerwNative");
  createNotificationChannel();
  web.setWebViewClient(new WebViewClient(){
   @Override public void onPageStarted(WebView view,String url,android.graphics.Bitmap favicon){
    if(!offlinePageShowing){pageReady=false;mainHandler.removeCallbacks(pageLoadWatchdog);mainHandler.postDelayed(pageLoadWatchdog,20000);}
   }
   @Override public boolean shouldOverrideUrlLoading(WebView view,WebResourceRequest request){
    String url=request.getUrl().toString();
    if(url.startsWith("https://github.com/bdfka/Down/releases/download/")&&url.endsWith("Down-Android.apk")){
     try{startActivity(new Intent(Intent.ACTION_VIEW,Uri.parse(url)));}catch(Exception ignored){}
     return true;
    }
    Uri target=request.getUrl();
    if("https".equalsIgnoreCase(target.getScheme())&&"down-messenger.onrender.com".equalsIgnoreCase(target.getHost()))return false;
    String scheme=target.getScheme()==null?"":target.getScheme().toLowerCase(java.util.Locale.ROOT);
    if("https".equals(scheme)||"http".equals(scheme)||"mailto".equals(scheme)||"tel".equals(scheme)){
     try{startActivity(new Intent(Intent.ACTION_VIEW,target));}catch(Exception ignored){}
    }
    return true;
   }
   @Override public void onPageFinished(WebView view,String url){if(!offlinePageShowing){pageReady=true;mainHandler.removeCallbacks(pageLoadWatchdog);deliverShare();}}
   @Override public void onReceivedError(WebView view,WebResourceRequest request,android.webkit.WebResourceError error){if(request.isForMainFrame())showOfflinePage(isNetworkAvailable());}
   @Override public void onReceivedHttpError(WebView view,WebResourceRequest request,android.webkit.WebResourceResponse response){if(request.isForMainFrame()&&response.getStatusCode()>=500)showOfflinePage(isNetworkAvailable());}
   @SuppressWarnings("deprecation") @Override public void onReceivedError(WebView view,int errorCode,String description,String failingUrl){if(Build.VERSION.SDK_INT<23)showOfflinePage(isNetworkAvailable());}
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
  registerNetworkCallback();
  if(state==null)loadApp();else{web.restoreState(state);mainHandler.postDelayed(pageLoadWatchdog,20000);}
  receiveShare(getIntent());
 }


 private boolean isNetworkAvailable(){
  try{ConnectivityManager cm=(ConnectivityManager)getSystemService(CONNECTIVITY_SERVICE);if(cm==null)return false;android.net.Network active=cm.getActiveNetwork();if(active==null)return false;NetworkCapabilities caps=cm.getNetworkCapabilities(active);return caps!=null&&caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)&&caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED);}catch(Exception ignored){return false;}
 }
 private void registerNetworkCallback(){
  if(Build.VERSION.SDK_INT<24)return;try{ConnectivityManager cm=(ConnectivityManager)getSystemService(CONNECTIVITY_SERVICE);if(cm==null)return;networkCallback=new ConnectivityManager.NetworkCallback(){@Override public void onAvailable(Network network){runOnUiThread(()->{if(offlinePageShowing)loadApp();});}};cm.registerDefaultNetworkCallback(networkCallback);}catch(Exception ignored){}
 }
 private void loadApp(){if(web==null)return;offlinePageShowing=false;pageReady=false;mainHandler.removeCallbacks(pageLoadWatchdog);web.loadUrl(APP_URL);mainHandler.postDelayed(pageLoadWatchdog,20000);}
 private void showOfflinePage(boolean internetAvailable){
  if(web==null||offlinePageShowing)return;offlinePageShowing=true;pageReady=true;mainHandler.removeCallbacks(pageLoadWatchdog);web.loadDataWithBaseURL(APP_URL,offlineHtml(internetAvailable),"text/html","UTF-8",null);
 }
 private String offlineHtml(boolean internetAvailable){
  String title=internetAvailable?"Не удаётся подключиться":"Нет подключения к интернету";
  String subtitle=internetAvailable?"Сервер JustUs пока не отвечает. Проверь подключение и попробуй ещё раз.":"Похоже, интернет пропал. Проверь Wi-Fi или мобильную сеть — мы подождём здесь.";
  return "<!doctype html><html lang='ru'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1,viewport-fit=cover'><meta name='theme-color' content='#070d0b'><style>*{box-sizing:border-box}html,body{height:100%;margin:0}body{display:grid;place-items:center;background:radial-gradient(ellipse at 50% 25%,#123b2b 0,#091610 42%,#050907 100%);color:#effff5;font:16px system-ui,-apple-system,Segoe UI,sans-serif;overflow:hidden}.wrap{width:min(440px,90vw);text-align:center;padding:26px 18px;animation:appear .65s cubic-bezier(.2,.8,.2,1) both}.art{width:min(280px,72vw);height:230px;margin:0 auto 18px;overflow:visible}.orbit{transform-origin:140px 112px;animation:spin 14s linear infinite}.sat{transform-origin:140px 112px;animation:spin 5s linear infinite reverse}.float{animation:float 3s ease-in-out infinite}.pulse{animation:pulse 1.8s ease-in-out infinite}.dash{stroke-dasharray:7 9;animation:dash 2.4s linear infinite}.title{font-size:clamp(23px,6vw,29px);font-weight:800;letter-spacing:-.7px;margin:0 0 9px}.sub{color:#9cb9a9;line-height:1.55;font-size:14px;margin:0 auto;max-width:330px}.retry{margin-top:24px;border:0;border-radius:14px;padding:13px 24px;background:#25d366;color:#05200f;font-weight:800;font-size:15px;box-shadow:0 8px 28px #25d36635;animation:buttonGlow 2.5s ease-in-out infinite;cursor:pointer}.retry:active{transform:scale(.97)}.foot{margin-top:18px;color:#668575;font-size:11px;letter-spacing:2px}@keyframes appear{from{opacity:0;transform:translateY(16px) scale(.97)}to{opacity:1;transform:none}}@keyframes spin{to{transform:rotate(360deg)}}@keyframes float{50%{transform:translateY(-8px)}}@keyframes pulse{50%{opacity:.35;transform:scale(.92)}}@keyframes dash{to{stroke-dashoffset:-32}}@keyframes buttonGlow{50%{box-shadow:0 8px 36px #25d36670}}@media(prefers-reduced-motion:reduce){*{animation:none!important}}</style></head><body><main class='wrap'><svg class='art' viewBox='0 0 280 230' fill='none' aria-label='Анимированная иллюстрация отсутствия сети'><circle class='orbit' cx='140' cy='112' r='86' stroke='#2b7550' stroke-width='1.5' stroke-dasharray='3 9'/><circle class='sat' cx='140' cy='26' r='5' fill='#55f09a'/><g class='float'><path d='M140 47c-39 0-71 32-71 71s32 71 71 71 71-32 71-71-32-71-71-71Z' fill='#0e2b1d' stroke='#28734b' stroke-width='2'/><path d='M89 107c28-26 74-26 102 0M103 125c21-19 53-19 74 0M119 143c12-10 30-10 42 0' stroke='#58d98d' stroke-width='7' stroke-linecap='round' opacity='.85'/><path d='m112 82 56 60' stroke='#ff7c83' stroke-width='8' stroke-linecap='round'/><path d='m168 82-56 60' stroke='#ff7c83' stroke-width='8' stroke-linecap='round'/><circle cx='140' cy='119' r='94' stroke='#1f5538' stroke-width='1' opacity='.5'/></g><g class='pulse'><path d='M39 54h26M52 41v26M218 164h23M229.5 152.5v23' stroke='#68e69b' stroke-width='2' stroke-linecap='round'/></g><path class='dash' d='M22 188c28-17 42-17 60 0m116 0c18-17 32-17 60 0' stroke='#3b9e67' stroke-width='2' stroke-linecap='round'/><circle cx='36' cy='105' r='3' fill='#70e8a1' class='pulse'/><circle cx='244' cy='83' r='4' fill='#70e8a1' class='pulse'/></svg><h1 class='title'>"+title+"</h1><p class='sub'>"+subtitle+"</p><button class='retry' onclick='try{WerwNative.retryConnection()}catch(e){location.reload()}'>Повторить подключение</button><div class='foot'>JUSTUS · МЫ РЯДОМ</div></main></body></html>";
 }
 private void createNotificationChannel(){
  if(Build.VERSION.SDK_INT>=Build.VERSION_CODES.O){
   NotificationChannel channel=new NotificationChannel(UPDATE_CHANNEL,"Обновления JustUs",NotificationManager.IMPORTANCE_DEFAULT);
   channel.setDescription("Уведомления о новых версиях JustUs");
   getSystemService(NotificationManager.class).createNotificationChannel(channel);
   NotificationChannel messages=new NotificationChannel(MESSAGE_CHANNEL,"Сообщения JustUs",NotificationManager.IMPORTANCE_HIGH);
   messages.setDescription("Уведомления о новых сообщениях в чатах");
   getSystemService(NotificationManager.class).createNotificationChannel(messages);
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
 private void postMessageNotification(String title,String body,String tag){
  NotificationManager manager=(NotificationManager)getSystemService(NOTIFICATION_SERVICE);
  Intent intent=new Intent(this,MainActivity.class);intent.addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP|Intent.FLAG_ACTIVITY_SINGLE_TOP);
  int requestCode=tag==null?8:(tag.hashCode()&0x7fffffff);
  PendingIntent pending=PendingIntent.getActivity(this,requestCode,intent,PendingIntent.FLAG_UPDATE_CURRENT|(Build.VERSION.SDK_INT>=23?PendingIntent.FLAG_IMMUTABLE:0));
  Notification.Builder builder=Build.VERSION.SDK_INT>=Build.VERSION_CODES.O?new Notification.Builder(this,MESSAGE_CHANNEL):new Notification.Builder(this);
  builder.setSmallIcon(getApplicationInfo().icon).setContentTitle(title==null||title.trim().isEmpty()?"JustUs":title).setContentText(body==null?"":body).setStyle(new Notification.BigTextStyle().bigText(body==null?"":body)).setContentIntent(pending).setAutoCancel(true);
  manager.notify(requestCode==0?8:requestCode,builder.build());
 }
 private class WebAppBridge{
  @JavascriptInterface public void retryConnection(){runOnUiThread(()->loadApp());}
  @JavascriptInterface public void requestNotificationPermission(){runOnUiThread(()->{if(Build.VERSION.SDK_INT>=33&&checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)!=PackageManager.PERMISSION_GRANTED)requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS},44);});}
  @JavascriptInterface public void showMessageNotification(String title,String body,String tag){runOnUiThread(()->{if(Build.VERSION.SDK_INT>=33&&checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)!=PackageManager.PERMISSION_GRANTED)return;postMessageNotification(title,body,tag);});}
  @JavascriptInterface public void showNotification(String title,String body){
   runOnUiThread(()->{
    pendingNotificationTitle=title==null?"JustUs":title;pendingNotificationBody=body==null?"":body;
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
  mainHandler.removeCallbacks(pageLoadWatchdog);
  if(Build.VERSION.SDK_INT>=24&&networkCallback!=null){try{((ConnectivityManager)getSystemService(CONNECTIVITY_SERVICE)).unregisterNetworkCallback(networkCallback);}catch(Exception ignored){}networkCallback=null;}
  if(pendingFileCallback!=null){pendingFileCallback.onReceiveValue(null);pendingFileCallback=null;}
  if(web!=null){web.destroy();web=null;}
  super.onDestroy();
 }
}
