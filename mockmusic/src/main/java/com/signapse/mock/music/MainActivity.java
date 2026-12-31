package com.signapse.mock.music;

import android.app.Activity;
import android.app.SearchManager;
import android.content.Intent;
import android.media.MediaMetadata;
import android.media.session.MediaSession;
import android.media.session.PlaybackState;
import android.net.Uri;
import android.os.Bundle;
import android.provider.MediaStore;
import android.view.Gravity;
import android.widget.TextView;
import java.io.File;
import java.nio.file.Files;
import org.json.JSONObject;

/** Silent, local test player. All callbacks and snapshots are serialized on the main looper. */
public final class MainActivity extends Activity {
    private MediaSession session;
    private TextView panel;
    private JSONObject state;
    private File file;

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        panel = new TextView(this);
        panel.setGravity(Gravity.CENTER);
        panel.setTextSize(24);
        setContentView(panel);
        file = new File(getFilesDir(), "state.json");
        try {
            state = file.exists() ? new JSONObject(new String(Files.readAllBytes(file.toPath()), "UTF-8"))
                    : initial("ok", false);
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
        session = new MediaSession(this, "MockMusic");
        session.setCallback(new MediaSession.Callback() {
            @Override public void onPlay() { request("PLAY", ""); }
            @Override public void onPause() { request("PAUSE", ""); }
            @Override public void onSkipToNext() { request("NEXT", ""); }
            @Override public void onSkipToPrevious() { request("PREVIOUS", ""); }
            @Override public void onPlayFromSearch(String query, Bundle extras) { request("PLAY", query); }
        });
        if (saved == null) handle(getIntent());
        else publish();
        session.setActive(true);
    }

    @Override protected void onDestroy() {
        session.release();
        super.onDestroy();
    }

    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        handle(intent);
    }

    private JSONObject initial(String mode, boolean playing) throws Exception {
        return new JSONObject().put("mode", mode == null ? "ok" : mode).put("count", 0)
                .put("state", playing ? "playing" : "paused").put("track", "1").put("title", "Track 1")
                .put("action", "").put("parameter", "");
    }

    private void handle(Intent intent) {
        String action = intent.getAction();
        String query = intent.getStringExtra(SearchManager.QUERY);
        if ("mock.RESET".equals(action)) {
            try {
                state = initial(intent.getStringExtra("mode"), intent.getBooleanExtra("playing", false));
            } catch (Exception e) {
                throw new IllegalStateException(e);
            }
            publish();
        } else if (Intent.ACTION_MAIN.equals(action)) request("OPEN", "");
        else if (Intent.ACTION_SEARCH.equals(action)) request("SEARCH", query);
        else if (MediaStore.INTENT_ACTION_MEDIA_PLAY_FROM_SEARCH.equals(action)) request("PLAY", query);
        else if (Intent.ACTION_VIEW.equals(action) && intent.getData() != null
                && intent.getData().toString().startsWith("spotify:search:"))
            request("SEARCH", Uri.decode(intent.getData().toString().substring("spotify:search:".length())));
        else request("INVALID", "");
    }

    private void request(String action, String parameter) {
        if (parameter == null) parameter = "";
        try {
            state.put("count", state.getInt("count") + 1).put("action", action).put("parameter", parameter);
            // Opening and searching never start playback. A failed command still counts.
            if ("ok".equals(state.getString("mode"))) {
                if (action.equals("PAUSE")) state.put("state", "paused");
                if (action.equals("PLAY")) {
                    state.put("state", "playing");
                    if (!parameter.isEmpty()) state.put("track", "query-" + parameter).put("title", parameter);
                }
                if (action.equals("NEXT") || action.equals("PREVIOUS")) {
                    int track = state.optInt("track", 1);
                    track = action.equals("NEXT") ? track % 3 + 1 : (track + 1) % 3 + 1;
                    state.put("track", String.valueOf(track)).put("title", "Track " + track);
                }
            }
            publish();
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    private void publish() {
        boolean playing = "playing".equals(state.optString("state"));
        session.setMetadata(new MediaMetadata.Builder()
                .putString(MediaMetadata.METADATA_KEY_MEDIA_ID, state.optString("track"))
                .putString(MediaMetadata.METADATA_KEY_TITLE, state.optString("title")).build());
        session.setPlaybackState(new PlaybackState.Builder()
                .setActions(PlaybackState.ACTION_PLAY | PlaybackState.ACTION_PAUSE | PlaybackState.ACTION_PLAY_FROM_SEARCH
                        | PlaybackState.ACTION_SKIP_TO_NEXT | PlaybackState.ACTION_SKIP_TO_PREVIOUS)
                .setState(playing ? PlaybackState.STATE_PLAYING : PlaybackState.STATE_PAUSED, 0, playing ? 1f : 0f)
                .build());
        try {
            File tmp = new File(getFilesDir(), "pending");
            Files.write(tmp.toPath(), state.toString().getBytes("UTF-8"));
            if (!tmp.renameTo(file)) throw new IllegalStateException("Cannot save mock state");
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
        panel.setText("Mock Music Player  ·  " + state.optString("mode") + "\n\n"
                + state.optString("state") + "   " + state.optString("title") + "\n\n"
                + "#" + state.optInt("count") + "   " + state.optString("action") + "   " + state.optString("parameter"));
    }
}
