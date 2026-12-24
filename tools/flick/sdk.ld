/* original functions and data of v2.7.0 used by flick.c */
ev_pop = 0x070ae164;        key_icon = 0x070944e4;       key_label = 0x07094658;
insert_text = 0x070953e0;   insert_plain = 0x07095348;   commit_kana = 0x0709125c;
text_changed = 0x070907d8;  move_cursor = 0x070912b4;    set_face = 0x0708f56c;
select_key = 0x0708f15c;    sound = 0x070e1904;          fill_rect = 0x070cb224;
draw_text = 0x070ca0d4;     text_width = 0x070c93a4;     ticks = 0x0714ff64;
icon_delete = 0x070c65f0;   icon_enter = 0x070c6788;     icon_shift = 0x070c6568;
variants_init = 0x0708f700; variants_begin = 0x071b46e0; variants_end = 0x071b46e4;
options_get = 0x07003fdc;   options_set = 0x07004000;    entry_name = 0x070e28f8;
str_move = 0x070608ec;      str_free = 0x07088d1c;       str_make = 0x07065704;
toast = 0x070e3e54;         new_ = 0x071514f8;           entry_make = 0x070e27e8;
folder_add_entry = 0x070e1d38; menu_append = 0x070b7570;
touch_down = 0x070de5d8;    buttons_held = 0x071b75c4;
col_bg = 0x071a82d4; col_border = 0x071a82d0; col_sel = 0x071a82cc;
col_white = 0x0719a930; col_black = 0x0719a934; col_text = 0x071b74f4;
col_mark = 0x071b7500; key_colors = 0x071b74ec; key_colors_pressed = 0x071b74f0;
http_make = 0x070a05b0;     http_header = 0x070a1238;    http_timeout = 0x0709f93c;
http_get = 0x070a0514;      http_status = 0x0709f954;    http_free = 0x0709fb1c;
online_flag = 0x070def60;   online = 0x070defc4;         title_id = 0x070df07c;
format = 0x070dcbf4;        progress = 0x070027cc;       box_make = 0x070e1bf4;
box_show = 0x070e1cb8;      box_free = 0x070e1c78;       file_make = 0x070dfce8;
file_free = 0x07003190;     file_open = 0x070e0250;      file_write = 0x070dfa20;
file_flush = 0x070dfc28;    file_close = 0x070e00f8;     file_exists = 0x070dfff0;
file_delete = 0x070dff34;   ar_path = 0x070a73f4;        ar_save = 0x070b59d4;
ar_unload = 0x070b5b70;     ar_backup = 0x070a8638;      ar_replace = 0x070a7860;
same_file = 0x070a6f14;
SECTIONS { . = 0x071bc920; .all : { *(.text*) *(.rodata*) *(.data*) *(.bss*) *(COMMON) . = ALIGN(4); } /DISCARD/ : { *(.ARM.*) *(.comment) *(.note*) } }
