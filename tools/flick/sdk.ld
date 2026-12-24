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
/* watch.c */
buttons_down = 0x071b75c8;  scan_input = 0x070e1864;     touch_pos = 0x070de600;
closing = 0x070a996c;       pause_game = 0x070ad134;     resume_game = 0x070ac794;
pauses = 0x071b4ac0;        use_screen = 0x070cc400;     end_frame = 0x070cc7d8;
menu_open = 0x070e1b6c;     menu_keeps_top = 0x070e1b64; restore_screens = 0x070ab508;
restore_screen = 0x070ab2b8; bottom_screen = 0x071b4838;
number_make = 0x070e29a8;   number_ask = 0x070e332c;     number_free = 0x070e2e10;
list_choose = 0x070e2e80;   readable = 0x070ac8dc;
hex_editor = 0x070dd70c;
wp_slots = 0x071b4af0;      wp_set = 0x070aefdc;         wp_clear = 0x070af110;
wp_set_format = 0x070aed9c; wp_set_stop = 0x0702547c;    wp_menu = 0x07062468;
bp_list = 0x071ac3fc;       bp_table = 0x071ac428;       bp_menu = 0x070194c0;
window_draw = 0x070c6e20;   window_titled = 0x070c6e84;  window_touch = 0x070c6f74;
window_closed = 0x070c6f8c; window_top = 0x071b627c;     window_bottom = 0x071b62a4;
draw_small = 0x070caad8;    col_field = 0x0719a8dc;      col_disabled = 0x0719a910;
col_field_border = 0x0719a8ec; col_tab = 0x0719a8e4;     col_silver = 0x0719a914;
col_on = 0x0719a8d4;        col_red = 0x0719a92c;        col_menu_text = 0x071b74c8;
wp_info = 0x070ae96c;       color_code = 0x07003084;
/* bp.c */
write32 = 0x070df1d4;       movable = 0x0701733c;        clear_icache = 0x07087bf0;
get_process_info = 0x0714ff84; bp_hit = 0x07017a70;      bp_used = 0x071ac408;
bp_stubs = 0x071af000;
