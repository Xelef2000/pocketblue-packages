"""Read-only bounded entry/return tracing of selected pen digital stages."""
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE, arm64_const as arm


def install_digital_trace(runtime, clock, interval):
    result = {'range_ns': list(interval), 'events': [], 'decoded_flag_writes': []}
    pending, hooked_returns = {}, set()
    watched_sources = set()
    names = {0x5f1230: 'digital_post', 0x687cb4: 'button_fsm',
             0x68ac78: 'button_message', 0x687da8: 'hasta_digital',
             0x691460: 'legacy_find', 0x691aac: 'legacy_pulse'}

    def flag_written(uc, access, address, size, value, source):
        now = clock()
        if not interval[0] <= now <= interval[1]:
            return
        if len(result['decoded_flag_writes']) >= 20000:
            raise ValueError('Decoded flag write trace bound exceeded')
        # Memory hooks run before the write; record only overlapping flag bytes.
        first, last = max(address, source + 0xdc), min(address + size, source + 0xde)
        if first >= last:
            return
        result['decoded_flag_writes'].append({
            'timestamp_ns': now, 'source': hex(source),
            'pc': hex(uc.reg_read(arm.UC_ARM64_REG_PC)),
            'address': hex(address), 'size': size,
            'flag_offset': first - source,
            'bytes': [(value >> (8 * (pos - address))) & 255 for pos in range(first, last)]})

    def snapshot(name, args):
        obj = args[0]
        if name == 'legacy_find':
            inp = args[2]
            reference, signals = runtime.read(inp, '<QQ')
            mode = runtime.read(inp + 0x11, '<B')[0]
            selected = signals + (0 if mode == 1 else 0x300)
            return {'mode': mode,
                    'magnitudes': [runtime.read(selected + off, '<I')[0]
                                   for off in (4, 0x34, 0x64, 0x94)],
                    'button_components': list(runtime.read(reference + 4, '<hh')) +
                    [runtime.read(selected + off, '<h')[0] for off in (0x10, 0x22)],
                    'hysteresis': list(runtime.read(obj + 0x2a, '<BBB')),
                    'previous_port': runtime.read(obj + 0x30, '<I')[0],
                    'output_hex': bytes(runtime.uc.mem_read(args[1], 16)).hex()}
        if name == 'legacy_pulse':
            return {'magnitudes': [v & 0xffffffff for v in args[3:7]],
                    'pulse': runtime.read(args[1], '<I')[0],
                    'port': runtime.read(args[2], '<I')[0]}
        if name == 'digital_post':
            src = args[1]
            cfg = runtime.read(obj, '<Q')[0]
            return {'source_type': runtime.read(src + 0xb0, '<B')[0],
                    'detection_state': runtime.read(src + 0xd0, '<I')[0],
                    'source_flags_dc_dd': list(runtime.read(src + 0xdc, '<BB')),
                    'source_b8': runtime.read(src + 0xb8, '<I')[0],
                    'mapping_24c_24d': list(runtime.read(cfg + 0x24c, '<BB')),
                    'state_1658_165c': list(runtime.read(obj + 0x1658, '<II')),
                    'state_168c': runtime.read(obj + 0x168c, '<I')[0]}
        if name == 'button_fsm':
            return {'signal': args[1], 'state_pending_count': list(runtime.read(obj + 0xb8, '<IBB'))}
        if name == 'button_message':
            return {'bits': list(runtime.read(obj + 0x9c, '<BB')),
                    'aux_a5': runtime.read(obj + 0xa5, '<B')[0],
                    'output_c': runtime.read(args[1] + 12, '<B')[0]}
        return {'output_hex': bytes(runtime.uc.mem_read(args[1], 24)).hex(),
                'input_hex': bytes(runtime.uc.mem_read(args[2], 32)).hex()}

    def returned(uc, address, size, unused):
        key = (address, uc.reg_read(arm.UC_ARM64_REG_SP))
        stack = pending.get(key)
        if not stack:
            return
        record, args = stack.pop()
        if not stack:
            del pending[key]
        record['after'] = snapshot(record['stage'], args)
        record['return_w0'] = uc.reg_read(arm.UC_ARM64_REG_W0)

    def entered(uc, address, size, unused):
        now = clock()
        if not interval[0] <= now <= interval[1]:
            return
        if len(result['events']) >= 20000:
            raise ValueError('Digital trace event bound exceeded')
        args = [uc.reg_read(getattr(arm, 'UC_ARM64_REG_X' + str(i))) for i in range(7)]
        if names[address] == 'digital_post' and args[1] not in watched_sources:
            if len(watched_sources) >= 32:
                raise ValueError('Decoded source address bound exceeded')
            watched_sources.add(args[1])
            runtime.uc.hook_add(UC_HOOK_MEM_WRITE, flag_written, user_data=args[1],
                                begin=args[1] + 0xdc, end=args[1] + 0xdd)
        lr, sp = uc.reg_read(arm.UC_ARM64_REG_LR), uc.reg_read(arm.UC_ARM64_REG_SP)
        # Runtime.call stops before executing its sentinel. It is useful in leaf
        # tests but not a valid return hook location, so fail rather than omit data.
        if lr == runtime.stop:
            raise ValueError('Trace requires an actual caller, not runtime stop sentinel')
        if lr not in hooked_returns:
            if len(hooked_returns) >= 128:
                raise ValueError('Digital trace return-site bound exceeded')
            runtime.uc.hook_add(UC_HOOK_CODE, returned, begin=lr, end=lr)
            hooked_returns.add(lr)
        record = {'timestamp_ns': now, 'stage': names[address], 'object': obj_hex(args[0]),
                  'before': snapshot(names[address], args)}
        result['events'].append(record)
        pending.setdefault((lr, sp), []).append((record, args))

    for address in names:
        runtime.uc.hook_add(UC_HOOK_CODE, entered, begin=address, end=address)
    return result


def obj_hex(address):
    return hex(address)
