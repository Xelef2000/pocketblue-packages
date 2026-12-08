"""Private oracle adapter; no coefficients embedded in the portable policy."""
from touch_detection_evidence import TransitionProfile,ReliefProfile
from touch_owned_cleaner import CleanerProfile
from touch_owned_classification import ClassPolicy


def read_policy(r,obj):
    cfg=r.read(obj+0x16608,'<Q')[0]
    def v(offset,fmt):return r.read(cfg+offset,fmt)[0]
    transitions=[]
    for current in range(6):
        row=[]
        for target in range(4):
            selected=cfg+current*0xc0+target*0x30
            row.append(TransitionProfile(r.read(selected+0x914,'<4i'),r.read(selected+0x900,'<4i'),
                *r.read(selected+0x924,'<hb4B')))
        transitions.append(tuple(row))
    relief=tuple(ReliefProfile(r.read(cfg+0xd84+i*16,'<4h'),*r.read(cfg+0xd8c+i*16,'<4B')) for i in range(6))
    cleaner=CleanerProfile(*r.read(cfg+0xe0c,'<3B'),*r.read(cfg+0xe00,'<3f'),*r.read(cfg+0xe11,'<5B'),
        v(0xcb4,'<h'),v(0xe10,'<B'),v(0xe0f,'<B'))
    return ClassPolicy(tuple(transitions),relief,cleaner,v(0x8f3,'<B'),v(0x8ee,'<H'),v(0x8e4,'<f'),
        r.read(cfg+0xe28,'<4h'),r.read(cfg+0xe1c,'<4h'),
        tuple((v(0xde4+i*2,'<H'),v(0xdf4+i*2,'<H')) for i in range(6)),v(0x8d8,'<B'),v(0x8e8,'<f'),v(0x8ec,'<H'),
        v(0x8f2,'<b'),v(0xe66,'<H'),v(0xe68,'<B'),v(0xe64,'<H'),r.read(obj+0x19630,'<B')[0])
