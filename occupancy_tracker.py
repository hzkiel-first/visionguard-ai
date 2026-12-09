"""
Occupancy Tracker Module
========================
Provides real-time person detection, ByteTrack tracking with IoU recovery,
dual boundary line crossing (Entry and Exit) with hysteresis and anti-jitter protection,
CLAHE/low-light LBPH face recognition with multi-frame majority voting,
retroactive attendance logging, occupancy reconciliation, and HUD rendering.
"""

from collections import Counter, deque
from datetime import datetime
import json
import os
import time
import cv2
import numpy as np

# Ensure Ultralytics doesn't attempt to write to protected AppData paths in sandboxed environments
os.environ.setdefault("YOLO_CONFIG_DIR", os.path.abspath(os.path.join(os.path.dirname(__file__), "config")))

from ultralytics import YOLO
from database.db_manager import DatabaseManager, get_label_map_path
from models.recognition.anti_spoofing import check_face_liveness


def ccw(A, B, C):
    """Determine if three points are in counter-clockwise order."""
    return (C[1] - A[1]) * (B[0] - A[0]) > (B[1] - A[1]) * (C[0] - A[0])


def intersect(A, B, C, D):
    """
    Return True if line segment AB and line segment CD intersect.
    A, B, C, D are (x, y) coordinates.
    """
    return (ccw(A, C, D) != ccw(B, C, D)) and (ccw(A, B, C) != ccw(A, B, D))


def signed_line_side(line_p1, line_p2, pt):
    """
    Calculate signed distance / cross-product of point relative to directed line segment P1->P2.
    Positive: point is on the left side of the vector.
    Negative: point is on the right side of the vector.
    Zero: collinear.
    """
    x1, y1 = line_p1
    x2, y2 = line_p2
    px, py = pt
    return (x2 - x1) * (py - y1) - (y2 - y1) * (px - x1)


def compute_iou(box_a, box_b):
    """Compute Intersection over Union (IoU) between two (x1, y1, x2, y2) bounding boxes."""
    ax1, ay1, ax2, ay2 = box_a
    bx1, by1, bx2, by2 = box_b

    inter_x1 = max(ax1, bx1)
    inter_y1 = max(ay1, by1)
    inter_x2 = min(ax2, bx2)
    inter_y2 = min(ay2, by2)

    inter_w = max(0, inter_x2 - inter_x1)
    inter_h = max(0, inter_y2 - inter_y1)
    inter_area = inter_w * inter_h
    if inter_area <= 0:
        return 0.0

    area_a = max(0, ax2 - ax1) * max(0, ay2 - ay1)
    area_b = max(0, bx2 - bx1) * max(0, by2 - by1)
    union = area_a + area_b - inter_area
    return float(inter_area) / float(union) if union > 0 else 0.0


class TrackState:
    """State tracking for a single person tracking ID."""

    def __init__(self, track_id, initial_pos, timestamp=None):
        self.track_id = track_id
        self.history = deque(maxlen=20)
        self.history.append(initial_pos)
        self.anchor_pos = initial_pos
        self.state = "OUTSIDE"  # "OUTSIDE", "INSIDE"
        self.has_entered = False
        self.has_exited = False
        self.last_crossing_time = 0.0
        self.last_seen = timestamp or time.time()
        self.first_seen = self.last_seen
        self.person_type = "UNKNOWN"  # "KNOWN" or "UNKNOWN"
        self.person_id = "UNKNOWN"
        self.person_name = "Unknown Person"
        self.confidence = 0.0
        self.bbox = None  # (x1, y1, x2, y2)
        self.face_checked = False
        self.face_attempts = 0
        self.max_face_attempts = 15
        self.face_votes = deque(maxlen=5)
        self.snapshot_saved = False
        self.multiple_id_alerted = False
        self.spoof_alerted = False
        self.liveness_score = 1.0

    def update_position(self, pos, bbox=None, timestamp=None):
        self.history.append(pos)
        self.bbox = bbox
        self.last_seen = timestamp or time.time()


