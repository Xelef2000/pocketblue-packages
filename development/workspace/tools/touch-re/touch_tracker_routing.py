"""Owned detected-contact routing and complete matching/report orchestration."""
from touch_tracker_matching import nearest_track,match_single
from touch_tracker_unmatched import handle_unmatched
from touch_tracker_groups import process_groups
from touch_tracker_close import close_tracks
from touch_tracker_post import process_tracker_post
from touch_track_unmatched import needs_match


def insert_group(report,buffer):
    incoming=bytearray(report)
    label=incoming[0x27]
    count=buffer[0x2d]
    for index in range(count):
        if buffer[index*3]==label:
            if buffer[index*3+1]>14:
                incoming[0x2c]=1
            else:
                incoming[0x2b]=index
                buffer[index*3+1]+=1
            return bytes(incoming)
    if count<15:
        incoming[0x2b]=count
        buffer[count*3:count*3+3]=bytes((label,1,0))
        buffer[0x2d]=count+1
    return bytes(incoming)


def route_detected(store,reports,buffer,*,admission,context_for):
    incoming=list(reports)
    actions=[]
    for slot,report in enumerate(incoming):
        if report[0x2d]!=1:
            continue
        if report[0x2e] or report[0x26]==7:
            incoming[slot]=insert_group(report,buffer)
            actions.append('group')
            continue
        index,squared=nearest_track(store,report)
        if index is None:
            incoming[slot],_,_=store.open(report,**admission)
            actions.append('open')
        else:
            incoming[slot],action,_=match_single(store,index,report,0,squared,
                context=context_for(index,report,0),matching_buffer=buffer)
            actions.append(action)
    return incoming,tuple(actions)


def run_matching(store,reports,buffer,*,group_profile,admission,context_for,
                 closure_for,close_all_context,tracker_reports,post_context):
    incoming=list(reports)
    actions=[]
    if not incoming:
        close_tracks(store,**close_all_context)
        actions.append('close-all')
    else:
        incoming,routes=route_detected(store,incoming,buffer,admission=admission,context_for=context_for)
        actions.extend(routes)
        contexts={}
        if store.opened<store.active:
            for index in store.order:
                if needs_match(store.records[index][0x108],store.status(index)):
                    contexts[index]=context_for(index,incoming[0],1)
        incoming,routes=handle_unmatched(store,incoming,enabled=buffer[0x2d],contexts=contexts,matching_buffer=buffer)
        actions.extend(routes)
        incoming,routes=process_groups(store,incoming,buffer,profile=group_profile,admission=admission,
            context_for=lambda index,report:context_for(index,report,4),closure_for=closure_for)
        actions.extend(routes)
    feedback=process_tracker_post(store,tracker_reports,**post_context)
    return incoming,tuple(actions),feedback
