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
import android.system.Os;
import org.libsdl.app.SDLActivity;

/** The one screen of the app. Everything on it is drawn by the game. */
public class Play extends SDLActivity {
    @Override protected String[] getLibraries() { return new String[] {"SDL3", "main"}; }

    @Override protected void onCreate(Bundle was) {
        // A build made for trying things takes the game's options from whoever starts it:
        // adb shell am start -n app.bloodcraft.game/app.bloodcraft.Play -e options "--world attic --seed 7"
        if ((getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE) != 0) {
            try { Os.setenv("BLOODCRAFT_TRIAL", "1", true); } catch (android.system.ErrnoException e) { android.util.Log.w("bloodcraft", e); }
            Intent i = getIntent();
            String o = i == null ? null : i.getStringExtra("options");
            try { if (o != null) Os.setenv("BLOODCRAFT_OPTIONS", o, true); } catch (android.system.ErrnoException e) { android.util.Log.w("bloodcraft", e); }
        }
        super.onCreate(was);
        ears = (AudioManager) getSystemService(Context.AUDIO_SERVICE);
        AudioAttributes game = new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_GAME).setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build();
        ask = new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN).setAudioAttributes(game).setOnAudioFocusChangeListener(how -> {
            // Something short, like a notice, only turns the game down, and Android does that by itself.
            if (how == AudioManager.AUDIOFOCUS_GAIN) quiet(false);
            else if (how == AudioManager.AUDIOFOCUS_LOSS || how == AudioManager.AUDIOFOCUS_LOSS_TRANSIENT) quiet(true);
        }).build();
    }

    // ---- the shape of the screen ----
    // A phone is held sideways. On a tablet or an unfolded phone any way round will do, and Android would not be told otherwise.
    private void turn(Configuration c) {
        int how = c.smallestScreenWidthDp >= 600 ? ActivityInfo.SCREEN_ORIENTATION_FULL_USER : ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE;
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

    /** Called by the game when the phone took back everything it draws with. The worlds are saved by then. */
    public static void anew() {
        Context c = getContext();
        Intent i = c.getPackageManager().getLaunchIntentForPackage(c.getPackageName());
        if (i != null) c.startActivity(Intent.makeRestartActivityTask(i.getComponent()));
        Runtime.getRuntime().exit(0);
    }
}
