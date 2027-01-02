// 絵のマークの面（日本語キーボードの SELECT）。中身は本体が用意する
#pragma once
#include <string>
#include "types.h"

namespace CTRPluginFramework
{
    class JpMarks
    {
    public:
        virtual ~JpMarks() {}
        virtual int Groups(void) const = 0;
        virtual const char *Name(int group) const = 0;
        virtual const char *Note(int group) const = 0;              // 上画面に出す説明
        virtual bool Loaded(int group) const = 0;
        virtual void Load(int group, u32 keep) = 0;                 // 時間がかかる。だめなら 0 個のまま。メモリが足りない時は、keep に無い種類を捨ててよい
        virtual int Count(int group) const = 0;                     // 1000 まで
        virtual const std::string &Tag(int group, int i) const = 0; // 絵の代わりに入る文字（例 [btn_a]）
        virtual const u16 *Picture(int group, int i, int &w, int &h) const = 0;   // RGB565
        virtual int Kin(int group, int i) const = 0;                // 後ろの数字だけ違う仲間の、最初の番号。仲間が無ければ i
        virtual int Bytes(const std::string &letter) const = 0;     // ゲームの文字にした時の長さ
        int  max{0};                                                // 入れられるバイト数
        bool first{false};                                          // マークの面から始める
    };
    extern JpMarks *JpMarkSet;      // 文字入力を開いている間だけ設定する。無ければマークの面は出ない
}
