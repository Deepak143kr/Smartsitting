# Methodology and limitations

SmartSitting uses landmark detectors as measurement inputs only. All application states and scores are deterministic rules; the project does not train a posture or fatigue classifier.

## Upper-Body Slouch Detection

The Pose Landmarker contributes five normalized landmarks: nose, left/right ear, and left/right shoulder. Each must have visibility of at least 0.5. Missing or weak landmarks return `UNKNOWN`; this state is not assigned a score and does not trigger a posture alert.

For each valid frame:

- Shoulder midpoint and shoulder width are computed from the two shoulder points.
- Head center is the midpoint between ears.
- Forward displacement uses the MediaPipe z-depth difference between the nose and shoulder midpoint divided by shoulder width (MediaPipe normalized z decreases for landmarks closer to the camera).
- Lateral head displacement is the nose's horizontal offset from the shoulder midpoint divided by shoulder width.
- Head/shoulder vertical relationship is the shoulder-to-ear-midpoint vertical gap divided by shoulder width.
- Head tilt and shoulder alignment are line angles relative to image horizontal, normalized modulo 180 degrees so reversed left/right image ordering does not introduce a 180-degree jump. Calibration averages these orientations circularly to avoid wraparound errors.

Calibration asks the user to sit comfortably upright and averages each geometric measurement from 30 valid frames. The baseline posture score is 100. For the live frame, absolute deviations from that personal baseline are calculated. Small variations inside the tolerances remain 100. Tolerances are 0.06 normalized shoulder widths for forward and lateral offsets, 0.03 shoulder widths for vertical relationship, and 8 degrees for each angle.

For each measurement, deviation severity is zero inside tolerance and increases gradually to 1 at the listed full-penalty deviation:

```text
severity(delta, tolerance, full_penalty_at) =
    clamp((delta - tolerance) / (full_penalty_at - tolerance), 0, 1)

forward severity:        tolerance 0.06, full penalty at 0.25
vertical severity:       tolerance 0.03, full penalty at 0.25
lateral severity:        tolerance 0.06, full penalty at 0.30
shoulder/head severity:  tolerance 8 degrees, full penalty at 45 degrees

penalty = 40*forward_severity + 30*vertical_severity
        + 12*lateral_severity^2 + 10*shoulder_severity^2
        + 8*head_severity^2
raw_score = clamp(round(100 - penalty), 0, 100)
```

Forward-head and vertical changes use linear penalties so those posture deviations reduce the score earlier; lateral and angle components use squared penalties to soften small deviations. `FORWARD_HEAD` is reported when the calibrated forward-depth deviation exceeds 0.08 shoulder widths (the scoring tolerance is 0.06). The raw score penalty is about 4 points at that onset and about 13 points at a deviation of 0.12. `SLOUCHING` is reported when the head-to-shoulder gap decreases beyond twice the vertical tolerance. The displayed score is a time-smoothed version of the raw score using a one-second exponential time constant (`alpha = 1 - exp(-frame_interval / 1 second)`). This reduces single-frame landmark jitter while allowing sustained posture changes to affect the score gradually. The personal calibration sets the reference; the weighted formula determines the deviation score.

`FORWARD_HEAD`, `SHOULDER_TILT`, `SLOUCHING`, and `SLIGHTLY_POOR` are selected using the corresponding larger geometric deviations; `GOOD` means the evaluated deviations remain within tolerance. The score is an engineering indicator. It does not evaluate hips, legs, or the complete spine.

## Eye behaviour

The Face Landmarker provides the six eye contour points for each eye. For ordered points `p1...p6`, where `p1` and `p4` are horizontal corners:

```text
EAR = (distance(p2,p6) + distance(p3,p5)) / (2 * distance(p1,p4))
```

The browser samples frames at up to 10 FPS, allowing one frame to be in flight at a time so slow processing does not build a stale frame queue. A single low-EAR sample starts a closure. It is counted once when the eyes reopen if the measured closure lasted at least 0.06 seconds and no more than 1 second; shorter dips are ignored. A closure lasting at least 2 seconds is recorded once as a prolonged closure, not repeatedly counted as blinks. The system reports current state, blink count, blink events in the rolling 60-second window, interval between blinks, closure duration, and continuous detected-open duration. Missing face landmarks produce `UNKNOWN`.

