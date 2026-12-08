"""Persistent owned heat-to-detector-report pipeline with explicit frame context."""
from dataclasses import dataclass,replace
import struct
from touch_single_transition import seed_single_contact
from touch_detection_store import DetectionStore,encode_detection_blob
from touch_detector_prepare import PendingState,prepare_detector
from touch_detection_postprocess import DetectionPostprocess
from touch_palm_state import PalmState
from touch_owned_pen_rejection import PenRejectionState
from touch_owned_unmatched import TapContext,handle_unmatched
from touch_detection_matching import match_detections
from touch_owned_classification import classify_tracks
from touch_segmentation import segment_heat
from touch_owned_features import extract_features
from touch_owned_classifier import classify_features
from touch_detection_sequence import sequence_gap,clear_pending
from touch_detector_reports import DetectionReports
from touch_detector_post import DetectorPostFrame,process_detector_post


@dataclass(frozen=True)
class DetectorProfile:
    segmentation: object
    features: object
    classifier: object
    matching: object
    classification: object
    tap: object
    palm: object
    post: object
    high_noise_threshold: int
    pending_limit: int
    pending_gate: int
    pending_reset: int
    bias: float
    virtual_region: tuple | None


class DetectorPipeline:
    def __init__(self,*,profile,otfc):
        self.profile=profile;self.otfc=otfc;self.store=DetectionStore();self.palm=PalmState(profile.palm)
        self.pending=PendingState();self.tap=TapContext();self.pen=PenRejectionState();self.post=DetectionPostprocess()
        self.previous_sequence=0;self.blob_count=0;self.reports=DetectionReports();self.frames=0
        self.segmentation_profile=profile.segmentation

    def transition(self,report,*,sequence,source,shared_flag,history_flags):
        opened=seed_single_contact(self.store,report,palm_active=self.palm.active,virtual_region=self.profile.virtual_region,
            source=source,shared_flag=shared_flag,history_flags=history_flags)
        if opened:self.previous_sequence=sequence
        return opened

    def push(self,*,heat,sequence,noise,pen_source,source,pen_frame,pen_position,rows,orientation_count,frame_mode):
        p=self.profile;width,height=p.post.reports.dimensions
        maximum,high=prepare_detector(self.store,self.palm,self.otfc,self.pending,sequence=sequence,noise=noise,
            pen=pen_source,source=source,pending_limit=p.pending_limit,pending_gate=p.pending_gate,high_noise_threshold=p.high_noise_threshold)
        segmented=segment_heat(heat,width=width,height=height,noise=maximum,profile=self.segmentation_profile)
        if segmented.status:raise ValueError('Segmentation failure requires external irregular-event routing')
        features=extract_features(segmented.scan,width=width,height=height,profile=p.features,palm_active=self.palm.active,pen_position=pen_position)
        self.segmentation_profile=replace(self.segmentation_profile,vectors=features.vectors)
        if features.status:raise ValueError('Feature failure requires external irregular-event routing')
        scored=classify_features(features,signals=p.segmentation.signals,profile=p.classifier,height=height,
            high_noise=high,palm_active=self.palm.active,bias=p.bias,virtual_region=p.virtual_region)
        scores={blob.index:blob.scores for blob in scored.blobs}
        blobs=[encode_detection_blob(feature,scores.get(i,(0.,)*4)) for i,feature in enumerate(features.blobs)]
        blobs+= [bytes(176)]*(48-len(blobs))
        previous_count=self.blob_count;self.blob_count=features.active_count
        gap=sequence_gap(self.previous_sequence,sequence)
        if gap>5:
            for i in range(48):self.store.set_status(i,0)
        if clear_pending(p.pending_reset,p.pending_limit,gap):
            self.pending.counter=0;self.otfc.aggregate=(255,0,255,0)
        self.previous_sequence=sequence
        match_detections(self.store,blobs,profile=p.matching,previous_count=previous_count,frame_flags=pen_frame.present,otfc=self.otfc)
        def lookup(record,gate=None):
            if gate is None:gate=self.tap.palm_gate
            if not self.palm.profile.enabled or (p.post.palm_mode==1 and not pen_frame.present) or gate:return False
            first,second=self.palm.lookup(struct.unpack_from('<2f',record,0x60+record[0x259]*0x30))
            return bool(first) and (p.post.palm_mode==0 or bool(second))
        labels=bytes(segmented.scan.labels);roots=features.roots
        def write(blob,flag):
            if not self.palm.profile.enabled:return
            self.palm.write(struct.unpack_from('<4H',blob,0x30),label_at=lambda x,y:labels[y*288+x],
                parent_of=lambda label:roots[label],wanted=blob[0x41],flag=flag,inline=True)
        handle_unmatched(self.store,profile=p.tap,context=self.tap,posture=self.palm.active,frame_flag=pen_frame.present,
            detection_count=self.blob_count,signals=p.segmentation.signals,virtual_region=p.virtual_region,palm_lookup=lookup)
        classify_tracks(self.store,blobs,profile=p.classification,signals=p.segmentation.signals,posture=self.palm.active,high_noise=high,
            frame_flag=pen_frame.present,frame_position=pen_frame.position,detection_count=self.blob_count,
            virtual_region=p.virtual_region,palm_lookup=lookup,palm_write=write)
        palm_counts=self.post.run(self.store,self.palm)
        self.reports.data[0]=0
        frame=DetectorPostFrame(heat,labels,roots,rows,maximum,high,source,orientation_count,frame_mode,self.blob_count,pen_frame,p.virtual_region)
        pairs=process_detector_post(self.store,blobs,self.reports,profile=p.post,frame=frame,palm=self.palm,
            palm_counts=palm_counts,pen_state=self.pen,tap_context=self.tap)
        self.frames+=1
        return dict(reports=bytes(self.reports.data),blobs=tuple(blobs),features=features,classification=scored,labels=frame.labels,pairs=pairs)
