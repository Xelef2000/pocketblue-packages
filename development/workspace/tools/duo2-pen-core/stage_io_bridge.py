"""Offline beacon/pressure/PUC transfer replacement."""
def replacements(ask,worker,counts):
 import pen_beacon_helpers,pen_pressure_helpers,pen_puc
 def hx(v):return bytes(v).hex()
 def request(q):
  counts['stage_io_'+q['op']]+=1;r=ask(worker,q)
  if 'error' in r:raise ValueError(r['error'])
  result=r['ok']
  if isinstance(result,dict) and result.get('error') is not None:raise ValueError(result['error'])
  return result
 def beacon_prepare(data,source,process,result,region,obj_address,source_address):
  r=request(dict(op='beacon_prepare',data=hx(data),source=hx(source),process=hx(process),result=hx(result),region=region,object_address=obj_address,address=source_address));result[:]=bytes.fromhex(r['result'])
 def beacon_handle(data,process,result):
  r=request(dict(op='beacon_handle',data=hx(data),process=hx(process),result=hx(result)));data[:]=bytes.fromhex(r['data']);process[:]=bytes.fromhex(r['process'])
 def beacon_copy(source,result):result[:]=bytes.fromhex(request(dict(op='beacon_copy',source=hx(source),result=hx(result))))
 def pressure_prepare(data,process,digital,source,result,region,source_address):
  r=request(dict(op='pressure_prepare',data=hx(data),process=hx(process),digital=hx(digital),source=hx(source),result=hx(result),region=region,address=source_address));result[:]=bytes.fromhex(r['result'])
 def pressure_handle(data,process,result):
  r=request(dict(op='pressure_handle',data=hx(data),process=hx(process),result=hx(result)));data[:]=bytes.fromhex(r['data']);process[:]=bytes.fromhex(r['process']);result[:]=bytes.fromhex(r['result'])
 def puc(obj,source,preserve_status):
  r=request(dict(op='puc',data=hx(obj),source=hx(source),preserve=bool(preserve_status)));obj[:]=bytes.fromhex(r['data']);source[:]=bytes.fromhex(r['source'])
 return [(pen_beacon_helpers.prepare_beacon,beacon_prepare),(pen_beacon_helpers.handle_beacon,beacon_handle),(pen_beacon_helpers.copy_beacon,beacon_copy),(pen_pressure_helpers.prepare_pressure,pressure_prepare),(pen_pressure_helpers.handle_pressure,pressure_handle),(pen_puc.update_puc,puc)]
