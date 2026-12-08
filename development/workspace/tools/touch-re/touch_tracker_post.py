"""Owned tracker position correction, report assembly and handoff feedback."""
from dataclasses import dataclass
from touch_tracker_position import fix_position
from touch_tracker_reports import assemble_tracker_reports
from touch_tracker_prepare import tracker_handoff


@dataclass(frozen=True)
class TrackerPostProfile:
    reports: object
    margin: float
    movement_threshold: float
    bounds: tuple
    virtual_regions: tuple
    geometries: tuple


def process_tracker_post(store, reports, *, profile, sequence, previous_source,
                         current_source, forward_source):
    for index in store.order:
        closed, _ = fix_position(store, index, bounds=profile.bounds[index],
            margin=profile.margin, movement_threshold=profile.movement_threshold,
            source=forward_source, previous_source=previous_source,
            virtual_region=profile.virtual_regions[index])
        if closed:
            store.active = (store.active-1) & 255
    assemble_tracker_reports(store, reports, profile=profile.reports,
        track_geometries=profile.geometries, sequence=sequence, previous_source=previous_source)
    return tracker_handoff(store, source=current_source)
