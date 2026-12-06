package com.geomarket.ai;

import android.animation.ObjectAnimator;
import android.animation.ValueAnimator;
import android.app.Activity;
import android.app.DownloadManager;
import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Bundle;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.text.InputType;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.inputmethod.EditorInfo;
import android.webkit.CookieManager;
import android.webkit.URLUtil;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

/**
 * GeoMarket AI for Android.
 *
 * A modern native shell around the GeoMarket AI web app (Streamlit):
 *  - branded loading screen (with a "waking up the server" hint for Streamlit Cloud)
 *  - one-time setup screen for the app link (or build it in via app-config.properties)
 *  - offline screen with retry, PDF/CSV downloads to the Downloads folder, back navigation
 */
public class MainActivity extends Activity {

    private static final String PREFS = "geomarket";
    private static final String KEY_URL = "app_url";

    private static final int NAVY = Color.parseColor("#0B1F3A");
    private static final int NAVY_2 = Color.parseColor("#183B66");
    private static final int TEAL = Color.parseColor("#0FA3B1");
    private static final int TEAL_DARK = Color.parseColor("#0B7C87");
    private static final int SLATE = Color.parseColor("#64748B");
    private static final int TEXT = Color.parseColor("#0F172A");
    private static final int BORDER = Color.parseColor("#E2E8F0");

