"""Read-only, bounded FindPosition state/output inspection for private replay."""
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE, arm64_const as arm


def install_position_trace(runtime, clock, interval, position_address=None):
    result = {'range_ns': list(interval), 'events': [], 'ring_gate_events': [],
              'ring_history_events': [], 'ring_writes': [], 'geometry_writes': []}
    if position_address is not None:
        def ring_write(uc, access, address, size, value, unused):
            if not interval[0] <= clock() <= interval[1]:
                return
            if len(result['ring_writes']) >= 20000:
                raise ValueError('Ring write bound exceeded')
            result['ring_writes'].append(dict(timestamp_ns=clock(),
                pc=uc.reg_read(arm.UC_ARM64_REG_PC), offset=address-position_address,
                size=size, value=value & ((1 << (8 * size))-1)))
        runtime.uc.hook_add(UC_HOOK_MEM_WRITE, ring_write,
                           begin=position_address+0x30, end=position_address+0x48)
        def geometry_write(uc, access, address, size, value, unused):
            if not interval[0] <= clock() <= interval[1]:
                return
            if len(result['geometry_writes']) >= 20000:
                raise ValueError('Geometry write bound exceeded')
            result['geometry_writes'].append(dict(timestamp_ns=clock(),
                pc=uc.reg_read(arm.UC_ARM64_REG_PC), offset=address-position_address,
                size=size, value=value & ((1 << (8 * size))-1)))
        runtime.uc.hook_add(UC_HOOK_MEM_WRITE, geometry_write,
                           begin=position_address+0x9e0, end=position_address+0x9ff)
    pending, returns = {}, set()

    # Exact-build entry points; count path visits without interpreting return
    # values or claiming a predicate returned true merely because it ran.
    paths = {
        0x668114: 'convert_antenna', 0x666ebc: 'update_puc',
        0x66af80: 'is_border_predict', 0x66b260: 'seamline',
        0x668290: 'ink_com_tilt', 0x666ba4: 'has_mid_screen_model',
        0x667ed8: 'hover_com', 0x66b8f0: 'tip_offset',
        0x674c88: 'tail_centroid',
        0x680828: 'normalize_voltage',
        0x672d00: 'edge_features',
    }
    for method in ('CalculateCentroids', 'CalculateRingCentroids',
                   'RunPreLsHeuristics', 'RunPreLsSignalTrend',
                   'RunXgBoostLogic', 'CombineCoarseAndFinePosition',
                   'CalculateTiltAndAzimuth', 'CalcBorderCoMPerAxis',
                   'IsNearBorderPredict', 'PerformXgBoostPrediction'):
        matches = [value for name, value in runtime.symbols.items()
                   if name.startswith('_ZN11PenPosition' + str(len(method)) + method)]
        if len(matches) != 1:
            raise ValueError('Expected one defined position method: ' + method)
        paths[matches[0]] = method

    def path_entered(uc, address, size, unused):
        obj = uc.reg_read(arm.UC_ARM64_REG_X0)
        matches = [record for record, args in pending.values() if args[0] == obj]
        if len(matches) > 1:
            raise ValueError('Ambiguous nested position path trace')
        if matches:
            counts = matches[0]['path_calls']
            name = paths[address]
            counts[name] = counts.get(name, 0) + 1
            if name in ('edge_features', 'PerformXgBoostPrediction'):
                aux = uc.reg_read(arm.UC_ARM64_REG_X2)
                matches[0]['extended_feature_state'].append({
                    'stage': name,
                    'auxiliary_offset_from_position': aux - obj,
                    'methods': list(runtime.read(aux + 0xe4c, '<2I')),
                    'x': list(runtime.read(aux + 0xca0, '<17Q')),
                    'y': list(runtime.read(aux + 0xd28, '<17Q'))})
            if name == 'normalize_voltage':
                inp = uc.reg_read(arm.UC_ARM64_REG_X1)
                config = runtime.read(obj + 0x10, '<Q')[0]
                matches[0]['voltage_inputs'].append({
                    'counter': runtime.read(inp, '<I')[0],
                    'voltage_bits': runtime.read(inp + 0x3f4, '<I')[0],
                    'reference_bits': runtime.read(config + 0x128, '<I')[0]})
            if name in ('PerformXgBoostPrediction', 'CombineCoarseAndFinePosition',
                        'tip_offset', 'RunXgBoostLogic'):
                x1, x2, x3 = (uc.reg_read(reg) for reg in
                              (arm.UC_ARM64_REG_X1, arm.UC_ARM64_REG_X2, arm.UC_ARM64_REG_X3))
                samples = matches[0]['stage_inputs']
                if len(samples) >= 48:
                    raise ValueError('Position stage input bound exceeded')
                sample = {'stage': name}
                if name == 'RunXgBoostLogic':
                    sample.update(counter=runtime.read(x1, '<I')[0],
                                  source=runtime.read(x1 + 688, '<B')[0],
                                  ring_available=runtime.read(obj + 3375, '<B')[0])
                    for field, off in (('selector_x', 3652), ('selector_y', 3656),
                                       ('method_x', 3660), ('method_y', 3664),
                                       ('remaining', 1552), ('recovery', 1556)):
                        sample[field] = runtime.read(x2 + off, '<I')[0]
                    sample['force'] = runtime.read(x2 + 1560, '<B')[0]
                elif name == 'PerformXgBoostPrediction':
                    sample.update(counter=runtime.read(x1, '<I')[0],
                                  model=uc.reg_read(arm.UC_ARM64_REG_W4),
                                  method=uc.reg_read(arm.UC_ARM64_REG_W5),
                                  history=uc.reg_read(arm.UC_ARM64_REG_W6) & 255,
                                  flags=runtime.read(x1 + 688, '<Q')[0])
                elif name == 'CombineCoarseAndFinePosition':
                    matches[0]['prediction_features'].append({
                        'model': uc.reg_read(arm.UC_ARM64_REG_W5),
                        'method': uc.reg_read(arm.UC_ARM64_REG_W6),
                        'x': list(runtime.read(obj + 0xb90, '<25Q')),
                        'y': list(runtime.read(obj + 0xc58, '<25Q'))})
                    sample.update(model=uc.reg_read(arm.UC_ARM64_REG_W5),
                                  method=uc.reg_read(arm.UC_ARM64_REG_W6),
                                  coarse_x=runtime.read(x1, '<Q')[0],
                                  coarse_y=runtime.read(x2, '<Q')[0],
                                  row3_x=runtime.read(x3 + 48, '<Q')[0],
                                  row3_y=runtime.read(x3 + 56, '<Q')[0])
                else:
                    # Legacy previous/current labels are address identifiers:
                    # the first pair also receives ring-centroid outputs, not
                    # exclusively a previous temporal pen position.
                    matches[0]['tip_geometry'].append({
                        'counter': runtime.read(x1, '<I')[0],
                        **{field: runtime.read(obj + offset, '<Q')[0]
                           for field, offset in (('previous_x_bits', 0x9e0),
                                                 ('previous_y_bits', 0x9e8),
                                                 ('current_x_bits', 0x9f0),
                                                 ('current_y_bits', 0x9f8))}})
                    sample.update(counter=runtime.read(x1, '<I')[0],
                                  tilt=runtime.read(x2 + 96, '<H')[0],
                                  azimuth=runtime.read(x2 + 98, '<H')[0],
                                  valid=runtime.read(x2 + 129, '<B')[0],
                                  entry=runtime.read(obj + 2364, '<B')[0],
                                  previous=runtime.read(obj + 2904, '<I')[0])
                    sample.update({f'h{i}': runtime.read(obj + 2864 + 8*i, '<Q')[0]
                                   for i in range(5)})
                samples.append(sample)
            if name == 'PerformXgBoostPrediction':
                calls = matches[0]['model_calls']
                if len(calls) >= 16:
                    raise ValueError('Model calls per position exceeded bound')
                calls.append({'model': uc.reg_read(arm.UC_ARM64_REG_X4) & 0xffffffff,
                              'method': uc.reg_read(arm.UC_ARM64_REG_X5) & 0xffffffff,
                              'history': uc.reg_read(arm.UC_ARM64_REG_X6) & 1})

    def snapshot(obj, output, inp):
        return {'state_938_93c': list(runtime.read(obj + 0x938, '<5B')),
                'state_b71': runtime.read(obj + 0xb71, '<B')[0],
                'input_2b0_2bf_hex': bytes(runtime.uc.mem_read(inp + 0x2b0, 16)).hex(),
                'output_hex': bytes(runtime.uc.mem_read(output, 0x88)).hex()}

    def returned(uc, address, size, unused):
        key = (address, uc.reg_read(arm.UC_ARM64_REG_SP))
        if key not in pending:
            return
        record, args = pending.pop(key)
        record['after'] = snapshot(*args)

    def entered(uc, address, size, unused):
        now = clock()
        if not interval[0] <= now <= interval[1]:
            return
        if len(result['events']) >= 20000:
            raise ValueError('Position trace event bound exceeded')
        args = tuple(uc.reg_read(reg) for reg in
                     (arm.UC_ARM64_REG_X0, arm.UC_ARM64_REG_X1, arm.UC_ARM64_REG_X2))
        lr, sp = uc.reg_read(arm.UC_ARM64_REG_LR), uc.reg_read(arm.UC_ARM64_REG_SP)
        if lr == runtime.stop or (lr, sp) in pending:
            raise ValueError('Unsupported position trace return context')
        if lr not in returns:
            if len(returns) >= 32:
                raise ValueError('Position trace return-site bound exceeded')
            uc.hook_add(UC_HOOK_CODE, returned, begin=lr, end=lr)
            returns.add(lr)
        record = {'timestamp_ns': now, 'before': snapshot(*args),
                  'path_calls': {}, 'model_calls': [], 'stage_inputs': [],
                  'prediction_features': [], 'voltage_inputs': [], 'tip_geometry': [],
                  'extended_feature_state': [], 'edge_feature_gates': []}
        result['events'].append(record)
        pending[(lr, sp)] = record, args

    runtime.uc.hook_add(UC_HOOK_CODE, entered, begin=0x663f50, end=0x663f50)
    def edge_gate(uc, address, size, unused):
        obj = uc.reg_read(arm.UC_ARM64_REG_X21)
        matches = [record for record, args in pending.values() if args[0] == obj]
        if not matches:
            return
        if len(matches) != 1:
            raise ValueError('Ambiguous edge feature gate')
        rows = matches[0]['edge_feature_gates']
        if len(rows) >= 32:
            raise ValueError('Edge feature gate bound exceeded')
        axis = uc.reg_read(arm.UC_ARM64_REG_X27)
        if axis not in (0, 1):
            raise ValueError('Invalid edge feature axis')
        aux = uc.reg_read(arm.UC_ARM64_REG_X19)
        rows.append(dict(axis=axis, antenna=uc.reg_read(arm.UC_ARM64_REG_W22),
                         lower=uc.reg_read(arm.UC_ARM64_REG_W10),
                         upper=uc.reg_read(arm.UC_ARM64_REG_W9),
                         method=runtime.read(aux + 0xe4c + axis * 4, '<I')[0]))
    runtime.uc.hook_add(UC_HOOK_CODE, edge_gate, begin=0x672e80, end=0x672e80)
    def ring_gate(uc, address, size, unused):
        now = clock()
        if not interval[0] <= now <= interval[1]:
            return
        if len(result['ring_gate_events']) >= 20000:
            raise ValueError('Ring gate trace bound exceeded')
        obj = uc.reg_read(arm.UC_ARM64_REG_X0)
        remaining, recovery, force = runtime.read(obj + 16, '<IIB')
        result['ring_gate_events'].append(dict(timestamp_ns=now, remaining=remaining,
                                              recovery=recovery, force=force))
    runtime.uc.hook_add(UC_HOOK_CODE, ring_gate, begin=0x663810, end=0x663810)
    ring_methods = {0x663768: 'reset', 0x6638a0: 'set_history',
                    0x6638e0: 'start', 0x663908: 'valid_history',
                    0x6637d4: 'copy', 0x663830: 'get_history'}

    def ring_history(uc, address, size, unused):
        now = clock()
        if not interval[0] <= now <= interval[1]:
            return
        if len(result['ring_history_events']) >= 20000:
            raise ValueError('Ring history trace bound exceeded')
        obj = uc.reg_read(arm.UC_ARM64_REG_X0)
        event = dict(timestamp_ns=now, stage=ring_methods[address], object=obj,
                     state_hex=bytes(uc.mem_read(obj, 25)).hex())
        if ring_methods[address] == 'copy':
            source = uc.reg_read(arm.UC_ARM64_REG_X1)
            event['source_hex'] = bytes(uc.mem_read(source, 25)).hex()
        if ring_methods[address] == 'set_history':
            event['arguments_bits'] = [uc.reg_read(reg) for reg in
                                       (arm.UC_ARM64_REG_D0, arm.UC_ARM64_REG_D1)]
        result['ring_history_events'].append(event)
    for address in ring_methods:
        runtime.uc.hook_add(UC_HOOK_CODE, ring_history, begin=address, end=address)
    for address in paths:
        runtime.uc.hook_add(UC_HOOK_CODE, path_entered, begin=address, end=address)
    return result
