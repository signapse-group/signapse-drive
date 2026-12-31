package com.signapse.mock.maps;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.view.Gravity;
import android.widget.TextView;
import java.io.File;
import java.nio.file.Files;
import org.json.JSONObject;

/** Docker fixture. A request and a change in navigation state are separate facts. */
public final class MainActivity extends Activity {
    private JSONObject state;
    private TextView panel;
    private File file;

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        panel = new TextView(this);
        panel.setGravity(Gravity.CENTER);
        panel.setTextSize(24);
        setContentView(panel);
        file = new File(getFilesDir(), "state.json");
        try {
            state = file.exists() ? new JSONObject(new String(Files.readAllBytes(file.toPath()), "UTF-8")) : initial("ok");
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
        if (saved == null) handle(getIntent());
        else render();
    }

    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        handle(intent);
    }

    private JSONObject initial(String mode) throws Exception {
        return new JSONObject().put("mode", mode == null ? "ok" : mode).put("count", 0)
                .put("state", "idle").put("destination", "").put("action", "").put("parameter", "");
    }

    private void handle(Intent intent) {
        try {
            if ("mock.RESET".equals(intent.getAction())) {
                state = initial(intent.getStringExtra("mode"));
            } else {
                String action = "INVALID", parameter = "";
                Uri data = intent.getData();
                if (Intent.ACTION_MAIN.equals(intent.getAction())) action = "OPEN";
                if (Intent.ACTION_VIEW.equals(intent.getAction()) && data != null) {
                    String raw = data.getEncodedSchemeSpecificPart();
                    if ("google.navigation".equals(data.getScheme()) && raw.startsWith("q=")) {
                        action = "NAVIGATE";
                        parameter = Uri.decode(raw.substring(2).split("&", 2)[0]);
                    } else if ("geo".equals(data.getScheme()) && raw.contains("?q=")) {
                        action = "SEARCH";
                        parameter = Uri.decode(raw.substring(raw.indexOf("?q=") + 3).split("&", 2)[0]);
                    }
                }
                state.put("count", state.getInt("count") + 1).put("action", action).put("parameter", parameter);
                if ("ok".equals(state.getString("mode"))) {
                    if (action.equals("OPEN")) state.put("state", "open").put("destination", "");
                    if (action.equals("SEARCH") && !parameter.trim().isEmpty())
                        state.put("state", "search").put("destination", "");
                    if (action.equals("NAVIGATE") && !parameter.trim().isEmpty())
                        state.put("state", "navigation").put("destination", parameter);
                }
            }
            File tmp = new File(getFilesDir(), "pending");
            Files.write(tmp.toPath(), state.toString().getBytes("UTF-8"));
            if (!tmp.renameTo(file)) throw new IllegalStateException("Cannot save mock state");
            render();
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    private void render() {
        panel.setText("Mock Maps  ·  " + state.optString("mode") + "\n\n"
                + state.optString("state") + "   " + state.optString("destination") + "\n\n"
                + "#" + state.optInt("count") + "   " + state.optString("action") + "   " + state.optString("parameter"));
    }
}
