"""Offline native transitions; manager still supplies candidates and timing."""
import struct

def replacements(ask,worker,counts):
    import pen_triangle_state,pen_interpolation_correction,pen_triangle_correction
    def word(x):return struct.unpack('<Q',struct.pack('<d',x))[0]
    def request(q):
        counts['transition_'+q['op']]+=1
        r=ask(worker,q)
        if 'error' in r:raise ValueError('Rust transition rejected input')
        return r['ok']
    def leaf(delta,previous_xy,xy,weight,complementary=False):
        r=request(dict(op='leaf',args=[delta,previous_xy,xy,word(weight),complementary]))
        return None if r is None else tuple(r)
    class Triangle:
        def __init__(self,methods,candidates,delta=(0,0),active=0):self.methods=tuple(methods);self.candidates=tuple(map(tuple,candidates));self.delta=tuple(delta);self.active=active
        def remember(self,methods,candidates):self.methods=tuple(methods);self.candidates=tuple(map(tuple,candidates))
        def call(self,a):
            r=request(dict(op='triangle',state=[self.methods,self.candidates,self.delta,self.active],actions=[a]))[0]
            m,c,d,self.active=r['state'];self.remember(m,c);self.delta=tuple(d)
            if 'error' in r['result']:raise ValueError('Rust triangle rejected input')
            v,stats=r['result']['ok'];return (v if isinstance(v,bool) else tuple(v)),tuple(stats)
        def select(self,*,enabled,methods,candidates,statistics):return self.call(dict(select=True,enabled=bool(enabled),methods=methods,candidates=candidates,statistics=statistics))
        def update(self,xy,*,report_state,enabled,methods,candidates,previous_xy,current_xy,weight,statistics):return self.call(dict(select=False,xy=xy,report_state=report_state,enabled=bool(enabled),methods=methods,candidates=candidates,previous_xy=previous_xy,current_xy=current_xy,weight=word(weight),statistics=statistics))
    class Retained:
        def __init__(self,retained=(0,0),previous=(0,0),previous_xy=(0,0),methods=(10,10)):self.retained=tuple(retained);self.previous=tuple(previous);self.previous_xy=tuple(previous_xy);self.methods=tuple(methods)
        def update(self,**a):
            a['weight']=word(a['weight'])
            r=request(dict(op='retained',state=[self.retained,self.previous,self.previous_xy,self.methods],actions=[a]))[0]
            self.retained,self.previous,self.previous_xy,self.methods=map(tuple,r['state'])
            if 'error' in r['result']:raise ValueError('Rust retained correction rejected input')
            xy,valid,hold=r['result']['ok'];return tuple(xy),valid,hold
    return [(pen_triangle_state.TriangleState,Triangle),(pen_interpolation_correction.InterpolationCorrection,Retained),(pen_triangle_correction.triangle_correction,leaf)]
