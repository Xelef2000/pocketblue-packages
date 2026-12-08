"""Offline edge/coarse-fine geometry replacement with exact float transport."""
import struct

def replacements(ask,worker,counts):
    import pen_edge_position,pen_position_combine
    def word(x):return struct.unpack('<Q',struct.pack('<d',x))[0]
    def number(x):return struct.unpack('<d',struct.pack('<Q',x))[0]
    def request(op,args):
        counts['geometry_'+op]+=1;response=ask(worker,dict(op=op,args=args))
        if 'error' in response:raise ValueError('Rust geometry rejected '+op)
        return response['ok']
    def mapping(low,high,antenna,bounds):
        v=request('mapping',[low,high,antenna,bounds]);return None if v is None else (v[0],number(v[1]))
    def edge(antenna,direction,ratio,coefficients):return number(request('edge',[antenna,word(direction),word(ratio),list(map(word,coefficients))]))
    def combine(model,previous,candidate,coarse,border_centres,selected_border,flip_axes=(0,0),swap_axes=0,near_borders=((False,None),(False,None))):
        result=request('combine',[model,*[list(map(word,p)) for p in (previous,candidate,coarse,border_centres)],selected_border,flip_axes,swap_axes,near_borders])
        return tuple(tuple(map(number,p)) for p in result)
    return [(pen_edge_position.select_edge_mapping,mapping),(pen_edge_position.edge_position,edge),(pen_position_combine.combine_position,combine)]
