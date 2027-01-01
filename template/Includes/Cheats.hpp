#pragma once
// ゲームの項目で使う物。中身は GameItems.cpp
#include <CTRPluginFramework.hpp>
#include <string>
#include <vector>
#include "MenuStyle.hpp"

namespace SW {
using CTRPluginFramework::MenuEntry;
bool IsSupportedBuild(void);                                    // 作った時と同じ版か。違えば何もしない（menu.json の build_check。空なら調べない）
void SetEntrySuffix(MenuEntry *entry, const std::string &suffix); // 名前の後ろに今の設定値
std::string Cyan(const std::string &t);
inline u32 Arg(const MenuEntry *entry) { return reinterpret_cast<u32>(entry->GetArg()); }   // menu.json の "arg"
struct PatchWord { u32 addr, orig, now; bool keep = false; };   // keep = 空き場所に足した処理。OFF でも残す
struct Patch { std::vector<PatchWord> words; bool on = false; };
struct Choice { const char *name; u32 id; };
struct Value {
    u32 addr; std::vector<u32> at; int size; bool real; double min, max, v;
    std::vector<Choice> list;        // 数字の代わりに、名前の一覧から選ぶ（検索つき）
    const char *table = nullptr;     // 一覧が長い時: data/ の csv（番号16進,分類,名前,印,…。よみなど残りの列も検索に使う）
    u32 key = 0;
    std::string label;               // 選んだ名前
};
MenuEntry *MakePatch(const std::string &name, Patch &patch, const std::string &note);
MenuEntry *MakeValue(const std::string &name, Value &value, const std::string &note);
}
