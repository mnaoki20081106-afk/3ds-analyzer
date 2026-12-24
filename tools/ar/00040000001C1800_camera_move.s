@ Snack World: camera-relative move. hook1 replaces "bl 0x6f37c4" @6380f4, hook2 replaces "vstr s17,[r6,#0x31c]" @650314
.syntax unified
@ build: tools/ar/routine.py THIS 792200 8B8E04 6380F4=EB02EDB2:move:bl 650314=EDC68AC7:cam
.arm
.fpu vfpv2
.global _start
@ extern game_input 0x6f37c4
@ extern get_object 0x42268c
@ extern camera_next 0x650318
.equ FLAG, 0x008B8E00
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
    tst r4,#0xf
    tsteq r4,#0x3000
    beq out
    add r0,r7,#0xa20
    bl get_object          @ player object
    cmp r0,#0
    beq out
    ldr r1,[r0,#4]
    cmp r1,#0
    beq out
    ldrb r1,[r0,#0x135]
    cmp r1,#0
    bne out
    vldr s8,step
    vldr s7,zero
    vmov s6,s7             @ dy
    tst r4,#0x2000
    vldrne s5,rise
    vaddne.f32 s6,s6,s5
    ldrb r1,[r0,#0x13d]
    tst r1,#0x10           @ standing on ground: do not sink through it
    bne 1f
    tst r4,#0x1000
    vldrne s5,rise
    vsubne.f32 s6,s6,s5
1:  ands r1,r4,#0xf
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
    vcmp.f32 s6,s7         @ ZL on the ground: nothing to do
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
out:
    pop {r4-r8,pc}
cam:
    ldr r1,=FLAG
    ldr r0,[r1]
    subs r0,r0,#1
    strpl r0,[r1]
    vstrmi s17,[r6,#0x31c]
    b camera_next
step: .float 12.0
rise: .float 11.0
zero: .float 0.0
.ltorg
