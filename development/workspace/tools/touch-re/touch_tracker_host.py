"""Visible host contact fields from a complete tracker report frame.

Device routing and transport identifiers remain caller-owned. This represents
the fixed stitched touch topology used by the saved-recording oracle.
"""
import struct
from touch_report import report_fields


def tracker_contacts(data,*,x_offset=0):
    if len(data)<4 or data[0]>20 or len(data)<4+data[0]*24:
        raise ValueError('Invalid tracker report frame')
    contacts=[]
    for i in range(data[0]):
        report=data[4+i*24:4+(i+1)*24]
        state,geometry=report_fields(struct.unpack_from('<4f',report),report[20],report[21])
        identifier,angle=struct.unpack_from('<2H',report,16)
        x,y,sx,sy=geometry
        x=((x+x_offset+0x80000000)&0xffffffff)-0x80000000
        contacts.append(dict(id=identifier,state=state,x=x,y=y,size_x=sx,size_y=sy,
                             angle_degrees=angle if identifier==254 else angle//100))
    return contacts
