@ Snack World: a boss called as a snack fights like the boss
@
@ build (old cave and counter): tools/re/ar.py asm NAME THIS 792B60 8B8E20 498D5C=EB054D0D:model:bl 498E54=EBFE49F9:setup:bl 4991D4=0A00001C:party 506964=E5D00004:slots 5047E0=E5D12004:seal 5048A8=E5900004:usable 5B78CC=E5D70004:dodge 5E016C=E5D20004:script 5B634C=E5D51004:wait 5B6AFC=E5D50004:cancel 4E6B0C=E5D40004:start 5B6DB8=E5940004:pause
@
@ Snacks play their motions from the shared action file, which has none of the boss
@ techniques. A boss snack gets its own action file and the player enemies use
@ (record+0x20 = 0) instead, plus the boss's first phase (AI preset, technique categories).
@ It stays on the player's side: only the listed AI tests see it as a boss.
@ A snack (record+4 = 01) without record+0x20 is such a boss.
@ extern get_boss 0x4655e4
@ extern make_model 0x5ec198
@ extern make_player 0x42b640
@ extern get_instance 0x6f0adc
@ extern get_config 0x6ec7d8
@ extern set_phase 0x4dac28
@ extern set_slots 0x5656a0
@ extern party_next 0x4991d8
@ extern party_skip 0x49924c
@ extern slots_next 0x506968
@ extern seal_next 0x5047e4
@ extern usable_next 0x5048ac
@ extern dodge_next 0x5b78d0
@ extern script_next 0x5e0170
@ extern wait_next 0x5b6350
@ extern cancel_next 0x5b6b00
@ extern start_next 0x4e6b10
@ extern pause_next 0x5b6dbc
.arm
.arch armv6k
.text

@ r0 = result, r1 = manager, r2 = description, r7 = character
model:
 push {r4,r5,r6,lr}
 mov r4,r0
 mov r5,r1
 mov r6,r2
 ldr r0,[r7,#0x28]
 bl get_boss
 cmp r0,#0
 beq 1f
 mov r0,#0
 mov r1,#1
 strb r0,[r6,#0x49]      @ load act_<character>
 strb r0,[r6,#0x52]
 strb r0,[r6,#0x58]
 strb r1,[r6,#0x4a]
 mov r0,r4
 mov r1,r5
 mov r2,r6
 bl make_model
 ldr r0,[r4]
 cmp r0,#0
 popne {r4,r5,r6,pc}
 mov r0,#0
 mov r1,#1
 strb r1,[r6,#0x49]      @ no file: as before
 strb r0,[r6,#0x4a]
1: mov r0,r4
 mov r1,r5
 mov r2,r6
 pop {r4,r5,r6,lr}
 b make_model

@ r0 = record, r1 = heap, r7 = character, r11 = battle
setup:
 push {r0,r1,r4,r5,r6,lr}
 mov r4,r0
 ldr r0,=0x7ea5c
 add r0,r0,r11
 add r1,r4,#0x10
 bl get_instance
 cmp r0,#0
 ldrne r0,[r0,#8]
 cmpne r0,#0
 bne 1f
 pop {r0,r1,r4,r5,r6,lr}
 b make_player
1: ldr r0,[r0]
 str r0,[r4,#0x640]      @ action file to play from
 ldr r5,[r4,#4]
 orr r0,r5,#0x10
 str r0,[r4,#4]          @ boss only while the phase is set
 mov r6,#0
 ldr r0,[r7,#0x28]
 bl get_boss
 cmp r0,#0
 beq 2f
 ldr r1,[r0,#4]
 ldr r0,=0x999fc
 ldr r0,[r0,r11]
 cmp r0,#0
 ldrne r0,[r0,#0x10]
 cmpne r0,#0
 beq 2f
 mov r2,#0
 bl get_config
 cmp r0,#0
 beq 2f
 ldrh r1,[r0,#8]
 cmp r1,#0
 ldrne r0,[r0,#4]
 cmpne r0,#0
 ldrbne r6,[r0,#0xa]
2: mov r0,r11
 ldrsh r1,[r4]
 mov r2,r6
 bl set_phase
 ldr r0,=0x908
 ldr r0,[r0,r4]
 cmp r0,#0
 bne 3f
 mov r0,r4               @ a boss without phases
 mov r1,r7
 bl set_slots
3: str r5,[r4,#4]
 pop {r0,r1,r4,r5,r6,pc}

@ r8 = object (0 = none), r7 = record: the rest needs record+0x20
party:
 cmp r8,#0
 ldrne r0,[r7,#0x20]
 cmpne r0,#0
 beq party_skip
 mov r0,r8
 b party_next

@ \to = the record's flags (+4), 0x10 (boss) for a boss snack
.macro flags to, rec, next, op=ldrb
 push {r12}
 ldr r12,[\rec,#0x20]
 cmp r12,#0
 ldrb r12,[\rec,#4]
 andeq r12,r12,#0xf3
 cmpeq r12,#1
 \op \to,[\rec,#4]
 moveq \to,#0x10
 pop {r12}
 b \next
.endm
slots:  flags r0,r0,slots_next
seal:   flags r2,r1,seal_next
usable: flags r0,r0,usable_next,ldr
dodge:  flags r0,r7,dodge_next
script: flags r0,r2,script_next
wait:   flags r1,r5,wait_next
cancel: flags r0,r5,cancel_next
start:  flags r0,r4,start_next
pause:  flags r0,r4,pause_next,ldr
