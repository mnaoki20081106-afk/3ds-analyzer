// 命令の書き換えと、値の固定。元の命令が違えば何もしない
#include "Cheats.hpp"
#include <cstring>
#include "Plugin.hpp"
#include "JaraSearch.hpp"   // 検索つきの一覧
#include "JaraTables.hpp"   // csv の表

namespace SW {
using namespace CTRPluginFramework;

bool IsSupportedBuild(void) {
    static int ok = -1;
    u32 v = 0;
    if (ok < 0) ok = PLUGIN_CHECK_ADDR == 0 || (Process::Read32(PLUGIN_CHECK_ADDR, v) && v == PLUGIN_CHECK_CODE);
    return ok == 1;
}

std::string Cyan(const std::string &t) { return (Color(0x66, 0xD9, 0xFF) << t) + "\x18"; }

void SetEntrySuffix(MenuEntry *entry, const std::string &suffix) {
    std::string n = entry->Name();
    const size_t p = n.rfind(" (");
    if (p != std::string::npos) n.erase(p);
    if (!suffix.empty()) n += " (" + (suffix.find(0x1B) == std::string::npos ? Cyan(suffix) : suffix) + ")";   // （）の中は必ず水色
    entry->Name() = n;
}

static void PatchTick(MenuEntry *entry) {
    Patch &p = *static_cast<Patch *>(entry->GetArg());
    if (!IsSupportedBuild() || entry->IsActivated() == p.on) return;
    if (!p.on)
        for (const PatchWord &w : p.words) {          // 全部が元のままの時だけ
            u32 v = 0;
            if (!Process::Read32(w.addr, v) || (v != w.orig && !(w.keep && v == w.now))) {
                OSD::Notify("Different code here. Turned off", Color::Red);
                entry->Disable();
                return;
            }
        }
    p.on = !p.on;
    for (const PatchWord &w : p.words)                // 足した処理が先、そこへ飛ぶ命令が後（menu.json から作る時にこの順にしてある）
        if (p.on || !w.keep) Process::Patch(w.addr, p.on ? w.now : w.orig);
}

MenuEntry *MakePatch(const std::string &name, Patch &patch, const std::string &note) {
    MenuEntry *e = new MenuEntry(name, PatchTick, note);
    e->SetArg(&patch);
    return e;
}

// 入れた数字は Values.bin に残す（CTRPF が残すのは ON とホットキーだけ）。項目は名前と番地で見分ける
struct Saved { u32 key, zero; double v; char label[48]; };
static std::vector<Saved> sSaved;
static constexpr const char *kFile = "Values.bin";

static void LoadValue(Value &v, const std::string &name) {
    static bool read = false;
    if (!read) {
        read = true;
        File f;
        if (File::Open(f, kFile, File::READ) == 0) {
            const u32 n = static_cast<u32>(f.GetSize() / sizeof(Saved));
            if (n > 0 && n < 1000) {
                sSaved.resize(n);
                if (f.Read(sSaved.data(), n * sizeof(Saved)) != 0) sSaved.clear();
            }
            f.Close();
        }
    }
    u32 h = 2166136261u ^ v.addr;
    for (char c : name) h = (h ^ static_cast<u8>(c)) * 16777619u;
    v.key = h;
    for (const Saved &s : sSaved)
        if (s.key == h && s.v >= v.min && s.v <= v.max) { v.v = s.v; v.label = std::string(s.label, strnlen(s.label, sizeof s.label)); }
}

static void SaveValue(const Value &v) {
    Saved now = {v.key, 0, v.v, {}};
    size_t n = v.label.size();
    if (n > sizeof now.label)                         // 長い名前は文字の切れ目で切る
        for (n = sizeof now.label; n > 0 && (v.label[n] & 0xC0) == 0x80;) --n;
    std::memcpy(now.label, v.label.data(), n);
    bool found = false;
    for (Saved &s : sSaved)
        if (s.key == v.key) { s = now; found = true; }
    if (!found) sSaved.push_back(now);
    File f;
    bool ok = false;
    if (File::Open(f, kFile, File::RWC | File::TRUNCATE) == 0) {
        ok = f.Write(sSaved.data(), sSaved.size() * sizeof(Saved)) == 0;
        f.Flush();
        f.Close();
    }
    if (!ok) MessageBox("エラー", "設定を保存できませんでした。")();
}

static std::string Number(const Value &v, double n) {
    return v.real ? Utils::Format("%.2f", n) : Utils::Format("%lu", static_cast<unsigned long>(n));
}
static std::string Show(const Value &v) { return Cyan(v.label.empty() ? Number(v, v.v) : v.label); }

static void ValueTick(MenuEntry *entry) {
    const Value &v = *static_cast<Value *>(entry->GetArg());
    if (!entry->IsActivated() || !IsSupportedBuild()) return;
    u32 a = v.addr;
    for (u32 off : v.at)                              // ポインタの道
        if (!Process::Read32(a, a) || a == 0) return;
        else a += off;
    if (!Process::CheckAddress(a)) return;
    if (v.real) Process::WriteFloat(a, static_cast<float>(v.v));
    else if (v.size == 1) Process::Write8(a, static_cast<u8>(v.v));
    else if (v.size == 2) Process::Write16(a, static_cast<u16>(v.v));
    else Process::Write32(a, static_cast<u32>(v.v));
}

static void ValueMenu(MenuEntry *entry) {
    Value &v = *static_cast<Value *>(entry->GetArg());
    if (!v.list.empty() || v.table) {
        int i;
        if (v.table) {
            sw::Table t;
            if (!t.Load(v.table)) { MessageBox("エラー", std::string(v.table) + " がありません。\n「3gxを更新」で取得してください")(); return; }
            const auto &all = t.All();
            i = sw::PickWithSearch(entry->Name(), all.size(), [&](size_t k) { return std::string(all[k].name); },
                                   [&](size_t k) {
                                       std::string s = std::string(all[k].category) + " " + sw::Hex8(all[k].id);
                                       for (const sw::Str &x : all[k].extra) s += " " + std::string(x);
                                       return s;
                                   });
            if (i < 0) return;
            v.v = all[i].id;
            v.label = std::string(all[i].name);
        } else {
            i = sw::PickWithSearch(entry->Name(), v.list.size(), [&](size_t k) { return std::string(v.list[k].name); },
                                   [&](size_t k) { return sw::Hex8(v.list[k].id); });
            if (i < 0) return;
            v.v = v.list[i].id;
            v.label = v.list[i].name;
        }
        SetEntrySuffix(entry, Show(v));
        SetGearConfigured(entry);
        SaveValue(v);
        return;
    }
    Keyboard kb(Number(v, v.min) + "〜" + Number(v, v.max));
    double d = v.v;
    if (v.real) {
        float f = static_cast<float>(v.v);
        if (kb.Open(f, f) < 0) return;
        d = f;
    } else {
        u32 n = static_cast<u32>(v.v);
        kb.IsHexadecimal(false);
        if (kb.Open(n, n) < 0) return;
        d = n;
    }
    v.v = d < v.min ? v.min : d > v.max ? v.max : d;
    SetEntrySuffix(entry, Show(v));
    SetGearConfigured(entry);
    SaveValue(v);
}

MenuEntry *MakeValue(const std::string &name, Value &value, const std::string &note) {
    MenuEntry *e = AsGearCheck(new MenuEntry(name, ValueTick, ValueMenu, note));
    e->SetArg(&value);
    for (const Choice &c : value.list)
        if (c.id == static_cast<u32>(value.v)) value.label = c.name;
    LoadValue(value, name);
    SetEntrySuffix(e, value.table && value.label.empty() ? Cyan("設定必要") : Show(value));
    return e;
}
} // namespace SW
