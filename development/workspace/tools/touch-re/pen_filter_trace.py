"""Bounded read-only coordinate tracing in the private, pinned replay runtime."""
from unicorn import UC_HOOK_CODE, arm64_const as arm


def install_filter_trace(runtime, clock, interval):
    result = {'range_ns': list(interval), 'events': []}
    pending, returns = {}, set()
    stages = {0x64a19c: 'smoothing', 0x64b1a4: 'position_filter',
              0x5eae74: 'interpolation', 0x5eba8c: 'interpolation_mode',
              0x5ec9fc: 'interpolation_offset',
              0x5ec640: 'interpolation_triangle',
              0x64a600: 'offset', 0x64a090: 'jitter',
              0x5edbb0: 'generate', 0x5eed7c: 'split', 0x5eeea4: 'logical',
              0x5f73dc: 'border', 0x5f7b70: 'crop', 0x5f80c8: 'forward',
              0x5f7544: 'backward'}

    def report_snapshot(stage, obj, report, count):
        if stage in ('interpolation', 'interpolation_mode', 'interpolation_offset',
                     'interpolation_triangle'):
            return {'xy': list(runtime.read(report, '<ii')),
                    'counter': runtime.read(report + 8, '<B')[0],
                    'tick': runtime.read(report + 32, '<I')[0],
                    'category': runtime.read(report + 0xa8, '<I')[0],
                    'correction_xy': list(runtime.read(report + 36, '<ii')),
                    'report_mode': runtime.read(report + 148, '<I')[0],
                    'report_state': runtime.read(report + 0xa0, '<I')[0],
                    'valid': runtime.read(report + 0xb6, '<B')[0],
                    'offset_methods': list(runtime.read(report + 0x8c, '<2I')),
                    'interpolation_modes': list(runtime.read(obj + 0x100, '<2i')),
                    'interpolation_timestamp_ns': runtime.read(obj + 0x108, '<q')[0],
                    'prior_category': runtime.read(obj + 0xa0, '<I')[0],
                    'valid_pair': list(runtime.read(report + 0x84, '<2h')),
                    'hold': runtime.read(report + 0xbc, '<B')[0],
                    'previous_correction': list(runtime.read(obj + 0xa8, '<2i')),
                    'retained_correction': list(runtime.read(obj + 0xc0, '<2i')),
                    'previous_xy': list(runtime.read(obj + 0xd8, '<2i')),
                    'retained_methods': list(runtime.read(obj + 0xe0, '<2I'))}
        if stage in ('border', 'crop', 'forward', 'backward'):
            return {'xy': list(runtime.read(report, '<ii')),
                    'category': runtime.read(report + 0xa8, '<I')[0],
                    'report_hex': bytes(runtime.uc.mem_read(report, 0xc0)).hex()}
        if stage in ('generate', 'split', 'logical'):
            if not 0 <= count <= 9:
                raise ValueError('Report trace count bound exceeded')
            value = {'messages_hex': [bytes(runtime.uc.mem_read(report + i * 20, 20)).hex()
                                      for i in range(count)]}
            if stage == 'logical':
                value['limits'] = list(runtime.read(obj + 0x34, '<ii'))
                value['scale'] = list(runtime.read(obj + 0x50, '<dd'))
            return value
        return snapshot(obj, report)

    def snapshot(obj, report):
        return {'xy': list(runtime.read(report, '<ii')),
                'counter': runtime.read(report + 8, '<B')[0],
                'tick': runtime.read(report + 32, '<I')[0],
                'correction_xy': list(runtime.read(report + 36, '<ii')),
                'report_mode': runtime.read(report + 148, '<I')[0],
                'category': runtime.read(report + 0xa8, '<I')[0],
                'offset': list(runtime.read(obj + 0x24, '<ff')),
                'filter_mode': list(runtime.read(obj + 0x204, '<II')),
                'jitter_state': list(runtime.read(obj + 0x238, '<iiiiIB'))}

    def returned(uc, address, size, unused):
        key = address, uc.reg_read(arm.UC_ARM64_REG_SP)
        if key not in pending:
            return
        event, obj, report, output, count = pending.pop(key)
        event['after'] = report_snapshot(event['stage'], obj, report, count)
        if event['stage'] == 'position_filter':
            event['result_xy'] = list(runtime.read(output, '<dd'))

    def entered(uc, address, size, unused):
        now = clock()
        if not interval[0] <= now <= interval[1]:
            return
        obj = uc.reg_read(arm.UC_ARM64_REG_X0)
        report = uc.reg_read(arm.UC_ARM64_REG_X1)
        stage = stages[address]
        count = 1
        if stage in ('generate', 'split'):
            report = uc.reg_read(arm.UC_ARM64_REG_X2)
        elif stage == 'logical':
            count = uc.reg_read(arm.UC_ARM64_REG_W2) & 255
        if not report:
            return
        lr, sp = uc.reg_read(arm.UC_ARM64_REG_LR), uc.reg_read(arm.UC_ARM64_REG_SP)
        if lr == runtime.stop or (lr, sp) in pending:
            raise ValueError('Unsupported filter trace return context')
        if len(result['events']) >= 20000:
            raise ValueError('Filter trace event bound exceeded')
        if lr not in returns:
            if len(returns) >= 32:
                raise ValueError('Filter trace return-site bound exceeded')
            uc.hook_add(UC_HOOK_CODE, returned, begin=lr, end=lr)
            returns.add(lr)
        event = {'timestamp_ns': now, 'stage': stage,
                 'report': hex(report), 'before': report_snapshot(stage, obj, report, count)}
        if stage in ('border', 'crop', 'forward', 'backward'):
            ptr = uc.reg_read(arm.UC_ARM64_REG_X2 if stage == 'crop' else arm.UC_ARM64_REG_X3)
            event['boundaries_hex'] = bytes(runtime.uc.mem_read(ptr, 32)).hex()
        if stage == 'generate':
            ptr = uc.reg_read(arm.UC_ARM64_REG_X3)
            event['input_xy'] = list(runtime.read(ptr, '<ii'))
            event['input_category'] = runtime.read(ptr + 0xa8, '<I')[0]
        result['events'].append(event)
        pending[(lr, sp)] = event, obj, report, uc.reg_read(arm.UC_ARM64_REG_X8), count

    for address in stages:
        runtime.uc.hook_add(UC_HOOK_CODE, entered, begin=address, end=address)
    return result
