package jagex2.client.plugin;

import jagex2.client.Client;
import jagex2.client.plugin.event.SettingsMenuOpening;
import jagex2.graphics.PixFont;

import java.util.ArrayList;
import java.util.List;

/**
 * Vanilla-only stub for the browser build.
 *
 * The real PluginManager loads plugin jars with a URLClassLoader, posts events on a bus and draws
 * a Swing hub - none of which a page can do, and none of which the vanilla client needs. Every
 * hook here answers "nothing is running", which is exactly what the real one does when no plugin
 * is loaded, so the client takes its own path in every case.
 *
 * Plugins come back once vanilla runs in the browser; they will need a different mechanism than a
 * jar and a class loader.
 */
public class PluginManager {

    /** A row in the plugin panel. Nothing builds one here, but Client names the type. */
    public static final class PanelRow {
        public static final int KIND_PLUGIN = 0, KIND_CONFIG = 1, KIND_ACTION = 2, KIND_TEXT = 3;

        public final int kind;
        public final String label;
        public final String hint;
        public final boolean checked;
        public final boolean showCheckbox;

        public PanelRow(int kind, String label, String hint, boolean checked, boolean showCheckbox) {
            this.kind = kind;
            this.label = label;
            this.hint = hint;
            this.checked = checked;
            this.showCheckbox = showCheckbox;
        }

        public boolean isClickable() { return false; }
    }

    public PluginManager(Client client, PixFont small, PixFont normal, PixFont bold) { }

    public List<PanelRow> buildPanelRows() { return new ArrayList<PanelRow>(); }
    public void clickRow(PanelRow row) { }
    public boolean dragWantsClick(int x, int y) { return false; }
    public boolean wantsHoverTile() { return false; }
    public boolean isClickable(Object o) { return false; }

    public void onClientTick(int cycle) { }
    public void onGameTick() { }
    public void onChatMessage(String sender, String message, int type) { }
    public void onStatChanged(int skill, int level, int experience, int gained) { }
    public void onMenuBuilt(int size) { }
    // The loot tracker and the hiscores' Lookup (client API 14). No plugins here, so no rows on a
    // player's menu, nobody to tell about a click, and a loot line is hidden by Client itself.
    public List<String> playerMenuOptions() { return new ArrayList<String>(); }
    public void onPlayerMenuOption(String option, String playerName) { }
    public boolean onGameMessage(String text) { return false; }
    // Item prices / Chat notifications: a text component's words, and a chat line's colour (-1 = usual).
    public String componentText(int comId, String text) { return text; }
    public int chatLineColour(String sender, String message, int type) { return -1; }
    // Timers / Boss timers: graphics and animations on you, and an npc leaving the scene.
    public void onLocalGraphic(int id, int delay) { }
    public void onLocalAnimation(int id) { }
    public void onNpcDespawned(int npcId, String name, boolean dead, int sceneTileX, int sceneTileZ) { }
    // Attack Styles (client API 16): no plugin hides a component, so every one is drawn and clickable.
    public boolean isComponentHidden(int comId) { return false; }
    // Item identification, charges and tags (client API 16): nothing draws on an item or adds a row to its menu.
    public boolean hasItemOverlays() { return false; }
    public void renderItemSlot(int componentId, int slot, int itemId, int quantity, int x, int y,
        jagex2.graphics.Pix32 icon) { }
    public List<String[]> itemMenuOptions(int componentId, int slot, int itemId, int quantity) {
        return new ArrayList<String[]>();
    }
    public void onItemMenuOption(String option, String target, int componentId, int slot, int itemId,
        int quantity) { }
    public boolean onMenuOptionClicked(String option, int action, int paramA, int paramB, int paramC,
        jagex2.client.plugin.event.MenuOptionClicked.Target target) { return false; }
    public boolean onViewportClick(int x, int y) { return false; }
    public boolean onViewportScroll(int x, int y, int delta) { return false; }
    public boolean onKeyPressed(int key) { return false; }
    public void onOverlayDrag(int x, int y, int button, boolean alt, int width, int height) { }
    public void renderOverlays(int width, int height, int layer) { }

    public List<SettingsMenuOpening.Row> onSettingsMenuOpening(
        List<SettingsMenuOpening.Target> targets, boolean worldMenu, int room) {
        return new ArrayList<SettingsMenuOpening.Row>();
    }

    // Login (client API 15): nothing to tell on a login.
    public void onLoginAccepted(String username) { }
    // Key Remapping (client API 18): every key is the key pressed, and the chat line is the usual words and "*".
    public int remapKey(int code, int key, boolean pressed) { return key; }
    public String chatInputText(String typed) { return (typed == null ? "" : typed) + "*"; }
    // Friend Notes (client API 18): no rows on a friend's name, and no plugin ever asks the input box anything.
    public List<String> friendMenuOptions(String name, boolean ignoreList) { return new ArrayList<String>(); }
    public void onTextInput(String text) { }
    // Chat history, filter and colour (client API 18): every line shows as it arrived, in the game's own colours.
    public String filterChatMessage(String sender, String message, int type) { return message; }
    public String filterOverheadText(String sender, String message) { return message; }
    public int chatPartColour(int type, boolean examine, int part, String sender, int normal) { return normal; }
    public List<String> chatMenuOptions(int tab, int messageId, int type, String sender, String text) {
        return new ArrayList<String>();
    }
    public void onChatMenuOption(String option, int tab, int messageId, int type, String sender, String text) { }

    public void reload() { }
    public void shutdown() { }

    /** Nothing is ever being dragged, because there are no overlays to drag. */
    public boolean draggingOverlay() { return false; }
}
