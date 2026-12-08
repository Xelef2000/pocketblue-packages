"""Private model reader for composed classifier oracle tests."""
from touch_owned_classifier import ClassifierProfile,QuadraticModel,ThumbModel


def classifier_profile(r,obj):
    cfg=r.read(obj+0x16608,'<Q')[0]
    models=[]
    for index in range(4):
        base=cfg+index*0x1d0
        models.append(QuadraticModel(r.read(base+0x2cc,'<10f'),
            tuple(r.read(base+0x134+i*0x2c,'<'+str(10-i)+'f') for i in range(10)),
            r.read(base+0x2c4,'<f')[0],*r.read(base+0x2f4,'<2f'),r.read(cfg+0x870+index*4,'<I')[0]))
    thumbs=[]
    for index in range(3):
        p=cfg+0x888+index*24;bounds=r.read(p,'<5f')
        thumbs.append(ThumbModel((r.read(p+20,'<2B'),bounds[:2],bounds[2:4]),bounds[4]))
    return ClassifierProfile(r.read(cfg+0x10c,'<10B'),r.read(cfg+0x11c,'<10B'),tuple(models),
        r.read(cfg+0x8d0,'<2f'),(*r.read(cfg+0x884,'<2B'),r.read(cfg+0x880,'<f')[0]),
        r.read(0x59510,'<4f'),tuple(thumbs),r.read(cfg+0xc86,'<B')[0],r.read(cfg+0xc60,'<4i'))
