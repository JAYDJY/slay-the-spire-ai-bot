package resizablewindow;

import com.badlogic.gdx.backends.lwjgl.LwjglApplicationConfiguration;
import com.badlogic.gdx.backends.lwjgl.LwjglGraphics;
import com.badlogic.gdx.graphics.Color;
import com.badlogic.gdx.graphics.g2d.BitmapFont;
import com.badlogic.gdx.graphics.g2d.SpriteBatch;
import com.evacipated.cardcrawl.modthespire.lib.ByRef;
import com.evacipated.cardcrawl.modthespire.lib.SpireInitializer;
import com.evacipated.cardcrawl.modthespire.lib.SpirePatch;
import com.evacipated.cardcrawl.modthespire.lib.SpirePostfixPatch;
import com.evacipated.cardcrawl.modthespire.lib.SpirePrefixPatch;
import com.megacrit.cardcrawl.core.Settings;
import com.megacrit.cardcrawl.desktop.DesktopLauncher;
import com.megacrit.cardcrawl.helpers.FontHelper;
import com.megacrit.cardcrawl.helpers.Hitbox;
import com.megacrit.cardcrawl.helpers.ImageMaster;
import com.megacrit.cardcrawl.helpers.input.InputHelper;
import com.megacrit.cardcrawl.ui.panels.TopPanel;
import com.megacrit.cardcrawl.unlock.UnlockTracker;

@SpireInitializer
public class ResizableWindowPatch {
    public static final float[] SPEEDS = {0.5f, 1.0f, 2.0f, 3.0f, 4.0f, 5.0f, 6.0f, 7.0f, 8.0f};
    public static int speedIdx = 1;
    public static float SPEED = 1.0f;

    private static float baseXFast, baseFaster, baseFast, baseMed, baseLong, baseXLong;
    private static boolean baseSaved = false;
    private static Hitbox speedHb = null;

    public static void initialize() {
        saveBaseDurations();
        hideModTheSpireConsole();
        String s = System.getProperty("sts.speed");
        if (s != null) {
            try {
                float target = Float.parseFloat(s);
                int best = 1;
                float bestDiff = 999f;
                for (int i = 0; i < SPEEDS.length; i++) {
                    float d = Math.abs(SPEEDS[i] - target);
                    if (d < bestDiff) {
                        bestDiff = d;
                        best = i;
                    }
                }
                setSpeedIndex(best);
            } catch (Exception ignored) {
            }
        }
    }

    private static void hideModTheSpireConsole() {
        Runnable hideTask = new Runnable() {
            @Override
            public void run() {
                try {
                    for (java.awt.Frame f : java.awt.Frame.getFrames()) {
                        String t = f.getTitle();
                        if (t != null && t.startsWith("ModTheSpire")) {
                            f.setVisible(false);
                        }
                    }
                } catch (Exception ignored) {
                }
            }
        };
        try {
            javax.swing.SwingUtilities.invokeLater(hideTask);
            new java.util.Timer(true).schedule(new java.util.TimerTask() {
                @Override
                public void run() {
                    javax.swing.SwingUtilities.invokeLater(hideTask);
                }
            }, 1500);
        } catch (Exception ignored) {
        }
    }

    private static void saveBaseDurations() {
        if (baseSaved) return;
        baseXFast = Settings.ACTION_DUR_XFAST;
        baseFaster = Settings.ACTION_DUR_FASTER;
        baseFast = Settings.ACTION_DUR_FAST;
        baseMed = Settings.ACTION_DUR_MED;
        baseLong = Settings.ACTION_DUR_LONG;
        baseXLong = Settings.ACTION_DUR_XLONG;
        baseSaved = true;
    }

    public static void setSpeedIndex(int idx) {
        saveBaseDurations();
        speedIdx = ((idx % SPEEDS.length) + SPEEDS.length) % SPEEDS.length;
        SPEED = SPEEDS[speedIdx];
        Settings.ACTION_DUR_XFAST = baseXFast / SPEED;
        Settings.ACTION_DUR_FASTER = baseFaster / SPEED;
        Settings.ACTION_DUR_FAST = baseFast / SPEED;
        Settings.ACTION_DUR_MED = baseMed / SPEED;
        Settings.ACTION_DUR_LONG = baseLong / SPEED;
        Settings.ACTION_DUR_XLONG = baseXLong / SPEED;
    }

