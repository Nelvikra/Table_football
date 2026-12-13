"""Main entry point for ball tracking (supports interactive and headless systemd modes)."""

import argparse
from pathlib import Path
import time
import cv2

from camera_handler import CameraHandler
from ball_detector_calibration import (
    calculateProjectionMatrix,
    load_calibration,
    save_calibration,
)
from ball_detector import detect_ball
from output import close_i2c, get_status, output_position, reset_score, reset_state
from mqtt_bridge import TrackingMQTTBridge

DEFAULT_CALIBRATION_PATH = Path(__file__).resolve().parent / "calibration.json"
DEFAULT_IMAGE_PATH = Path(__file__).resolve().parent / "Resources" / "2026-06-08_384x216_rawframe_only_ball.png"


def _parse_args():
    parser = argparse.ArgumentParser(description="Table Football Ball Tracking")
    parser.add_argument("--headless", action="store_true", help="Run continuously without prompts or GUI")
    parser.add_argument("--camera", choices=("picam", "usb", "image"), default=None)
    parser.add_argument("--image", default=str(DEFAULT_IMAGE_PATH), help="Path for test image mode")
    parser.add_argument("--calibration", default=str(DEFAULT_CALIBRATION_PATH), help="Calibration JSON path")
    parser.add_argument("--recalibrate", action="store_true", help="Ignore saved calibration and recompute")
    parser.add_argument("--field-length", type=int, default=1200, help="Inner field length in mm")
    parser.add_argument("--field-width", type=int, default=680, help="Inner field width in mm")
    parser.add_argument("--mqtt-host", default="localhost", help="Local MQTT broker host")
    parser.add_argument("--mqtt-port", type=int, default=1883, help="Local MQTT broker port")
    parser.add_argument("--no-mqtt", action="store_true", help="Disable local MQTT telemetry/reset bridge")
    parser.add_argument("--verbose", action="store_true", help="Print per-frame debug logs")
    return parser.parse_args()


def _select_interactive():
    print("=" * 50)
    print("Ball Tracking System")
    print("=" * 50)
    print("\nSelect camera type:")
    print("  1. USB Camera")
    print("  2. PiCamera (Raspberry Pi)")
    print("  3. Test Image (for development)")

    cam_choice = input("\nEnter choice (1/2/3): ").strip()
    cam_map = {"1": "usb", "2": "picam", "3": "image"}
    cam_type = cam_map.get(cam_choice)
    image_path = None
    if cam_type == "image":
        raw = input(f"Enter image path (default: {DEFAULT_IMAGE_PATH.name}): ").strip()
        image_path = raw if raw else str(DEFAULT_IMAGE_PATH)

    print("\nOptions:")
    print("  1. Capture single frame only")
    print("  2. Capture continuous frames")
    print("  3. Capture limited frames (e.g., 100 frames)")
    mode_choice = input("\nSelect option (1/2/3): ").strip()
    num_frames = None
    if mode_choice == "3":
        try:
            num_frames = int(input("Enter number of frames to capture: "))
        except ValueError:
            num_frames = 100

    return cam_type, image_path, mode_choice, num_frames


def main():
    args = _parse_args()
    field_size_mm = (args.field_length, args.field_width)

    if args.headless:
        cam_type = args.camera or "picam"
        image_path = args.image
        mode = "2"
        num_frames = None
    elif args.camera:
        cam_type = args.camera
        image_path = args.image
        mode = "2"
        num_frames = None
    else:
        cam_type, image_path, mode, num_frames = _select_interactive()
        if not cam_type:
            print("Invalid choice. Exiting.")
            return

    camera = CameraHandler(
        camera_type=cam_type,
        frame_width=384,
        frame_height=216,
        image_path=image_path,
    )
    if not camera.initialize():
        print("Failed to initialize camera")
        return

    bridge = None
    if not args.no_mqtt:
        bridge = TrackingMQTTBridge(
            host=args.mqtt_host,
            port=args.mqtt_port,
            on_reset_score=reset_score,
            on_reset_state=reset_state,
        )
        bridge.start()

    try:
        P = None
        if not args.recalibrate:
            P, saved_size = load_calibration(args.calibration)
            if P is not None:
                field_size_mm = saved_size
                print(f"[TRACKING] Loaded calibration from {args.calibration} ({field_size_mm})")

        if P is None:
            rawframe_hsv = camera.captureHSV()
            rawframe_bgr = camera.captureBGR()
            P = calculateProjectionMatrix(
                rawframe_hsv,
                rawframe_bgr,
                fieldSize_mm=field_size_mm,
                interactive=not args.headless,
            )
            save_calibration(args.calibration, P, field_size_mm)
            print(f"[TRACKING] Saved calibration to {args.calibration}")

        if mode == "1":
            rawframe_hsv = camera.captureHSV()
            ballpos_mm = detect_ball(rawframe_hsv, P, fieldSize_mm=field_size_mm)
            output_position(ballpos_mm, fieldSize_mm=field_size_mm, verbose=True)
            if not args.headless:
                cv2.waitKey(0)
        else:
            print("[TRACKING] Running continuous tracking loop...")
            frame_count = 0
            window_frames = 0
            last_report = time.monotonic()

            while True:
                if num_frames is not None and frame_count >= num_frames:
                    break

                rawframe_hsv = camera.captureHSV()
                if rawframe_hsv is None:
                    time.sleep(0.01)
                    continue

                ballpos_mm = detect_ball(rawframe_hsv, P, fieldSize_mm=field_size_mm)
                output_position(ballpos_mm, fieldSize_mm=field_size_mm, verbose=args.verbose)

                frame_count += 1
                window_frames += 1

                if not args.headless:
                    cv2.waitKey(1)

                now = time.monotonic()
                elapsed = now - last_report
                if elapsed >= 1.0:
                    fps = window_frames / elapsed
                    if bridge is not None:
                        status = get_status()
                        status["fps"] = round(fps, 1)
                        status["calibrated"] = True
                        bridge.publish_status(status)
                    if args.verbose:
                        print(f"[TRACKING] FPS: {fps:.1f}")
                    window_frames = 0
                    last_report = now

    except KeyboardInterrupt:
        print("[TRACKING] Stopping...")
    finally:
        if bridge is not None:
            bridge.stop()
        close_i2c()
        camera.release()
        if not args.headless:
            cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
