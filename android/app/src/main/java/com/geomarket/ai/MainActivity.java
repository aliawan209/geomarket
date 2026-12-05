package com.geomarket.ai;

import android.app.Activity;
import android.app.DownloadManager;
import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.Typeface;
import android.net.Uri;
import android.os.Bundle;
import android.os.Environment;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.CookieManager;
import android.webkit.URLUtil;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;
import android.widget.Toast;

/**
 * GeoMarket AI for Android.
 *
 * Opens the deployed GeoMarket AI web app (Streamlit) full-screen. The link comes from
 * app-config.properties at build time, or is typed in once on first launch and remembered.
 */
public class MainActivity extends Activity {

    private static final String PREFS = "geomarket";
    private static final String KEY_URL = "app_url";
    private static final int NAVY = Color.parseColor("#0B1F3A");
    private static final int TEAL = Color.parseColor("#0FA3B1");

    private WebView webView;
    private ProgressBar progress;
    private String appUrl;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        appUrl = savedUrl();
        if (appUrl.isEmpty()) {
            showSetup();
        } else {
            showWeb(savedInstanceState);
        }
    }

    // ------------------------------------------------------------------ link storage
    private String savedUrl() {
        String stored = getSharedPreferences(PREFS, MODE_PRIVATE).getString(KEY_URL, "");
        if (stored != null && !stored.isEmpty()) return stored;
        return BuildConfig.APP_URL == null ? "" : BuildConfig.APP_URL.trim();
    }

    private void saveUrl(String url) {
        SharedPreferences.Editor e = getSharedPreferences(PREFS, MODE_PRIVATE).edit();
        e.putString(KEY_URL, url);
        e.apply();
    }

    // ------------------------------------------------------------------ setup screen
    private void showSetup() {
        webView = null;
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setGravity(Gravity.CENTER_VERTICAL);
        root.setBackgroundColor(NAVY);
        int pad = dp(28);
        root.setPadding(pad, pad, pad, pad);

        TextView title = new TextView(this);
        title.setText("GeoMarket AI");
        title.setTextColor(Color.WHITE);
        title.setTextSize(30);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        root.addView(title);

        TextView sub = new TextView(this);
        sub.setText("Location & marketing analytics for Islamabad and Rawalpindi.\n\n"
                + "Paste the link of your GeoMarket AI web app (for example https://geomarket-ai.streamlit.app). "
                + "You only need to do this once.");
        sub.setTextColor(Color.parseColor("#CBD5E1"));
        sub.setTextSize(15);
        sub.setPadding(0, dp(10), 0, dp(22));
        root.addView(sub);

        final EditText input = new EditText(this);
        input.setHint("https://your-app.streamlit.app");
        input.setHintTextColor(Color.parseColor("#94A3B8"));
        input.setTextColor(Color.BLACK);
        input.setBackgroundColor(Color.WHITE);
        input.setPadding(dp(14), dp(12), dp(14), dp(12));
        input.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        input.setSingleLine(true);
        input.setText(appUrl);
        root.addView(input, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT));

        Button open = new Button(this);
        open.setText("Open GeoMarket AI");
        open.setTextColor(Color.WHITE);
        open.setBackgroundColor(TEAL);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.topMargin = dp(16);
        root.addView(open, lp);

        open.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                String url = input.getText().toString().trim();
                if (!url.startsWith("http://") && !url.startsWith("https://")) url = "https://" + url;
                if (!URLUtil.isNetworkUrl(url) || !url.contains(".")) {
                    Toast.makeText(MainActivity.this, "Please enter a valid link", Toast.LENGTH_SHORT).show();
                    return;
                }
                appUrl = url;
                saveUrl(url);
                showWeb(null);
            }
        });
        setContentView(root);
    }

    // ------------------------------------------------------------------ web screen
    private void showWeb(Bundle state) {
        FrameLayout root = new FrameLayout(this);
        webView = new WebView(this);
        root.addView(webView, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT));

        progress = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        progress.setMax(100);
        root.addView(progress, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(4),
                Gravity.TOP));
        setContentView(root);

        WebSettings s = webView.getSettings();
        s.setJavaScriptEnabled(true);          // Streamlit needs JavaScript
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setLoadWithOverviewMode(true);
        s.setUseWideViewPort(true);
        s.setBuiltInZoomControls(true);
        s.setDisplayZoomControls(false);
        s.setMediaPlaybackRequiresUserGesture(true);
        s.setUserAgentString(s.getUserAgentString() + " GeoMarketAI-Android/" + BuildConfig.VERSION_NAME);

        CookieManager cm = CookieManager.getInstance();
        cm.setAcceptCookie(true);
        cm.setAcceptThirdPartyCookies(webView, true);  // Streamlit Cloud loads the app in a frame

        webView.setWebViewClient(new AppClient());
        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public void onProgressChanged(WebView view, int newProgress) {
                progress.setProgress(newProgress);
                progress.setVisibility(newProgress >= 100 ? View.GONE : View.VISIBLE);
            }
        });
        webView.setDownloadListener(new android.webkit.DownloadListener() {
            @Override
            public void onDownloadStart(String url, String userAgent, String contentDisposition,
                                        String mimeType, long contentLength) {
                handleDownload(url, userAgent, contentDisposition, mimeType);
            }
        });

        if (state != null && webView.restoreState(state) != null) return;
        webView.loadUrl(appUrl);
    }

    /** Keeps the app's own pages inside the app; opens other websites in the browser. */
    private class AppClient extends WebViewClient {
        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            Uri uri = request.getUrl();
            String scheme = uri.getScheme() == null ? "" : uri.getScheme();
            if ("geomarket".equals(scheme)) {          // links on our offline page
                if ("setup".equals(uri.getHost())) showSetup();
                else view.loadUrl(appUrl);
                return true;
            }
            if (isAppHost(uri.getHost())) return false;
            openExternally(uri);
            return true;
        }

        @Override
        public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
            if (request.isForMainFrame()) showOffline(view, String.valueOf(error.getDescription()));
        }
    }

    private boolean isAppHost(String host) {
        if (host == null) return true;
        String appHost = Uri.parse(appUrl).getHost();
        return host.equals(appHost)
                || host.endsWith(".streamlit.app")
                || host.endsWith("streamlit.io")      // Streamlit Cloud wake-up / sign-in pages
                || host.endsWith("github.com");        // sign-in redirects for private apps
    }

    private void showOffline(WebView view, String reason) {
        String html = "<html><head><meta name='viewport' content='width=device-width,initial-scale=1'>"
                + "<style>body{font-family:sans-serif;background:#0B1F3A;color:#E2E8F0;display:flex;"
                + "flex-direction:column;justify-content:center;min-height:90vh;padding:24px}"
                + "h2{color:#fff}a{display:block;text-align:center;padding:14px;margin-top:14px;border-radius:8px;"
                + "text-decoration:none;font-weight:bold}.p{background:#0FA3B1;color:#fff}"
                + ".s{border:1px solid #475569;color:#CBD5E1}</style></head><body>"
                + "<h2>Can't reach GeoMarket AI</h2>"
                + "<p>Check your internet connection. If the app was sleeping, it can take up to a minute to wake up.</p>"
                + "<p style='color:#94A3B8;font-size:12px'>" + android.text.Html.escapeHtml(reason) + "</p>"
                + "<a class='p' href='geomarket://retry'>Try again</a>"
                + "<a class='s' href='geomarket://setup'>Change app link</a></body></html>";
        view.loadDataWithBaseURL(null, html, "text/html", "UTF-8", null);
    }

    // ------------------------------------------------------------------ downloads (PDF / CSV)
    private void handleDownload(String url, String userAgent, String contentDisposition, String mimeType) {
        if (!URLUtil.isNetworkUrl(url)) {
            Toast.makeText(this, "This download can't be saved inside the app - opening in your browser",
                    Toast.LENGTH_LONG).show();
            openExternally(Uri.parse(appUrl));
            return;
        }
        try {
            String name = URLUtil.guessFileName(url, contentDisposition, mimeType);
            DownloadManager.Request req = new DownloadManager.Request(Uri.parse(url));
            req.setMimeType(mimeType);
            String cookies = CookieManager.getInstance().getCookie(url);
            if (cookies != null) req.addRequestHeader("Cookie", cookies);
            req.addRequestHeader("User-Agent", userAgent);
            req.setTitle(name);
            req.setDescription("GeoMarket AI");
            req.setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED);
            req.setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, name);
            DownloadManager dm = (DownloadManager) getSystemService(Context.DOWNLOAD_SERVICE);
            dm.enqueue(req);
            Toast.makeText(this, "Downloading " + name + " to Downloads", Toast.LENGTH_LONG).show();
        } catch (Exception e) {
            openExternally(Uri.parse(url));   // fall back to the phone's browser
        }
    }

    private void openExternally(Uri uri) {
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, uri));
        } catch (ActivityNotFoundException e) {
            Toast.makeText(this, "No browser found", Toast.LENGTH_SHORT).show();
        }
    }

    // ------------------------------------------------------------------ lifecycle
    @Override
    public void onBackPressed() {
        if (webView != null && webView.canGoBack()) {
            webView.goBack();
        } else {
            super.onBackPressed();
        }
    }

    @Override
    protected void onSaveInstanceState(Bundle outState) {
        super.onSaveInstanceState(outState);
        if (webView != null) webView.saveState(outState);
    }

    @Override
    protected void onPause() {
        super.onPause();
        if (webView != null) webView.onPause();
        CookieManager.getInstance().flush();
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (webView != null) webView.onResume();
    }

    @Override
    protected void onDestroy() {
        if (webView != null) webView.destroy();
        super.onDestroy();
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }
}
