// メニューのフォルダのアイコン。形は FolderShapes.hpp
#include "FolderIcon.hpp"
#include "FolderShapes.hpp"

extern "C" unsigned char *FolderFilled; // CTRPF 0.7.4 Icons/FolderFilled.c（Icon::DrawFolder が描く画像）

namespace SW {
using CTRPluginFramework::Color;

const Color kFolderDefault(0x4778FFFF);

static int sShape = 0;
int FolderShapeCount() { return sizeof kFolderShapes / sizeof *kFolderShapes; }
const char *FolderShapeName(int i) { return kFolderShapes[i].name; }
int FolderShapeDot(int i, int x, int y) {
    const char c = kFolderShapes[i].dots[y * 15 + x];
    return (c <= '9' ? c - '0' : c - 'a' + 10) * 17;
}
int FolderShapeNow() { return sShape; }
void SetFolderShape(int i) { sShape = i >= 0 && i < FolderShapeCount() ? i : 0; }

void SetFolderColor(const Color &color) {
    static unsigned char icon[900];     // A, B, G, R。列ごとに下から上
    unsigned char *p = icon;
    for (int x = 0; x < 15; x++)
        for (int y = 14; y >= 0; y--) {
            *p++ = FolderShapeDot(sShape, x, y);
            *p++ = color.b;
            *p++ = color.g;
            *p++ = color.r;
        }
    FolderFilled = icon;
}
} // namespace SW