class OccupancyTracker:
    """
    Core Occupancy Tracking and Boundary Crossing Engine.
    Handles YOLO + ByteTrack tracking (with IoU recovery), boundary crossing detection
    with hysteresis & anti-jitter protection, multi-frame face recognition voting,
    retroactive attendance updates, occupancy reconciliation, and HUD rendering.
    """

    def __init__(self, yolo_model_path=None, db_path=None, enable_face_recognition=True, capacity_limit=50):
        # 1. Database Manager
        self.db = DatabaseManager(db_path=db_path)

        # 2. YOLO Model
        if yolo_model_path is None:
            candidate = os.path.join(os.path.dirname(os.path.abspath(__file__)), "yolov8n.pt")
            if os.path.exists(candidate):
                yolo_model_path = candidate
            else:
                yolo_model_path = "yolov8n.pt"
        self.yolo_model_path = yolo_model_path
        self.model = YOLO(self.yolo_model_path)

        # 3. Optional Face Recognizer & Dynamic Label Map
        self.enable_face_recognition = enable_face_recognition
        self.face_recognizer = None
        self.face_cascade = None
        self.label_map = {}
        self.clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        self.recognition_vote_threshold = 2
        self.recognition_conf_threshold = 150.0
        if self.enable_face_recognition:
            self._init_face_recognizer()

        # 4. Active Tracks Dictionary & Synthetic ID Counter for IoU Recovery
        self.tracks = {}
        self._next_synthetic_id = 100000

        # 5. Boundary Lines: ((x1, y1), (x2, y2))
        self.entry_line = None
        self.exit_line = None
        self.frame_width = 1000
        self.frame_height = 550
        self.set_default_boundaries(self.frame_width, self.frame_height)

        # 6. Counters & Metrics (Synchronized & Reconciled with Database)
        today_summary = self.db.get_daily_summary()
        self.current_occupancy = today_summary.get("current_occupancy", 0)
        self.known_inside = today_summary.get("known_inside", 0)
        self.unknown_inside = today_summary.get("unknown_inside", 0)
        self.total_entries = today_summary.get("total_entries", 0)
        self.total_exits = today_summary.get("total_exits", 0)
        self.peak_occupancy = today_summary.get("peak_occupancy", 0)
        self.reconcile_occupancy(persist=False)

        # 7. Recent Crossing Notifications (for visual banner on video)
        self.recent_events = deque(maxlen=5)
        self.latest_crossing_banner = None
        self.banner_expiry_time = 0.0

        # 8. Debounce, Hysteresis, Capacity & Anti-Jitter Thresholds
        self.crossing_cooldown_seconds = 2.0
        self.hysteresis_px = 6
        self.min_displacement_px = 4
        self.capacity_limit = int(capacity_limit)
        self._last_capacity_alert_occ = -1

    def _init_face_recognizer(self):
        """Initialize LBPH Face Recognizer, Haar cascade detector, and dynamic label_map.json."""
        try:
            if hasattr(cv2, "face"):
                self.face_recognizer = cv2.face.LBPHFaceRecognizer_create()
                base_dir = os.path.dirname(os.path.abspath(__file__))
                trainer_path = os.path.join(base_dir, "models", "face_trainer.yml")
                if not os.path.exists(trainer_path):
                    trainer_path = None

                # Load dynamic label map from models/label_map.json
                label_map_candidates = []
                if trainer_path:
                    label_map_candidates.append(os.path.join(os.path.dirname(trainer_path), "label_map.json"))
                label_map_candidates.extend([
                    get_label_map_path(),
                    os.path.join(base_dir, "models", "label_map.json"),
                ])
                for lm_path in label_map_candidates:
                    if lm_path and os.path.exists(lm_path):
                        try:
                            with open(lm_path, "r", encoding="utf-8") as f:
                                raw_map = json.load(f)
                            self.label_map = {str(k): str(v) for k, v in raw_map.items()}
                            break
                        except Exception:
                            pass

                if trainer_path and os.path.exists(trainer_path):
                    self.face_recognizer.read(trainer_path)
                    cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
                    self.face_cascade = cv2.CascadeClassifier(cascade_path)
                    print(f"Face Recognizer successfully loaded from: {trainer_path}")
                else:
                    self.face_recognizer = None
        except Exception as e:
            print(f"Face Recognizer initialization warning: {e}")
            self.face_recognizer = None

    def set_default_boundaries(self, width, height):
        """Set standard horizontal entry and exit boundaries."""
        self.frame_width = width
        self.frame_height = height
        entry_y = int(height * 0.42)
        exit_y = int(height * 0.58)
        self.entry_line = ((0, entry_y), (width, entry_y))
        self.exit_line = ((0, exit_y), (width, exit_y))

    def set_custom_boundaries(self, entry_p1, entry_p2, exit_p1, exit_p2):
        """Allow setting custom coordinate boundaries."""
        self.entry_line = (entry_p1, entry_p2)
        self.exit_line = (exit_p1, exit_p2)

    def get_metrics(self):
        """Return dict of all 6 required dashboard metrics."""
        return {
            "current_occupancy": self.current_occupancy,
            "known_inside": self.known_inside,
            "unknown_inside": self.unknown_inside,
            "total_entries": self.total_entries,
            "total_exits": self.total_exits,
            "peak_occupancy": self.peak_occupancy,
        }

    def get_latest_recognized_employee(self, max_age_sec=30.0):
        """Return the most recently seen KNOWN employee track within max_age_sec, or None."""
        now = time.time()
        known_tracks = [
            t for t in self.tracks.values()
            if t.person_type == "KNOWN"
            and t.person_id
            and t.person_id != "UNKNOWN"
            and (now - t.last_seen) <= max_age_sec
        ]
        if not known_tracks:
            return None
        latest = max(known_tracks, key=lambda t: t.last_seen)
        return {
            "employee_id": latest.person_id,
            "name": latest.person_name,
            "confidence": float(latest.confidence or 0.0),
        }

    def reconcile_occupancy(self, sync_with_tracks=False, persist=True):
        """
        Reconcile occupancy counters so invariants always hold:
        - current_occupancy == known_inside + unknown_inside
        - all counters >= 0
        - peak_occupancy >= current_occupancy
        Optionally reconciles known/unknown counts against active INSIDE tracks.
        """
        if sync_with_tracks and self.tracks:
            active_inside = [t for t in self.tracks.values() if t.state == "INSIDE" and t.has_entered]
            self.known_inside = sum(1 for t in active_inside if t.person_type == "KNOWN")
            self.unknown_inside = sum(1 for t in active_inside if t.person_type != "KNOWN")

        self.known_inside = max(0, int(self.known_inside))
        self.unknown_inside = max(0, int(self.unknown_inside))
        self.current_occupancy = max(0, self.known_inside + self.unknown_inside)
        self.peak_occupancy = max(int(self.peak_occupancy), self.current_occupancy)

        if persist:
            self.db.update_daily_summary(
                total_entries=self.total_entries,
                total_exits=self.total_exits,
                peak_occupancy=self.peak_occupancy,
                current_occupancy=self.current_occupancy,
                known_inside=self.known_inside,
                unknown_inside=self.unknown_inside,
            )
        return self.get_metrics()

    def _preprocess_gray_for_recognition(self, bgr_crop):
        """Convert crop to grayscale and apply low-light gamma + CLAHE normalization."""
        gray_raw = cv2.cvtColor(bgr_crop, cv2.COLOR_BGR2GRAY)
        is_low_light = float(np.mean(gray_raw)) < 75.0
        if is_low_light:
            inv_gamma = 1.0 / 1.6
            lut = np.array([((i / 255.0) ** inv_gamma) * 255 for i in range(256)], dtype=np.uint8)
            gray_raw = cv2.LUT(gray_raw, lut)
        gray_enhanced = self.clahe.apply(gray_raw)
        return gray_enhanced, is_low_light

    def _resolve_predicted_label(self, label, conf, max_conf=None):
        """Map an LBPH integer label via label_map.json to an employee record without hardcoding."""
        threshold = self.recognition_conf_threshold if max_conf is None else max_conf
        if conf >= threshold:
            return None
        emp_id = self.label_map.get(str(label))
        if not emp_id:
            return None
        emp = self.db.get_employee(emp_id)
        emp_name = emp["name"] if emp else emp_id
        return "KNOWN", emp_id, emp_name, float(conf)

    def _attempt_face_recognition(self, frame, bbox):
        """
        Attempt to identify a person face within the person bounding box.
        Uses full-face extraction across the person bounding box (avoiding fixed
        top-45% truncation that clips close-up faces), low-light gamma normalization,
        CLAHE preprocessing, and dynamic label_map.json.
        Returns (person_type, person_id, person_name, confidence).
        """
        if self.face_recognizer is None or self.face_cascade is None:
            return "UNKNOWN", "UNKNOWN", "Unknown Person", 0.0

        try:
            x1, y1, x2, y2 = map(int, bbox)
            fh_frame, fw_frame = frame.shape[:2]
            cx1 = max(0, x1)
            cy1 = max(0, y1)
            cx2 = min(fw_frame, x2)
            cy2 = min(fh_frame, y2)
            crop = frame[cy1:cy2, cx1:cx2]

            if crop.size == 0:
                return "UNKNOWN", "UNKNOWN", "Unknown Person", 0.0

            crop_h, crop_w = crop.shape[:2]
            gray, is_low_light = self._preprocess_gray_for_recognition(crop)

            min_neighbors = 3 if is_low_light else 4
            faces = self.face_cascade.detectMultiScale(
                gray, scaleFactor=1.1, minNeighbors=min_neighbors, minSize=(30, 30)
            )
            if len(faces) == 0 and min_neighbors > 3:
                faces = self.face_cascade.detectMultiScale(
                    gray, scaleFactor=1.1, minNeighbors=3, minSize=(30, 30)
                )

            if len(faces) > 0:
                # Prefer upper-region and larger faces, and return the best confidence match
                sorted_faces = sorted(
                    faces,
                    key=lambda f: (0 if (f[1] + f[3] * 0.5) <= crop_h * 0.70 else 1, -(f[2] * f[3])),
                )
                best_resolved = None
                for (fx, fy, fw, fh) in sorted_faces:
                    face_roi = gray[fy:fy + fh, fx:fx + fw]
                    face_roi = cv2.resize(face_roi, (200, 200))
                    face_roi = self.clahe.apply(face_roi)
                    label, conf = self.face_recognizer.predict(face_roi)

                    resolved = self._resolve_predicted_label(label, conf)
                    if resolved and (best_resolved is None or resolved[3] < best_resolved[3]):
                        best_resolved = resolved
                if best_resolved is not None:
                    return best_resolved

            # Fallback direct crop evaluation if Haar cascade missed due to angle/dimness.
            # Keep full crop for close-up upper-body boxes; focus on upper head region for tall full-body boxes.
            if len(faces) == 0:
                if crop_h > crop_w * 1.4:
                    upper_h = min(crop_h, max(int(crop_h * 0.55), int(crop_w * 1.1)))
                    fallback_gray = gray[:upper_h, :]
                else:
                    fallback_gray = gray
                direct_roi = cv2.resize(fallback_gray, (200, 200))
                direct_roi = self.clahe.apply(direct_roi)
                label, conf = self.face_recognizer.predict(direct_roi)
                resolved = self._resolve_predicted_label(label, conf, max_conf=105.0)
                if resolved:
                    return resolved

        except Exception:
            pass

        return "UNKNOWN", "UNKNOWN", "Unknown Person", 0.0

    def _recover_unassigned_tracks(self, assigned_boxes, unassigned_boxes):
        """
        Recover detections where ByteTrack did not assign box.id (box.id is None)
        using IoU association against active unmatched tracks, or assign synthetic IDs.
        """
        if not unassigned_boxes:
            return assigned_boxes

        assigned_ids = {tid for tid, _ in assigned_boxes}
        active_unmatched = {
            tid: t for tid, t in self.tracks.items()
            if tid not in assigned_ids and t.bbox is not None
        }

        recovered = list(assigned_boxes)
        for u_bbox in unassigned_boxes:
            best_tid = None
            best_iou = 0.35
            for tid, track in active_unmatched.items():
                iou_val = compute_iou(u_bbox, track.bbox)
                if iou_val > best_iou:
                    best_iou = iou_val
                    best_tid = tid

            if best_tid is not None:
                recovered.append((best_tid, u_bbox))
                del active_unmatched[best_tid]
            else:
                self._next_synthetic_id += 1
                recovered.append((self._next_synthetic_id, u_bbox))

        return recovered

    def save_pending_snapshot(self, frame, bbox, track_id):
        """Capture unknown visitor snapshot, save to reports/pending_snapshots, and raise security alert."""
        try:
            x1, y1, x2, y2 = [int(v) for v in bbox]
            h, w = frame.shape[:2]
            pad = 20
            crop = frame[max(0, y1 - pad):min(h, y2 + pad), max(0, x1 - pad):min(w, x2 + pad)]
            if crop.size == 0:
                crop = frame[max(0, y1):min(h, y2), max(0, x1):min(w, x2)]
            if crop.size == 0:
                return None

            timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"pending_track_{track_id}_{timestamp_str}.jpg"

            base_dir = os.path.dirname(os.path.abspath(__file__))
            dirs_to_save = [
                os.path.join(base_dir, "reports", "pending_snapshots"),
            ]
            saved_paths = []
            for d in dirs_to_save:
                try:
                    os.makedirs(d, exist_ok=True)
                    p = os.path.join(d, filename)
                    cv2.imwrite(p, crop)
                    saved_paths.append(p)
                except Exception:
                    pass

            primary_path = saved_paths[0] if saved_paths else filename
            if hasattr(self.db, "record_pending_snapshot"):
                self.db.record_pending_snapshot(track_id, primary_path)
            if hasattr(self.db, "record_security_alert"):
                self.db.record_security_alert(
                    alert_type="UNKNOWN_PERSON",
                    severity="MEDIUM",
                    message=f"Unknown visitor detected in premises (Track #{track_id})",
                    track_id=track_id,
                    snapshot_path=primary_path,
                )
            return primary_path
        except Exception:
            return None

    def _update_track_recognition(self, track, frame, bbox):
        """
        Perform multi-frame rolling recognition voting until vote threshold or max attempts.
        Upgrades occupancy & retroactively records attendance if confirmed after entry.
        """
        if track.person_type != "UNKNOWN" or track.face_attempts >= track.max_face_attempts:
            return

        track.face_attempts += 1
        p_type, p_id, p_name, conf = self._attempt_face_recognition(frame, bbox)
        if p_type == "KNOWN":
            if frame is not None and getattr(frame, "size", 0) > 0 and bbox is not None:
                x1, y1, x2, y2 = [int(v) for v in bbox]
                fh_f, fw_f = frame.shape[:2]
                crop = frame[max(0, y1) : min(fh_f, y2), max(0, x1) : min(fw_f, x2)]
                is_live, liveness_score, liveness_reason = check_face_liveness(
                    crop, motion_history=track.history
                )
                track.liveness_score = liveness_score
                if not is_live:
                    if not getattr(track, "spoof_alerted", False):
                        track.spoof_alerted = True
                        snap_path = self.save_pending_snapshot(frame, bbox, track.track_id)
                        if hasattr(self.db, "record_security_alert"):
                            try:
                                self.db.record_security_alert(
                                    alert_type="SPOOF_ATTEMPT",
                                    severity="CRITICAL",
                                    message=f"Potential spoofing attack blocked for {p_id} (Track #{track.track_id})",
                                    track_id=track.track_id,
                                    details=f"Liveness score {liveness_score:.2f}: {liveness_reason}",
                                    snapshot_path=snap_path,
                                )
                            except Exception:
                                pass
                    return

            track.face_votes.append((p_id, p_name, conf))

            vote_counts = Counter(v[0] for v in track.face_votes)
            if len(vote_counts) > 1 and not getattr(track, "multiple_id_alerted", False):
                track.multiple_id_alerted = True
                if hasattr(self.db, "record_security_alert"):
                    try:
                        self.db.record_security_alert(
                            alert_type="MULTIPLE_ID",
                            severity="HIGH",
                            message=f"Conflicting face identities detected on Track #{track.track_id}",
                            track_id=track.track_id,
                            details=f"Candidate IDs: {', '.join(sorted(vote_counts.keys()))}",
                        )
                    except Exception:
                        pass

            best_id, best_count = vote_counts.most_common(1)[0]

            if best_count >= self.recognition_vote_threshold:
                matching_votes = [v for v in track.face_votes if v[0] == best_id]
                best_name = matching_votes[-1][1]
                avg_conf = sum(v[2] for v in matching_votes) / len(matching_votes)

                # Flag simultaneous duplicate identity across distinct active tracks
                if not getattr(track, "multiple_id_alerted", False):
                    dup_tracks = [
                        t.track_id
                        for t in self.tracks.values()
                        if t.track_id != track.track_id
                        and t.person_type == "KNOWN"
                        and t.person_id == best_id
                    ]
                    if dup_tracks and hasattr(self.db, "record_security_alert"):
                        track.multiple_id_alerted = True
                        try:
                            self.db.record_security_alert(
                                alert_type="MULTIPLE_ID",
                                severity="HIGH",
                                message=f"Duplicate identity {best_id} ({best_name}) on multiple tracks",
                                track_id=track.track_id,
                                details=f"Tracks claiming {best_id}: #{track.track_id}, " + ", ".join(f"#{tid}" for tid in dup_tracks),
                            )
                        except Exception:
                            pass

                was_inside = (track.state == "INSIDE" and track.has_entered)
                track.person_type = "KNOWN"
                track.person_id = best_id
                track.person_name = best_name
                track.confidence = avg_conf
                track.face_checked = True

                if was_inside:
                    self.unknown_inside = max(0, self.unknown_inside - 1)
                    self.known_inside += 1
                    self.reconcile_occupancy(persist=True)
                    try:
                        self.db.upgrade_entry_event_identity(
                            track_id=track.track_id,
                            person_id=best_id,
                            person_name=best_name,
                            confidence=avg_conf,
                        )
                    except Exception:
                        pass
        elif track.face_attempts >= track.max_face_attempts:
            track.face_checked = True

    def process_frame(self, frame, custom_timestamp=None):
        """
        Process a single video/camera frame:
        1. Run YOLOv8 detection + ByteTrack tracking.
        2. Recover unassigned boxes (box.id is None) via IoU association.
        3. Update trajectories and run multi-frame face recognition voting.
        4. Detect boundary line crossings (supporting simultaneous multi-person crossings).
        5. Update occupancy counters, reconcile state, and persist events to the database.
        6. Return annotated frame with overlay HUD and bounding boxes.
        """
        h, w = frame.shape[:2]
        if self.entry_line is None or self.frame_width != w or self.frame_height != h:
            self.set_default_boundaries(w, h)

        curr_time = custom_timestamp or time.time()

        results = self.model.track(
            source=frame,
            persist=True,
            tracker="bytetrack.yaml",
            classes=[0],
            conf=0.35,
            iou=0.5,
            imgsz=480,
            verbose=False,
        )

        crossing_events_this_frame = []
        assigned_boxes = []
        unassigned_boxes = []

        if results and len(results) > 0 and results[0].boxes is not None:
            for box in results[0].boxes:
                cls = int(box.cls[0]) if box.cls is not None else 0
                if cls != 0:
                    continue

                x1, y1, x2, y2 = map(int, box.xyxy[0])
                if box.id is not None:
                    assigned_boxes.append((int(box.id[0]), (x1, y1, x2, y2)))
                else:
                    unassigned_boxes.append((x1, y1, x2, y2))

        all_tracks_in_frame = self._recover_unassigned_tracks(assigned_boxes, unassigned_boxes)

        for track_id, (x1, y1, x2, y2) in all_tracks_in_frame:
            # Use bounding-box center rather than y2 so close/upper-body webcam views
            # do not pin the tracked anchor to the bottom edge of the frame.
            pos = ((x1 + x2) // 2, (y1 + y2) // 2)

            if track_id not in self.tracks:
                self.tracks[track_id] = TrackState(track_id, pos, timestamp=curr_time)

            track = self.tracks[track_id]
            prev_pos = track.anchor_pos if hasattr(track, "anchor_pos") else (track.history[-1] if len(track.history) > 0 else pos)
            track.update_position(pos, bbox=(x1, y1, x2, y2), timestamp=curr_time)

            self._update_track_recognition(track, frame, (x1, y1, x2, y2))

            event = self._evaluate_crossing(track, prev_pos, pos, curr_time)
            if event:
                crossing_events_this_frame.append(event)
                track.anchor_pos = pos
            elif self._should_advance_anchor(track, pos):
                track.anchor_pos = pos

            # Only flag UNKNOWN_PERSON after giving multi-frame voting a chance to confirm KNOWN
            # (or immediately if they already crossed a boundary while still UNKNOWN).
            should_save_unknown = (
                track.person_type == "UNKNOWN"
                and not track.snapshot_saved
                and track.bbox
                and (
                    track.face_checked
                    or event is not None
                    or (track.face_attempts >= self.recognition_vote_threshold and len(track.face_votes) == 0)
                )
            )
            if should_save_unknown:
                self.save_pending_snapshot(frame, track.bbox, track.track_id)
                track.snapshot_saved = True

        # Clean up stale tracks not seen for > 30 seconds
        stale_ids = [tid for tid, t in self.tracks.items() if curr_time - t.last_seen > 30.0]
        for tid in stale_ids:
            del self.tracks[tid]

        annotated_frame = self.draw_dashboard_overlay(frame, crossing_events_this_frame, curr_time)
        return annotated_frame, crossing_events_this_frame

    def _should_advance_anchor(self, track, pos):
        """
        Hold the pre-crossing anchor steady while pos is inside a boundary hysteresis
        zone or below min_displacement_px so multi-frame slow crossings still fire.
        """
        ay = track.anchor_pos[1]
        py = pos[1]
        if abs(py - ay) < self.min_displacement_px:
            return False

        entry_y = self.entry_line[0][1] if self.entry_line else int(self.frame_height * 0.42)
        exit_y = self.exit_line[0][1] if self.exit_line else int(self.frame_height * 0.58)

        if not track.has_entered and ay <= entry_y and entry_y < py < entry_y + self.hysteresis_px:
            return False

        if not track.has_exited and ay >= exit_y and exit_y - self.hysteresis_px < py < exit_y:
            return False

        return True

    def _evaluate_crossing(self, track, prev_pos, curr_pos, curr_time):
        """
        Evaluate whether a track crossed the entry or exit boundary.
        Enforces hysteresis thresholds, anti-jitter displacement guard,
        anti-duplicate state machine, and cooldown timers.
        """
        if prev_pos == curr_pos:
            return None

        # Anti-jitter protection: suppress sub-threshold micro-movements
        if abs(curr_pos[1] - prev_pos[1]) < self.min_displacement_px:
            return None

        # Check cooldown to prevent line-hovering jitter duplicates
        if curr_time - track.last_crossing_time < self.crossing_cooldown_seconds:
            return None

        # -------------------------------------------------------------
        # 1. EVALUATE ENTRY BOUNDARY CROSSING (with hysteresis)
        # -------------------------------------------------------------
        if intersect(prev_pos, curr_pos, self.entry_line[0], self.entry_line[1]):
            entry_y = self.entry_line[0][1]
            if prev_pos[1] <= entry_y and curr_pos[1] >= entry_y + self.hysteresis_px:
                if not track.has_entered:
                    track.state = "INSIDE"
                    track.has_entered = True
                    track.has_exited = False
                    track.last_crossing_time = curr_time

                    self.total_entries += 1
                    if track.person_type == "KNOWN":
                        self.known_inside += 1
                    else:
                        self.unknown_inside += 1
                    self.reconcile_occupancy(persist=False)

                    warn_threshold = max(1, int(self.capacity_limit * 0.8))
                    if self.current_occupancy >= warn_threshold and self.current_occupancy > self._last_capacity_alert_occ:
                        self._last_capacity_alert_occ = self.current_occupancy
                        if hasattr(self.db, "record_security_alert"):
                            if self.current_occupancy > self.capacity_limit:
                                sev = "CRITICAL"
                            elif self.current_occupancy == self.capacity_limit:
                                sev = "HIGH"
                            else:
                                sev = "MEDIUM"
                            self.db.record_security_alert(
                                alert_type="CAPACITY_WARNING",
                                severity=sev,
                                message=f"Occupancy threshold alert: {self.current_occupancy}/{self.capacity_limit}",
                                track_id=track.track_id,
                                details=f"Current occupancy {self.current_occupancy} against capacity limit {self.capacity_limit}",
                            )

                    self.db.record_occupancy_event(
                        track_id=track.track_id,
                        person_type=track.person_type,
                        person_id=track.person_id,
                        person_name=track.person_name,
                        event_type="ENTRY",
                        current_occupancy=self.current_occupancy,
                        confidence=track.confidence,
                    )
                    if track.person_type == "KNOWN" and track.person_id and track.person_id != "UNKNOWN":
                        try:
                            self.db.mark_attendance(track.person_id)
                        except Exception:
                            pass
                    self.reconcile_occupancy(persist=True)

                    event_info = {
                        "track_id": track.track_id,
                        "event_type": "ENTRY",
                        "person_type": track.person_type,
                        "person_id": track.person_id,
                        "person_name": track.person_name,
                        "current_occupancy": self.current_occupancy,
                        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    }
                    self.recent_events.append(event_info)
                    self.latest_crossing_banner = f"+1 ENTRY: #{track.track_id} ({track.person_name})"
                    self.banner_expiry_time = curr_time + 2.5
                    return event_info

        # -------------------------------------------------------------
        # 2. EVALUATE EXIT BOUNDARY CROSSING (with hysteresis)
        # -------------------------------------------------------------
        if intersect(prev_pos, curr_pos, self.exit_line[0], self.exit_line[1]):
            exit_y = self.exit_line[0][1]
            is_exit_direction = prev_pos[1] >= exit_y and curr_pos[1] <= exit_y - self.hysteresis_px

            if is_exit_direction and not track.has_exited:
                track.state = "OUTSIDE"
                track.has_exited = True
                track.has_entered = False
                track.last_crossing_time = curr_time

                self.total_exits += 1
                if track.person_type == "KNOWN":
                    self.known_inside = max(0, self.known_inside - 1)
                else:
                    self.unknown_inside = max(0, self.unknown_inside - 1)
                self.reconcile_occupancy(persist=False)

                self.db.record_occupancy_event(
                    track_id=track.track_id,
                    person_type=track.person_type,
                    person_id=track.person_id,
                    person_name=track.person_name,
                    event_type="EXIT",
                    current_occupancy=self.current_occupancy,
                    confidence=track.confidence,
                )
                self.reconcile_occupancy(persist=True)

                event_info = {
                    "track_id": track.track_id,
                    "event_type": "EXIT",
                    "person_type": track.person_type,
                    "person_id": track.person_id,
                    "person_name": track.person_name,
                    "current_occupancy": self.current_occupancy,
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                }
                self.recent_events.append(event_info)
                self.latest_crossing_banner = f"-1 EXIT: #{track.track_id} ({track.person_name})"
                self.banner_expiry_time = curr_time + 2.5
                return event_info

        return None

    def draw_dashboard_overlay(self, frame, crossing_events, curr_time):
        """
        Draw visual boundary lines, bounding boxes, labels, trajectory trails,
        crossing flash banners, and HUD metrics panel directly on the video frame.
        """
        annotated = frame.copy()
        h, w = annotated.shape[:2]

        # 1. Draw Entry Boundary Line (Vibrant Green)
        p1_entry, p2_entry = self.entry_line
        cv2.line(annotated, p1_entry, p2_entry, (0, 220, 0), 3)
        cv2.putText(
            annotated,
            "--- ENTRY BOUNDARY (INFLOW) --->",
            (20, p1_entry[1] - 8),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            (0, 255, 0),
            2,
            cv2.LINE_AA,
        )

        # 2. Draw Exit Boundary Line (Vibrant Red/Crimson)
        p1_exit, p2_exit = self.exit_line
        cv2.line(annotated, p1_exit, p2_exit, (0, 0, 230), 3)
        cv2.putText(
            annotated,
            "<--- EXIT BOUNDARY (OUTFLOW) ---",
            (20, p1_exit[1] + 24),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            (0, 0, 255),
            2,
            cv2.LINE_AA,
        )

        # 3. Draw Trajectories and Track Bounding Boxes
        for tid, track in self.tracks.items():
            if curr_time - track.last_seen > 1.5:
                continue

            pts = list(track.history)
            for i in range(1, len(pts)):
                cv2.line(annotated, pts[i - 1], pts[i], (0, 255, 255), 2)

            if track.bbox is not None:
                x1, y1, x2, y2 = track.bbox
                is_known = (track.person_type == "KNOWN")
                box_color = (0, 200, 0) if is_known else (255, 140, 0)

                cv2.rectangle(annotated, (x1, y1), (x2, y2), box_color, 2)

                status_tag = "INSIDE" if track.state == "INSIDE" else "OUTSIDE"
                label = f"#{tid} {track.person_name} [{status_tag}]"

                (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
                cv2.rectangle(
                    annotated,
                    (x1, max(0, y1 - 22)),
                    (x1 + tw + 8, y1),
                    box_color,
                    -1,
                )
                cv2.putText(
                    annotated,
                    label,
                    (x1 + 4, y1 - 6),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (255, 255, 255),
                    1,
                    cv2.LINE_AA,
                )

        # 4. Top Real-Time HUD Overlay (Semi-transparent banner)
        hud_overlay = annotated.copy()
        hud_h = 55
        cv2.rectangle(hud_overlay, (0, 0), (w, hud_h), (20, 24, 30), -1)
        cv2.addWeighted(hud_overlay, 0.75, annotated, 0.25, 0, annotated)

        hud_text = (
            f"OCCUPANCY: {self.current_occupancy}   |   "
            f"KNOWN: {self.known_inside}   |   "
            f"UNKNOWN: {self.unknown_inside}   |   "
            f"ENTRIES: {self.total_entries}   |   "
            f"EXITS: {self.total_exits}   |   "
            f"PEAK: {self.peak_occupancy}"
        )
        cv2.putText(
            annotated,
            hud_text,
            (15, 35),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.62,
            (255, 255, 255),
            2,
            cv2.LINE_AA,
        )

        # 5. Crossing Event Notification Banner (if recent)
        if self.latest_crossing_banner and curr_time < self.banner_expiry_time:
            banner_text = self.latest_crossing_banner
            is_entry_banner = "+1" in banner_text
            banner_bg = (0, 160, 0) if is_entry_banner else (0, 0, 200)

            (bw, bh), _ = cv2.getTextSize(banner_text, cv2.FONT_HERSHEY_SIMPLEX, 0.75, 2)
            bx = (w - bw) // 2
            by = h - 35
            cv2.rectangle(annotated, (bx - 12, by - bh - 8), (bx + bw + 12, by + 8), banner_bg, -1)
            cv2.putText(
                annotated,
                banner_text,
                (bx, by),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.75,
                (255, 255, 255),
                2,
                cv2.LINE_AA,
            )

        return annotated

    def reset_counts(self):
        """Reset all counters and clear active tracks."""
        self.current_occupancy = 0
        self.known_inside = 0
        self.unknown_inside = 0
        self.total_entries = 0
        self.total_exits = 0
        self.peak_occupancy = 0
        self.tracks.clear()
        self.recent_events.clear()
        self.db.reset_today_counts()
