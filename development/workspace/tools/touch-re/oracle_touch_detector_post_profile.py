"""Private native-to-owned postprocessing profile adapter."""
from touch_detector_post import DetectorPostProfile
from touch_detector_reports import ReportProfile
from touch_owned_pen_rejection import PenRejectionProfile
from touch_owned_postpolicies import GripProfile


def read_profile(r,obj):
    cfg=r.read(obj+0x16608,'<Q')[0];settings=r.read(obj+0x16618,'<Q')[0]
    signals=r.read(obj+0xc590,'<256f');height,width=r.read(obj+0x16524,'<2H')
    pen=PenRejectionProfile(bool(r.read(cfg+0xe95,'<B')[0]),bool(r.read(cfg+0xe96,'<B')[0]),r.read(obj+0x165d8,'<2B'),
        r.read(obj+0x165e4,'<2H'),r.read(obj+0x1960c,'<4f'),r.read(obj+0x16604,'<B')[0],r.read(cfg+0xe86,'<6h'),r.read(cfg+0xe97,'<B')[0])
    def symbol(name,fmt):return r.read(r.symbol('_ZN13GripRejection'+name),fmt)
    grip=GripProfile(bool(symbol('25mIsGripRejectionSupportedE','<B')[0]),*symbol('35mNumOfAntsFromBordersForSpecialAreaE','<2B'),
        symbol('15mNumOfShortAntsE','<H')[0],symbol('14mNumOfLongAntsE','<H')[0],symbol('28mNumOfAntsToIgnoreFromBottomE','<B')[0])
    reports=ReportProfile((width,height),signals,r.read(obj+0xc98c,'<'+str(height)+'B'),r.read(obj+0x19632,'<H')[0],
        r.read(cfg+0xe5f,'<B')[0],r.read(cfg+0xe74,'<H')[0],*r.read(cfg+0xe6c,'<2f'),r.read(cfg+12,'<f')[0])
    return DetectorPostProfile(pen,grip,reports,bytes(r.uc.mem_read(cfg,0xe64)),r.read(r.read(obj+0x16588,'<Q')[0],'<3f'),r.read(cfg+0x8f0,'<H')[0],
        r.read(obj+0xc580,'<f')[0],tuple(signals[r.read(settings+offset+8,'<H')[0]] for offset in (12,32)),
        r.read(obj+0xc858,'<f')[0],tuple(r.read(settings+offset,'<f')[0] for offset in (12,32)),r.read(cfg+0xe94,'<B')[0])
