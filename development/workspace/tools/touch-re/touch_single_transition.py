"""Seed the detector when firmware single-touch input changes to heat tracking."""
import struct
from touch_classifier_tree import inside_virtual_area


def seed_single_contact(store,report,*,palm_active,virtual_region,source,shared_flag,history_flags):
    if len(report)!=52:raise ValueError('Expected a complete tracker report record')
    if shared_flag not in (0,1):raise ValueError('Expected boolean shared classification state')
    if store.active or store.allocated:
        for index in range(48):store.set_status(index,0)
    position=struct.unpack_from('<2f',report,8)
    if palm_active==1 or inside_virtual_area(position,virtual_region):return False
    record=bytearray(store.records[0]);area=struct.unpack_from('<H',report,0x22)[0]
    struct.pack_into('<2f4f',record,0,*position,0.,-9999.,-9999.,-9999.)
    record[0x18:0x1c]=report[0x10:0x14];struct.pack_into('<2f',record,0x1c,0.,0.)
    record[0x24:0x2c]=report[0x18:0x20]
    struct.pack_into('<3H',record,0x2c,1,area,0);struct.pack_into('<H',record,0x34,1)
    record[0x36:0x39]=bytes((180,0,report[0x2a]));struct.pack_into('<I',record,0x3c,1)
    record[0x40:0x47]=bytes((0,0,1,report[0x32],0,0,0))
    struct.pack_into('<2f',record,0x50,1.,1.);record[0x58]=shared_flag;struct.pack_into('<I',record,0x5c,0)
    struct.pack_into('<2f4fIH',record,0x60,*position,0.,-9999.,-9999.,-9999.,shared_flag<<2,area)
    record[0x80:0x90]=bytes(16)
    struct.pack_into('<4f',record,0x240,*position,*position)
    struct.pack_into('<3H',record,0x250,int(shared_flag==0),0,area)
    record[0x256:0x258]=bytes(history_flags);record[0x259]=0;record[0x25a]=int(bool(source))
    store.records[0]=bytes(record);store.active=store.allocated=1
    return True
