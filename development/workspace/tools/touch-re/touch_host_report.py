"""Portable packing of a 31-byte host touch contact."""
import struct


def pack_host_contact(identifier,state,x,y,size_x,size_y,angle,device,x_offset=0):
    result=bytearray(31)
    angle=angle if identifier==254 else angle//100
    struct.pack_into('<HB4IHQ',result,2,identifier,state,(x+x_offset)&0xffffffff,
                     y&0xffffffff,size_x&0xffffffff,size_y&0xffffffff,angle,device)
    return bytes(result)
