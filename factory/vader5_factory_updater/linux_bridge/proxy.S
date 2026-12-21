    .text
    .globl JL_getUfwCrc
    .def JL_getUfwCrc; .scl 2; .type 32; .endef
JL_getUfwCrc:
    jmp *p_JL_getUfwCrc(%rip)

    .globl JL_getUfwDataCrc
    .def JL_getUfwDataCrc; .scl 2; .type 32; .endef
JL_getUfwDataCrc:
    jmp *p_JL_getUfwDataCrc(%rip)

    .globl JL_getUfwPidVid
    .def JL_getUfwPidVid; .scl 2; .type 32; .endef
JL_getUfwPidVid:
    jmp *p_JL_getUfwPidVid(%rip)

    .globl JL_loadUfwData
    .def JL_loadUfwData; .scl 2; .type 32; .endef
JL_loadUfwData:
    jmp *p_JL_loadUfwData(%rip)

    .globl JL_queryDevicePidVid
    .def JL_queryDevicePidVid; .scl 2; .type 32; .endef
JL_queryDevicePidVid:
    jmp *p_JL_queryDevicePidVid(%rip)

    .globl JL_upgradeDevice
    .def JL_upgradeDevice; .scl 2; .type 32; .endef
JL_upgradeDevice:
    jmp *p_JL_upgradeDevice(%rip)