    private final Handler handler = new Handler(Looper.getMainLooper());
    private WebView webView;
    private ProgressBar topProgress;
    private View loadingOverlay;
    private TextView loadingHint;
    private String appUrl;
    private boolean firstLoadDone = false;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        appUrl = savedUrl();
        if (appUrl.isEmpty()) showSetup(false);
        else showWeb(savedInstanceState);
    }

    // =====================================================================
    // Link storage
    // =====================================================================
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

    // =====================================================================
    // Small UI helpers (no external libraries needed)
    // =====================================================================
    private int dp(float v) {
        return Math.round(TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v,
                getResources().getDisplayMetrics()));
    }

    private GradientDrawable rounded(int color, float radiusDp) {
        GradientDrawable d = new GradientDrawable();
        d.setColor(color);
        d.setCornerRadius(dp(radiusDp));
        return d;
    }

    private GradientDrawable heroGradient() {
        GradientDrawable g = new GradientDrawable(GradientDrawable.Orientation.TL_BR,
                new int[]{NAVY, NAVY_2, Color.parseColor("#0E5A73")});
        return g;
    }

    private TextView text(String s, float sizeSp, int color, boolean bold) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextSize(TypedValue.COMPLEX_UNIT_SP, sizeSp);
        t.setTextColor(color);
        if (bold) t.setTypeface(Typeface.create("sans-serif-medium", Typeface.BOLD));
        t.setLineSpacing(0, 1.15f);
        return t;
    }

    private TextView pill(String s) {
        TextView t = text(s, 12, Color.parseColor("#E2E8F0"), true);
        t.setPadding(dp(12), dp(6), dp(12), dp(6));
        GradientDrawable bg = rounded(Color.argb(30, 255, 255, 255), 99);
        bg.setStroke(dp(1), Color.argb(60, 255, 255, 255));
        t.setBackground(bg);
        return t;
    }

    private TextView primaryButton(String s) {
        TextView b = text(s, 16, Color.WHITE, true);
        b.setGravity(Gravity.CENTER);
        b.setPadding(dp(16), dp(15), dp(16), dp(15));
        b.setBackground(rounded(TEAL, 14));
        b.setElevation(dp(2));
        b.setClickable(true);
        b.setFocusable(true);
        return b;
    }

    private ImageView logo(int sizeDp) {
        ImageView iv = new ImageView(this);
        iv.setImageResource(R.mipmap.ic_launcher_round);
        iv.setLayoutParams(new LinearLayout.LayoutParams(dp(sizeDp), dp(sizeDp)));
        iv.setElevation(dp(6));
        return iv;
    }

    // =====================================================================
    // Setup screen (shown once if no link is built in)
    // =====================================================================
    private void showSetup(boolean editing) {
        destroyWebView();

        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.setBackground(heroGradient());

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(24), dp(56), dp(24), dp(32));
        scroll.addView(root);

        root.addView(logo(72));

        TextView eyebrow = text("LOCATION INTELLIGENCE", 12, Color.parseColor("#5EEAD4"), true);
        eyebrow.setLetterSpacing(0.14f);
        eyebrow.setPadding(0, dp(22), 0, dp(6));
        root.addView(eyebrow);

        root.addView(text("GeoMarket AI", 34, Color.WHITE, true));

        TextView tag = text("Find where to open your business in Islamabad & Rawalpindi - competitors, "
                + "customer hotspots and an AI marketing plan in one app.", 16, Color.parseColor("#CBD5E1"), false);
        tag.setPadding(0, dp(8), 0, dp(16));
        root.addView(tag);

        LinearLayout pills = new LinearLayout(this);
        pills.setOrientation(LinearLayout.HORIZONTAL);
        String[] labels = {"12 areas", "8 business types", "PDF reports"};
        for (String l : labels) {
            TextView p = pill(l);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            lp.rightMargin = dp(8);
            pills.addView(p, lp);
        }
        root.addView(pills);

        // White card
        LinearLayout card = new LinearLayout(this);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setPadding(dp(20), dp(22), dp(20), dp(22));
        card.setBackground(rounded(Color.WHITE, 22));
        card.setElevation(dp(10));
        LinearLayout.LayoutParams cardLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        cardLp.topMargin = dp(32);
        root.addView(card, cardLp);

        card.addView(text(editing ? "Change app link" : "Connect your app", 20, TEXT, true));
        TextView help = text("Paste the link of your deployed GeoMarket AI web app. You only need to do this once.",
                14, SLATE, false);
        help.setPadding(0, dp(6), 0, dp(16));
        card.addView(help);

        TextView label = text("APP LINK", 11, SLATE, true);
        label.setLetterSpacing(0.1f);
        label.setPadding(0, 0, 0, dp(6));
        card.addView(label);

        final EditText input = new EditText(this);
        input.setHint("https://geomarket-ai.streamlit.app");
        input.setHintTextColor(Color.parseColor("#94A3B8"));
        input.setTextColor(TEXT);
        input.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
        input.setSingleLine(true);
        input.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        input.setImeOptions(EditorInfo.IME_ACTION_GO);
        input.setPadding(dp(14), dp(14), dp(14), dp(14));
        GradientDrawable field = rounded(Color.parseColor("#F8FAFC"), 12);
        field.setStroke(dp(1), BORDER);
        input.setBackground(field);
        input.setText(appUrl);
        card.addView(input, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT));

        final TextView error = text("", 13, Color.parseColor("#DC2626"), false);
        error.setPadding(0, dp(6), 0, 0);
        error.setVisibility(View.GONE);
        card.addView(error);

        TextView go = primaryButton("Open GeoMarket AI  →");
        LinearLayout.LayoutParams goLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        goLp.topMargin = dp(18);
        card.addView(go, goLp);

        final Runnable submit = new Runnable() {
            @Override
            public void run() {
                String url = input.getText().toString().trim();
                if (url.isEmpty()) {
                    error.setText("Please paste your app link.");
                    error.setVisibility(View.VISIBLE);
                    return;
                }
                if (!url.startsWith("http://") && !url.startsWith("https://")) url = "https://" + url;
                if (!URLUtil.isNetworkUrl(url) || !url.contains(".")) {
                    error.setText("That doesn't look like a valid link.");
                    error.setVisibility(View.VISIBLE);
                    return;
                }
                appUrl = url;
                saveUrl(url);
                showWeb(null);
            }
        };
        go.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) { submit.run(); }
        });
        input.setOnEditorActionListener(new TextView.OnEditorActionListener() {
            @Override
            public boolean onEditorAction(TextView v, int actionId, android.view.KeyEvent event) {
                submit.run();
                return true;
            }
        });

        TextView foot = text("Map data © OpenStreetMap contributors · Scores are illustrative, "
                + "verify locations in the field.", 12, Color.parseColor("#94A3B8"), false);
        foot.setGravity(Gravity.CENTER);
        foot.setPadding(dp(8), dp(28), dp(8), 0);
        root.addView(foot);

        setContentView(scroll);
        fadeIn(card);
    }

    // =====================================================================
    // Web screen
    // =====================================================================
    private void showWeb(Bundle state) {
        firstLoadDone = false;
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(Color.parseColor("#F5F7FA"));

        webView = new WebView(this);
        root.addView(webView, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT));

        topProgress = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        topProgress.setMax(100);
        topProgress.setProgressTintList(android.content.res.ColorStateList.valueOf(TEAL));
        topProgress.setProgressBackgroundTintList(android.content.res.ColorStateList.valueOf(Color.TRANSPARENT));
        root.addView(topProgress, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(3),
                Gravity.TOP));

        loadingOverlay = buildLoadingOverlay();
        root.addView(loadingOverlay, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT));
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
            public void onProgressChanged(WebView view, int p) {
                topProgress.setProgress(p);
                topProgress.setVisibility(p >= 100 ? View.GONE : View.VISIBLE);
            }
        });
        webView.setDownloadListener(new android.webkit.DownloadListener() {
            @Override
            public void onDownloadStart(String url, String userAgent, String contentDisposition,
                                        String mimeType, long contentLength) {
                handleDownload(url, userAgent, contentDisposition, mimeType);
            }
        });

        // Streamlit Cloud apps sleep when unused; tell the user why the first load may be slow.
        handler.postDelayed(new Runnable() {
            @Override
            public void run() {
                if (loadingHint != null && !firstLoadDone) {
                    loadingHint.setText("Waking up the server - this can take up to a minute the first time…");
                }
            }
        }, 7000);

        if (state != null && webView.restoreState(state) != null) {
            hideLoading();
            return;
        }
        webView.loadUrl(appUrl);
    }

    private View buildLoadingOverlay() {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setGravity(Gravity.CENTER);
        box.setBackground(heroGradient());
        box.setPadding(dp(32), dp(32), dp(32), dp(32));
        box.setClickable(true);

        ImageView lg = logo(88);
        box.addView(lg);
        ObjectAnimator pulse = ObjectAnimator.ofFloat(lg, "alpha", 1f, 0.55f);
        pulse.setDuration(900);
        pulse.setRepeatMode(ValueAnimator.REVERSE);
        pulse.setRepeatCount(ValueAnimator.INFINITE);
        pulse.start();

        TextView title = text("GeoMarket AI", 28, Color.WHITE, true);
        title.setGravity(Gravity.CENTER);
        title.setPadding(0, dp(22), 0, dp(4));
        box.addView(title);

        TextView sub = text("Islamabad · Rawalpindi", 14, Color.parseColor("#94A3B8"), false);
        sub.setGravity(Gravity.CENTER);
        box.addView(sub);

        ProgressBar spinner = new ProgressBar(this);
        spinner.setIndeterminateTintList(android.content.res.ColorStateList.valueOf(TEAL));
        LinearLayout.LayoutParams sp = new LinearLayout.LayoutParams(dp(36), dp(36));
        sp.topMargin = dp(34);
        box.addView(spinner, sp);

        loadingHint = text("Loading market data…", 14, Color.parseColor("#CBD5E1"), false);
        loadingHint.setGravity(Gravity.CENTER);
        loadingHint.setPadding(0, dp(14), 0, 0);
        box.addView(loadingHint);
        return box;
    }

    private void hideLoading() {
        firstLoadDone = true;
        if (loadingOverlay == null || loadingOverlay.getVisibility() != View.VISIBLE) return;
        loadingOverlay.animate().alpha(0f).setDuration(350).withEndAction(new Runnable() {
            @Override
            public void run() {
                if (loadingOverlay != null) loadingOverlay.setVisibility(View.GONE);
            }
        }).start();
    }

    private void fadeIn(View v) {
        v.setAlpha(0f);
        v.setTranslationY(dp(16));
        v.animate().alpha(1f).translationY(0).setDuration(450).start();
    }

    /** Keeps the app's own pages inside the app; opens other websites in the browser. */
    private class AppClient extends WebViewClient {
        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            Uri uri = request.getUrl();
            String scheme = uri.getScheme() == null ? "" : uri.getScheme();
            if ("geomarket".equals(scheme)) {          // buttons on our offline page
                if ("setup".equals(uri.getHost())) {
                    showSetup(true);
                } else {
                    view.loadUrl(appUrl);
                }
                return true;
            }
            if (isAppHost(uri.getHost())) return false;
            openExternally(uri);
            return true;
        }

        @Override
        public void onPageStarted(WebView view, String url, Bitmap favicon) {
            super.onPageStarted(view, url, favicon);
        }

        @Override
        public void onPageFinished(WebView view, String url) {
            super.onPageFinished(view, url);
            // Give Streamlit a moment to draw its first screen before revealing it.
            handler.postDelayed(new Runnable() {
                @Override
                public void run() { hideLoading(); }
            }, 1200);
        }

        @Override
        public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
            if (request.isForMainFrame()) {
                showOffline(view, String.valueOf(error.getDescription()));
                hideLoading();
            }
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
        String html = "<!doctype html><html><head><meta name='viewport' content='width=device-width,initial-scale=1'>"
                + "<style>*{box-sizing:border-box}body{margin:0;font-family:-apple-system,Roboto,sans-serif;"
                + "background:linear-gradient(135deg,#0B1F3A,#183B66 60%,#0E5A73);min-height:100vh;display:flex;"
                + "align-items:center;justify-content:center;padding:24px}"
                + ".card{background:#fff;border-radius:22px;padding:28px 22px;max-width:420px;width:100%;"
                + "box-shadow:0 20px 50px -20px rgba(0,0,0,.6)}"
                + ".icon{width:56px;height:56px;border-radius:16px;background:#FEF3C7;display:flex;align-items:center;"
                + "justify-content:center;font-size:28px;margin-bottom:14px}"
                + "h2{margin:0 0 6px;color:#0B1F3A;font-size:22px}p{color:#64748B;line-height:1.5;margin:0 0 6px}"
                + ".r{font-size:12px;color:#94A3B8;margin-top:8px}"
                + "a{display:block;text-align:center;padding:15px;margin-top:12px;border-radius:14px;"
                + "text-decoration:none;font-weight:600;font-size:16px}"
                + ".p{background:#0FA3B1;color:#fff}.s{background:#F1F5F9;color:#0B1F3A}</style></head><body>"
                + "<div class='card'><div class='icon'>📡</div>"
                + "<h2>Can't reach GeoMarket AI</h2>"
                + "<p>Check your internet connection. If the app has been asleep, it can take up to a minute to wake up.</p>"
                + "<p class='r'>" + android.text.Html.escapeHtml(reason) + "</p>"
                + "<a class='p' href='geomarket://retry'>Try again</a>"
                + "<a class='s' href='geomarket://setup'>Change app link</a></div></body></html>";
        view.loadDataWithBaseURL(null, html, "text/html", "UTF-8", null);
    }

    // =====================================================================
    // Downloads (PDF / CSV)
    // =====================================================================
    private void handleDownload(String url, String userAgent, String contentDisposition, String mimeType) {
        if (!URLUtil.isNetworkUrl(url)) {
            Toast.makeText(this, "Opening this download in your browser", Toast.LENGTH_LONG).show();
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
            Toast.makeText(this, "Saving " + name + " to Downloads", Toast.LENGTH_LONG).show();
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

    // =====================================================================
    // Lifecycle
    // =====================================================================
    private void destroyWebView() {
        if (webView != null) {
            final WebView old = webView;
            webView = null;
            handler.post(new Runnable() {
                @Override
                public void run() {
                    old.stopLoading();
                    old.destroy();
                }
            });
        }
        loadingOverlay = null;
        loadingHint = null;
    }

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
        handler.removeCallbacksAndMessages(null);
        if (webView != null) webView.destroy();
        super.onDestroy();
    }
}