The Eye Fatigue Risk Indicator uses recent blink rate, prolonged closures, and session duration: `HIGH` at or below 8 blinks/minute or for a prolonged closure; `MEDIUM` at or below 15 blinks/minute or after 45 minutes; otherwise `LOW`. With insufficient observations it reports `UNKNOWN`. The thresholds are project rules, not diagnostic criteria. Eye landmarks do not determine gaze direction.

## Approximate screen distance

The estimator uses the centers of the two iris landmark groups to get an observed pixel separation. It assumes an interpupillary distance (IPD) of 6.3 cm. Without a camera calibration:

```text
focal_length_pixels = image_width / (2 * tan(horizontal_FOV / 2))
distance_cm = focal_length_pixels * assumed_IPD_cm / iris_separation_pixels
```

The project default horizontal field of view is 60 degrees. For camera-specific calibration, the user supplies a measured distance from the camera lens to the face; 30 valid iris separations are collected, their median is used, and a per-camera focal scale is persisted:

```text
calibrated_focal_scale = median_iris_separation_px * known_distance_cm
                        / assumed_IPD_cm
```

The statuses use engineering defaults: `TOO_CLOSE` below 40 cm, `WARNING` below the configurable 55 cm boundary, and `SAFE` at or above that boundary. These are not medical or source-validated thresholds. Eye/iris position, gaze, camera cropping, lens distortion, FOV, face angle, resolution, and generic IPD assumptions all affect the estimate. A camera-specific calibration can improve consistency but does not turn it into a precise physical measurement.

## Alerts and persistence

Posture, eye, and distance conditions must persist for configured durations and pass one central per-category cooldown before an alert is raised. Break alerts are suggestions and do not stop monitoring. Metrics are sampled every 30 seconds; session finalization saves the aggregate summary. Raw frames are not persisted.

## Sources and interpretation

**Source-backed ergonomic context**

- [CCOHS: Office ergonomics — positioning the monitor](https://www.ccohs.ca/oshanswers/ergonomics/office/monitor_positioning.html) discusses monitor viewing angle and distance and explicitly describes recommendations as guidelines to be adapted to a person's situation.
- [OSHA: Computer workstation eTool](https://www.osha.gov/etools/computer-workstations) provides workstation setup guidance, including monitor positioning. It does not validate SmartSitting's states or score.

**Source for human IPD variability**

- N. A. Dodgson, “Variation and extrema of human interpupillary distance,” *Stereoscopic Displays and Virtual Reality Systems XI*, Proc. SPIE 5291 (2004), pp. 36–46. [doi:10.1117/12.529999](https://doi.org/10.1117/12.529999). The use of a single 6.3 cm value is a simplifying generic assumption, not an individualized measurement.

**Camera and detector references**

- [OpenCV camera calibration documentation](https://docs.opencv.org/4.x/dc/dbb/tutorial_py_calibration.html) explains camera intrinsics and lens distortion; SmartSitting does not perform a full checkerboard intrinsic calibration.
- [MDN `MediaDeviceInfo`](https://developer.mozilla.org/en-US/docs/Web/API/MediaDeviceInfo) documents browser device IDs and labels. Labels may be unavailable until permission is granted; the user must explicitly confirm built-in or external camera type.
- [MediaPipe Pose Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker) and [Face Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker) document the official task APIs. SmartSitting uses the bundled official task model files only as landmark detectors.

**Engineering choices vs. evidence:** the 60-degree default FOV, 6.3 cm IPD, posture tolerances, posture score weights, blink thresholds, fatigue rules, 40/55 cm boundaries, and alert durations are implementation choices. None of the cited references validates SmartSitting's specific scoring thresholds, accuracy, or medical suitability. No accuracy percentage is claimed; no measurement study has been performed.

## Known limitations

- Distance is approximate and depends on camera characteristics and calibration.
- Posture analysis covers the head, neck-related geometry, and shoulders only; it does not measure the whole spine.
- Poor lighting, occlusion, camera angle, facial movement, and tracking failures can make landmarks unavailable or imprecise.
- Generic facial-size assumptions introduce distance error.
- Eye fatigue risk is behavioural and is not a medical diagnosis; no gaze direction is inferred.
- The application is designed for one visible user. More than one detected person suppresses analysis and produces a prompt.
