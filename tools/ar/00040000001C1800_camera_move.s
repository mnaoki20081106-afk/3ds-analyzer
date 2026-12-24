@ Snack World: camera-relative move and moon jump. Hooks: player input, camera yaw store, the two camera input functions
.syntax unified
@ build: tools/ar/routine.py THIS 792200 8B8E04 6380F4=EB02EDB2:move:bl 650314=EDC68AC7:cam 6536D0=E92D41F0:camin1 656EF0=E92D4070:camin2 key:8000=8B8E08:2 key:4000=8B8E0C:2
.arm
.fpu vfpv2
.global _start
@ extern game_input 0x6f37c4
@ extern get_object 0x42268c
@ extern camera_next 0x650318
@ extern input1_next 0x6536d4
@ extern input2_next 0x656ef4
.equ FLAG, 0x008B8E00    @ frames to hold the camera
@ FLAG+8 / +12: ZR / ZL held, set by the code's own key check (the game only sees
@ these keys while its extra pad connection is up). Counted down here, so they expire.
@ FLAG+16: object whose ground snapping is switched off while it is moved up or down
_start:
move:
    push {r4-r8,lr}
    mov r5,r1              @ pad
    mov r6,r2              @ out: x,z,flags
    mov r7,r3              @ model
    ldr r8,[sp,#24]        @ camera axes (right, up, back)
    ldr ip,[sp,#28]
    push {r8,ip}
    bl game_input          @ original input
    add sp,sp,#8
    ldr r4,[r5,#0xbc]      @ held: 0 left 1 right 2 up 3 down 7 B 12 ZL 13 ZR
    tst r4,#0x80
    biceq r4,r4,#0xf
    ldr r2,=FLAG
    ldr r1,[r2,#8]
    subs r1,r1,#1
    strpl r1,[r2,#8]
    orrpl r4,r4,#0x2000
    ldr r1,[r2,#12]
    subs r1,r1,#1
    strpl r1,[r2,#12]
    orrpl r4,r4,#0x1000
    tst r4,#0xf
    tsteq r4,#0x3000
    ldreq r1,[r2,#16]
    cmpeq r1,#0
    beq out
    add r0,r7,#0xa20
    bl get_object          @ player object
    cmp r0,#0
    beq gone
    ldr r1,[r0,#4]
    cmp r1,#0
    beq gone
    ldrb r1,[r0,#0x135]
    cmp r1,#0
    bne out
    ldr r3,=FLAG
    ldr r2,[r3,#16]
    ldrb r1,[r0,#0x13c]
    tst r4,#0x3000
    beq 1f
    tst r1,#8              @ stuck to the ground: let go while moving up or down
    beq 2f
    bic r1,r1,#8
    strb r1,[r0,#0x13c]
    str r0,[r3,#16]
2:  ldrb r1,[r0,#0x13e]    @ one-shot snap requests
    bic r1,r1,#0x18
    strb r1,[r0,#0x13e]
    b 3f
1:  cmp r2,#0              @ released: back to how it was
    beq 3f
    mov ip,#0
    str ip,[r3,#16]
    cmp r2,r0
    orreq r1,r1,#8
    strbeq r1,[r0,#0x13c]
3:  tst r4,#0xf
    tsteq r4,#0x3000
    beq out
    vldr s8,step
    vldr s7,zero
    vmov s6,s7             @ dy
    tst r4,#0x2000
    vldrne s5,rise
    vaddne.f32 s6,s6,s5
    tst r4,#0x1000
    vldrne s5,rise
    vsubne.f32 s6,s6,s5
    ands r1,r4,#0xf
    beq stick
    vldr s0,[r8]           @ right.x
    vldr s1,[r8,#8]        @ right.z
    vmov s2,s7
    vmov s3,s7
    tst r4,#2
    vaddne.f32 s2,s2,s0
    vaddne.f32 s3,s3,s1
    tst r4,#1
    vsubne.f32 s2,s2,s0
    vsubne.f32 s3,s3,s1
    tst r4,#4              @ forward = (right.z, -right.x)
    vaddne.f32 s2,s2,s1
    vsubne.f32 s3,s3,s0
    tst r4,#8
    vsubne.f32 s2,s2,s1
    vaddne.f32 s3,s3,s0
    vmul.f32 s4,s2,s2
    vmla.f32 s4,s3,s3
    vcmp.f32 s4,s7
    vmrs apsr_nzcv,fpscr
    beq 2f
    vsqrt.f32 s4,s4
    vdiv.f32 s2,s2,s4
    vdiv.f32 s3,s3,s4
2:  vstmia r6,{s2,s3}      @ face that way, no dash / dodge
    mov r1,#0
    str r1,[r6,#8]
    ldr r1,=FLAG           @ hold the camera
    mov r2,#2
    str r2,[r1]
    ldr r1,[r5,#0xbc]      @ take the d-pad away from the rest of this frame
    bic r1,r1,#0xf
    str r1,[r5,#0xbc]
    ldr r1,[r5,#0xc4]
    bic r1,r1,#0xf
    str r1,[r5,#0xc4]
    ldr r1,[r5,#0xcc]
    bic r1,r1,#0xf
    str r1,[r5,#0xcc]
    b apply
stick:
    vcmp.f32 s6,s7         @ ZL and ZR together: nothing to do
    vmrs apsr_nzcv,fpscr
    beq out
    vldmia r6,{s2,s3}      @ ZR/ZL + circle pad: steer in the air
apply:
    vldr s0,[r0,#0x1c]
    vldr s1,[r0,#0x20]
    vldr s4,[r0,#0x24]
    vmla.f32 s0,s2,s8
    vadd.f32 s1,s1,s6
    vmla.f32 s4,s3,s8
    vstr s0,[r0,#0x1c]
    vstr s1,[r0,#0x20]
    vstr s4,[r0,#0x24]
    ldrb r1,[r0,#0x13c]
    orr r1,r1,#2           @ the game's own "placed here" flag
    strb r1,[r0,#0x13c]
    b out
gone:
    ldr r2,=FLAG
    mov r1,#0
    str r1,[r2,#16]
out:
    pop {r4-r8,pc}
cam:
    ldr r1,=FLAG
    ldr r0,[r1]
    subs r0,r0,#1
    strpl r0,[r1]
    vstrmi s17,[r6,#0x31c]
    b camera_next
@ the two camera input functions (camera, pad) run before "move": while B is held they
@ must not see the d-pad (down = reset, up = zoom, left/right = turn)
camin1:
    adr ip,1f
    b camin
1:  push {r4-r8,lr}
    b input1_next
camin2:
    adr ip,1f
    b camin
1:  push {r4-r6,lr}
    b input2_next
camin:
    ldr r2,[r1,#0xbc]
    tst r2,#0x80
    bxeq ip
    push {r4-r7,lr}
    sub sp,sp,#4
    mov r4,r1
    ldr r5,[r1,#0xbc]
    ldr r6,[r1,#0xc4]
    ldr r7,[r1,#0xcc]
    bic r2,r5,#0xf
    str r2,[r1,#0xbc]
    bic r2,r6,#0xf
    str r2,[r1,#0xc4]
    bic r2,r7,#0xf
    str r2,[r1,#0xcc]
    blx ip
    str r5,[r4,#0xbc]
    str r6,[r4,#0xc4]
    str r7,[r4,#0xcc]
    add sp,sp,#4
    pop {r4-r7,pc}
step: .float 12.0
rise: .float 11.0
zero: .float 0.0
.ltorg