    private static String label() {
        return (SPEED == (int) SPEED) ? ("x" + (int) SPEED) : ("x" + SPEED);
    }

    // --- Unlock Everything (all 4 characters, cards, relics) ---
    @SpirePatch(clz = UnlockTracker.class, method = "isCharacterLocked", paramtypez = {String.class})
    public static class UnlockCharsPatch {
        @SpirePostfixPatch
        public static boolean Postfix(boolean __result) { return false; }
    }

    @SpirePatch(clz = UnlockTracker.class, method = "isCardLocked", paramtypez = {String.class})
    public static class UnlockCardsPatch {
        @SpirePostfixPatch
        public static boolean Postfix(boolean __result) { return false; }
    }

    @SpirePatch(clz = UnlockTracker.class, method = "isRelicLocked", paramtypez = {String.class})
    public static class UnlockRelicsPatch {
        @SpirePostfixPatch
        public static boolean Postfix(boolean __result) { return false; }
    }

    @SpirePatch(clz = DesktopLauncher.class, method = "loadSettings", paramtypez = {LwjglApplicationConfiguration.class})
    public static class LoadSettingsPatch {
        @SpirePostfixPatch
        public static void Postfix(LwjglApplicationConfiguration config) {
            String fps = System.getProperty("sts.fps");
            if (fps != null) {
                int f = Integer.parseInt(fps);
                config.foregroundFPS = f;
                config.backgroundFPS = f;
                config.vSyncEnabled = false;
            }
        }
    }

    @SpirePatch(clz = LwjglGraphics.class, method = "getDeltaTime")
    public static class DeltaTimeSpeedPatch {
        @SpirePostfixPatch
        public static float Postfix(float __result) {
            if (Math.abs(SPEED - 1.0f) <= 0.01f) {
                return __result;
            }
            return Math.min(0.08f, __result * SPEED);
        }
    }

    @SpirePatch(clz = BitmapFont.BitmapFontData.class, method = "setScale", paramtypez = {float.class, float.class})
    public static class SafeFontScalePatch {
        @SpirePrefixPatch
        public static void Prefix(BitmapFont.BitmapFontData __instance, @ByRef float[] scaleX, @ByRef float[] scaleY) {
            if (Math.abs(scaleX[0]) < 0.001f) scaleX[0] = 0.001f;
            if (Math.abs(scaleY[0]) < 0.001f) scaleY[0] = 0.001f;
        }
    }

    @SpirePatch(clz = TopPanel.class, method = "update")
    public static class TopPanelUpdatePatch {
        @SpirePostfixPatch
        public static void Postfix(TopPanel __instance) {
            float w = 88f * Settings.scale;
            float h = 42f * Settings.scale;
            float x = Settings.WIDTH * 0.66f;
            float y = Settings.HEIGHT - 54f * Settings.scale;
            if (speedHb == null) {
                speedHb = new Hitbox(x, y, w, h);
            } else {
                speedHb.resize(w, h);
                speedHb.move(x + w / 2f, y + h / 2f);
            }
            speedHb.update();
            if (speedHb.hovered) {
                if (InputHelper.justClickedLeft) {
                    InputHelper.justClickedLeft = false;
                    setSpeedIndex(speedIdx + 1);
                } else if (InputHelper.justClickedRight) {
                    InputHelper.justClickedRight = false;
                    setSpeedIndex(speedIdx - 1);
                }
            }
        }
    }

    @SpirePatch(clz = TopPanel.class, method = "render", paramtypez = {SpriteBatch.class})
    public static class TopPanelRenderPatch {
        @SpirePostfixPatch
        public static void Postfix(TopPanel __instance, SpriteBatch sb) {
            if (speedHb == null) return;
            sb.setColor(speedHb.hovered ? new Color(0.25f, 0.25f, 0.35f, 0.92f) : new Color(0.10f, 0.12f, 0.16f, 0.85f));
            sb.draw(ImageMaster.WHITE_SQUARE_IMG, speedHb.x, speedHb.y, speedHb.width, speedHb.height);
            sb.setColor(Color.WHITE);
            Color txtColor = (SPEED > 1.0f) ? Settings.GOLD_COLOR : (SPEED < 1.0f ? Color.CYAN : Settings.CREAM_COLOR);
            FontHelper.renderFontCentered(sb, FontHelper.topPanelInfoFont, label(), speedHb.cX, speedHb.cY, txtColor);
            speedHb.render(sb);
        }
    }
}
