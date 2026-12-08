"""Research IPC adapter; caller still owns orchestration and Kalman filtering."""
import struct

def replacements(ask,worker,counts):
    import pen_position_iir
    import pen_position_alpha
    import pen_filter_selector
    def word(x):return struct.unpack('<I',struct.pack('<f',x))[0]
    def number(x):return struct.unpack('<f',struct.pack('<I',x))[0]
    def wide_word(x):return struct.unpack('<Q',struct.pack('<d',x))[0]
    def wide_number(x):return struct.unpack('<d',struct.pack('<Q',x))[0]
    def alpha_state(s):return [s.counter,s.guard_active,list(map(word,s.delta))]
    def alpha_config(c):return [c.guard_enabled,c.state1_override,c.final_override]
    def request(q):
        counts['position_'+q['op']]+=1
        reply=ask(worker,q)
        if 'error' in reply:raise ValueError('Rust position rejected: '+str(reply))
        return reply['ok']
    class RustIir:
        def __init__(self,config):
            self.config=config;self.alpha=pen_position_alpha.PositionAlpha(config.alpha)
            self.previous_regions=(0,0);self.transition_remaining=0
        def update(self,previous,current,previous_state,current_state,*,category=0,previous_mode=0,regions=(0,0),speeds=(0.,0.),report_mode=0,flag_b4=False,flag_b5=False,flag_b9=False,flag_ba=False,normal_override=None,edge_override=None):
            c=self.config
            result=request(dict(op='iir',config=[alpha_config(c.alpha),c.categories,c.normal_bias,c.special_bias,c.transition_cap,c.transition_samples,c.edge_cap],state=[alpha_state(self.alpha),self.previous_regions,self.transition_remaining],actions=[[previous,current,previous_state,current_state,category,previous_mode,regions,speeds,report_mode,[flag_b4,flag_b5,flag_b9,flag_ba],normal_override,edge_override]]))[0]
            alpha,regions,remaining=result['state'];self.alpha.counter,self.alpha.guard_active=alpha[:2];self.alpha.delta=tuple(map(number,alpha[2]));self.previous_regions=tuple(regions);self.transition_remaining=remaining
            if 'error' in result['result']:raise ValueError('Rust IIR rejected input')
            return tuple(map(number,result['result']['ok']))
    class RustSelector:
        def __init__(self):self.mode=0;self.remaining=0
        def update(self,previous_state,current_state,regions,speeds,report_mode,*,iir,kalman,initialize_kalman):
            result=request(dict(op='selector',state=[self.mode,self.remaining],actions=[[previous_state,current_state,regions,speeds,report_mode]]))[0]
            if 'error' in result['result']:raise ValueError('Rust selector rejected input')
            plan=result['result']['ok']
            if plan[0]:initialize_kalman()
            a=iir() if plan[1] else (0.,0.)
            b=kalman() if plan[2] else (0.,0.)
            self.mode,self.remaining=result['state']
            return tuple(map(wide_number,request(dict(op='blend',plan=plan,iir=list(map(wide_word,a)),kalman=list(map(wide_word,b))))))
    return [(pen_position_iir.PositionIIR,RustIir),(pen_filter_selector.FilterSelector,RustSelector)]
