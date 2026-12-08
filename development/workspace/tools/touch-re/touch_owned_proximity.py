"""Owned palm-distance propagation and map fallback over detector tracks."""
import struct
from touch_detection_proximity import window,within


def proximity_distance(store,index,blobs,*,radius,labels,parents,palm_count,proximity_count):
    if not store.active or not (palm_count or proximity_count):return False
    target=store.records[index];x,y=struct.unpack_from('<2f',target);was_proximity=store.snapshot(index).kind==5
    found_palm=False;changed=False
    for other_index,record in enumerate(store.records):
        if other_index==index or store.status(other_index) not in (1,2):continue
        kind=store.snapshot(other_index).kind
        if kind not in (1,5):continue
        if found_palm:break
        xmin,ymin,xmax,ymax=window(x,y,radius,struct.unpack_from('<4H',record,0x24))
        label=blobs[struct.unpack_from('<H',record,0x30)[0]][0x41]
        matched=any(parents[labels[cy*288+cx]]==label and within(x,y,cx,cy,radius)
            for cy in range(ymin,ymax+1) for cx in range(xmin,xmax+1))
        if not matched:continue
        found_palm=kind==1;target=bytearray(store.records[index])
        target[0x45]=10 if found_palm else max(target[0x45],record[0x45]);store.records[index]=bytes(target)
        if not was_proximity:store.set_kind(index,5);changed=True
    return changed


def propagate_proximity(store,blobs,*,radii,age_limit,source,orientation_count,frame_mode,labels,parents,palm_count,proximity_count,palm_lookup):
    radius=radii[0 if source==1 else 2 if orientation_count>1 and frame_mode!=2 else 1]
    passes=0
    while store.active:
        changed=False;passes+=1
        for index in range(48):
            if store.status(index) not in (1,2):continue
            record=store.records[index];ring=record[0x259];kind=store.snapshot(index).kind
            previous=struct.unpack_from('<I',record,0x78+((ring+9)%10)*0x30)[0]
            if kind==1 or (store.snapshot(index).age>=age_limit and previous not in (1,5)) or struct.unpack_from('<H',record,0x34)[0]>=10:continue
            changed=proximity_distance(store,index,blobs,radius=radius,labels=labels,parents=parents,palm_count=palm_count,proximity_count=proximity_count) or changed
            if not changed and store.snapshot(index).kind not in (1,4) and palm_lookup(store.records[index]):
                record=bytearray(store.records[index]);record[0x45]=10;store.records[index]=bytes(record);store.set_kind(index,5)
        if not changed:break
    return passes
