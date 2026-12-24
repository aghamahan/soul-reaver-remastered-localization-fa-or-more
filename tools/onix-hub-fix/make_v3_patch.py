#!/usr/bin/env python3
"""Apply Onix Hub v18 generator-side NAPS fix (serializer gap marking + RUN).
Hook 0x6fe14; caves are existing int3 padding. File offset = VA + 0x4000."""
import sys
PATCHES = {
0x6fe14:'e9b840120090',
0x193ed1:'4584db0f8546bdedff5056488b45c8488b70104885f60f848356fdff4c8b60088b4018ffc831d2e91de1ffff',
0x19201a:'493b0cd40f824c75fdff49394cd4080f863775fdfff60416400f853e75fdffe92375fdff',
0x169561:'e90a000000ffc239c20f8288a902005e58e9a368f0ff41b301e962220000',
0x16b7e1:'ba0100000041c7422800000000488d47014c39c00f83f1650000e9e4650000',
0x171de4:'41c74230010000005e58e92ddeefff',
}
def main(src='onix-hub-v18.elf', dst='/tmp/onix-hub-v3.elf'):
    data=bytearray(open(src,'rb').read())
    for va,hx in PATCHES.items():
        b=bytes.fromhex(hx); data[va+0x4000:va+0x4000+len(b)]=b
    open(dst,'wb').write(data)
    print(dst)
if __name__=='__main__':
    main(*sys.argv[1:3])
