package app.bloodcraft;

import android.content.Context;
import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.content.pm.ApplicationInfo;
import android.content.res.Configuration;
import android.media.AudioAttributes;
import android.media.AudioFocusRequest;
import android.media.AudioManager;
import android.os.Bundle;
import android.util.DisplayMetrics;
import org.libsdl.app.SDLActivity;

/** The one screen of the app. Everything on it is drawn by the game. */
public class Play extends SDLActivity {
    @Override protected String[] getLibraries() { return new String[] {"SDL3", "main"}; }

    @Override protected void onCreate(Bundle was) {
        // A build made for trying things takes the game's options from whoever starts it:
        // adb shell am start -n app.bloodcraft.game/app.bloodcraft.Play -e options "--world attic --seed 7"
        if ((getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE) != 0) {
            Intent i = getIntent();
            String o = i == null ? null : i.getStringExtra("options");
            trial = o == null ? "" : o;
        }
        // Android makes a screen anew after a change no app can take part in, such as other colors for the whole phone. The game
        // was told to quit by then and has saved, and SDL ends the app at this point. So it is asked for once more.
        if (before) again(getApplicationContext());
        before = true;
        turn(getResources().getConfiguration());
        super.onCreate(was);
        ears = (AudioManager) getSystemService(Context.AUDIO_SERVICE);
        AudioAttributes game = new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_GAME).setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build();
        ask = new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN).setAudioAttributes(game).setOnAudioFocusChangeListener(how -> {
            // Something short, like a notice, only turns the game down, and Android does that by itself.
            if (how == AudioManager.AUDIOFOCUS_GAIN) quiet(false);
            else if (how == AudioManager.AUDIOFOCUS_LOSS || how == AudioManager.AUDIOFOCUS_LOSS_TRANSIENT) quiet(true);
        }).build();
    }

    private static boolean before;

    /** What such a build was started with, and null in any other. The game asks for it. */
    private static String trial;
    private static String trial() { return trial; }

    // ---- the shape of the screen ----
    // A phone is held sideways. On a tablet or an unfolded phone any way round will do, and Android would not be told otherwise.
    // Asked for a sideways window, a large screen makes a small one with black beside it, and a window's own size then says
    // "phone". So the screen behind it is measured as well.
    private void turn(Configuration c) {
        DisplayMetrics m = new DisplayMetrics();
        getWindowManager().getDefaultDisplay().getRealMetrics(m);
        int whole = Math.min(m.widthPixels, m.heightPixels) * 160 / Math.max(m.densityDpi, 1);
        int how = Math.max(c.smallestScreenWidthDp, whole) >= 600 ? ActivityInfo.SCREEN_ORIENTATION_FULL_USER : ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE;
        if (getRequestedOrientation() != how) setRequestedOrientation(how);
    }
    @Override public void setOrientationBis(int w, int h, boolean resizable, String hint) { turn(getResources().getConfiguration()); }
    @Override public void onConfigurationChanged(Configuration c) { super.onConfigurationChanged(c); turn(c); }

    // ---- who has the speakers ----
    private AudioManager ears;
    private AudioFocusRequest ask;
    private static native void hush(boolean on);
    // The game says where hush is once it has started, which may be after this screen first shows.
    private static void quiet(boolean on) { try { hush(on); } catch (UnsatisfiedLinkError e) { /* nothing sounds yet */ } }

    @Override protected void onResume() {
        super.onResume();
        if (mBrokenLibraries) return;
        // Someone listening to music of their own keeps it, and hears the game along with it.
        if (!ears.isMusicActive()) ears.requestAudioFocus(ask);
        quiet(false);
    }
    @Override protected void onPause() {
        if (!mBrokenLibraries) ears.abandonAudioFocusRequest(ask);
        super.onPause();
    }

    /** Offers a text to the other apps, as a message or a note. The game calls it when somebody presses Share. */
    public static void share(String text) {
        Intent i = new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, text);
        getContext().startActivity(Intent.createChooser(i, null).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
    }

    /** Called by the game when the phone took back everything it draws with. The worlds are saved by then. */
    public static void anew() {
        again(getContext());
        Runtime.getRuntime().exit(0);
    }
    private static void again(Context c) {
        Intent i = c.getPackageManager().getLaunchIntentForPackage(c.getPackageName());
        if (i != null) c.startActivity(Intent.makeRestartActivityTask(i.getComponent()).putExtra("options", trial));
    }
}
