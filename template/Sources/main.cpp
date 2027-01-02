// 共通の骨組み。ゲームの項目は menu.json に書く（ここは直さない）
#include <3ds.h>
#include <CTRPluginFramework.hpp>
#include "Cheats.hpp"
#include "CtrpfData.hpp"
#include "DebugTools.hpp"
#include "KeyboardSettings.hpp"
#include "ThemeColors.hpp"
#include "Plugin.hpp"
#include "Updater.hpp"

void AddGameMenu(CTRPluginFramework::PluginMenu &menu);   // Menu.cpp（menu.json から作る）
void PluginReady(CTRPluginFramework::PluginMenu &menu) __attribute__((weak));   // 起動した時の用意がある 3gx だけが書く

namespace CTRPluginFramework {
using namespace SW;
void PatchProcess(FwkSettings &) {}
// "v1.2.3" の数字を、メニューの右上に出す
static constexpr int VerPart(const char *v, int idx) {
    for (; *v; ++v) {
        if (*v < '0' || *v > '9') continue;
        int n = 0;
        for (; *v >= '0' && *v <= '9'; ++v) n = n * 10 + (*v - '0');
        if (idx-- == 0) return n;
        if (!*v) break;
    }
    return 0;
}

static void OnProcessEvent(Process::Event event) {
    if (event == Process::Event::EXIT) Updater::Shutdown();
}

static void InitMenu(PluginMenu &menu) {
    menu += CreateSearchField("チートを検索", "");
    AddGameMenu(menu);
    MenuFolder *debug = new MenuFolder("解析");
    *debug += new MenuEntry("アドレス監視", nullptr, dbg::AddressMonitorMenu);
    *debug += new MenuEntry("ブレークポイント管理", nullptr, dbg::BreakpointMenu);
    *debug += new MenuEntry("ウォッチポイント管理", nullptr, dbg::WatchpointMenu, "同時に2つまで");
    *debug += new MenuEntry("電卓", nullptr, dbg::CalculatorMenu);
    menu += debug;
    MenuFolder *settings = new MenuFolder("設定");
    if (PLUGIN_REPO[0]) *settings += new MenuEntry("3gxを更新", nullptr, Updater::Run, std::string("今のバージョン: ") + PLUGIN_VERSION);
    *settings += MakeKeyboardFolder();
    *settings += MakeThemeFolder();       // 必ず最後（CtrpfData の「並びの指紋」に入れていないため）
    menu += settings;
}

int main(void) {
    CtrpfData::InstallAbortGuard();
    LoadThemeColors();
    PluginMenu *menu = new PluginMenu(PLUGIN_NAME, VerPart(PLUGIN_VERSION, 0), VerPart(PLUGIN_VERSION, 1), VerPart(PLUGIN_VERSION, 2),
                                      std::string(PLUGIN_ABOUT) + "\nバージョン: " + PLUGIN_VERSION);
    menu->SynchronizeWithFrame(true);
    menu->OnNewFrame = [](Time) { ThemeTick(); };
    menu->ShowWelcomeMessage(false);
    if (!IsSupportedBuild()) OSD::Notify("Unsupported game version", Color::Red);
    InitMenu(*menu);
    if (PluginReady) PluginReady(*menu);
    dbg::AddressMonitorInit();
    dbg::WatchpointInit();
    dbg::BreakpointInit(*menu);
    CtrpfData::ForgetIfMenuChanged(*menu);
    Process::SetProcessEventCallback(OnProcessEvent);
    menu->Run();
    delete menu;
    return 0;
}
}
