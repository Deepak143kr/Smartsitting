/**
 * @typedef {Object} PostureData
 * @property {string} status - PostureStatus: GOOD | SLIGHTLY_POOR | FORWARD_HEAD | SHOULDER_TILT | SLOUCHING | UNKNOWN
 * @property {number} score - 0-100 posture score
 * @property {number} shoulder_angle - degrees
 * @property {number} head_tilt - degrees lateral tilt
 * @property {number} forward_head_offset - normalized offset
 * @property {boolean} calibrated - whether baseline calibration is done
 */

/**
 * @typedef {Object} EyeData
 * @property {number} left_ear - left eye aspect ratio
 * @property {number} right_ear - right eye aspect ratio
 * @property {number} avg_ear - average EAR
 * @property {number} blink_count - total blinks this session
 * @property {number} blink_rate - blinks per minute (last 60s)
 * @property {string} fatigue_risk - LOW | MEDIUM | HIGH
 * @property {boolean} prolonged_closure - currently closed for extended time
 */

/**
 * @typedef {Object} DistanceData
 * @property {number|null} distance_cm - estimated distance in cm
 * @property {string} status - SAFE | WARNING | TOO_CLOSE | UNKNOWN
 * @property {number} too_close_duration_sec - seconds spent too close this session
 * @property {number|null} min_distance_cm
 * @property {number|null} max_distance_cm
 * @property {number|null} avg_distance_cm
 */

/**
 * @typedef {Object} MonitoringFrame
 * @property {string} timestamp - ISO timestamp
 * @property {boolean} face_detected
 * @property {boolean} pose_detected
 * @property {boolean} multiple_faces
 * @property {PostureData|null} posture
 * @property {EyeData|null} eye
 * @property {DistanceData|null} distance
 * @property {number} wellness_score - 0-100 overall score
 * @property {string} wellness_classification - GOOD | ATTENTION | TAKE_ACTION
 * @property {AlertData[]} active_alerts
 * @property {string[]} recommendations
 */

/**
 * @typedef {Object} SessionData
 * @property {string} id
 * @property {string} start_time - ISO timestamp
 * @property {string|null} end_time - ISO timestamp
 * @property {number} duration_sec
 * @property {number} avg_posture_score
 * @property {number} avg_blink_rate
 * @property {number} avg_distance_cm
 * @property {number} alert_count
 */

/**
 * @typedef {Object} AlertData
 * @property {string} id
 * @property {string} type - alert type key
 * @property {string} message - human readable message
 * @property {string} severity - LOW | MEDIUM | HIGH
 * @property {string} timestamp - ISO timestamp
 * @property {boolean} dismissed
 */

/**
 * @typedef {Object} AnalyticsData
 * @property {string} period - today | weekly | monthly
 * @property {Object} posture
 * @property {number} posture.avg_score
 * @property {number} posture.good_percentage
 * @property {number} posture.poor_duration_sec
 * @property {number} posture.warning_count
 * @property {Array<{time: string, score: number}>} posture.time_series
 * @property {Object} eye
 * @property {number} eye.avg_blink_rate
 * @property {number} eye.fatigue_risk_count
 * @property {number} eye.prolonged_closure_count
 * @property {Array<{session: string, blink_rate: number}>} eye.time_series
 * @property {Object} distance
 * @property {number} distance.avg_distance_cm
 * @property {number} distance.too_close_duration_sec
 * @property {number} distance.min_distance_cm
 * @property {number} distance.max_distance_cm
 * @property {Array<{range: string, count: number}>} distance.distribution
 * @property {Object} sessions
 * @property {number} sessions.total_count
 * @property {number} sessions.total_duration_sec
 * @property {number} sessions.avg_duration_sec
 * @property {SessionData[]} sessions.list
 */

/**
 * @typedef {'today' | 'weekly' | 'monthly'} AnalyticsPeriod
 */

export {}
