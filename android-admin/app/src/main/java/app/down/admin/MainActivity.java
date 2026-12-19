package app.down.admin;
import android.app.Activity;
import android.os.Bundle;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.graphics.Color;
public class MainActivity extends Activity {
 private WebView web;
 private static final String ADMIN_URL="https://down-messenger.onrender.com/admin.html";
 @Override public void onCreate(Bundle state){super.onCreate(state);getWindow().setStatusBarColor(Color.rgb(8,10,12));getWindow().setNavigationBarColor(Color.rgb(8,10,12));web=new WebView(this);WebSettings s=web.getSettings();s.setJavaScriptEnabled(true);s.setDomStorageEnabled(true);s.setDatabaseEnabled(true);s.setSupportZoom(false);s.setAllowFileAccess(false);s.setAllowFileAccessFromFileURLs(false);s.setAllowUniversalAccessFromFileURLs(false);s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);web.setWebViewClient(new WebViewClient(){@Override public boolean shouldOverrideUrlLoading(WebView view,android.webkit.WebResourceRequest request){android.net.Uri target=request.getUrl();if("https".equalsIgnoreCase(target.getScheme())&&"down-messenger.onrender.com".equalsIgnoreCase(target.getHost()))return false;String scheme=target.getScheme()==null?"":target.getScheme().toLowerCase(java.util.Locale.ROOT);if("https".equals(scheme)||"http".equals(scheme)||"mailto".equals(scheme)||"tel".equals(scheme)){try{startActivity(new android.content.Intent(android.content.Intent.ACTION_VIEW,target));}catch(Exception ignored){}}return true;}});web.setWebChromeClient(new WebChromeClient());setContentView(web);if(state==null)web.loadUrl(ADMIN_URL);else web.restoreState(state);}
 @Override protected void onSaveInstanceState(Bundle out){super.onSaveInstanceState(out);if(web!=null)web.saveState(out);}
 @Override public void onBackPressed(){if(web!=null&&web.canGoBack())web.goBack();else super.onBackPressed();}
 @Override protected void onDestroy(){if(web!=null){web.destroy();web=null;}super.onDestroy();}
}
