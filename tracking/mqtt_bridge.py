"""Optional local MQTT bridge for tracking telemetry and server score-reset sync."""

import json
import time

try:
    import paho.mqtt.client as mqtt
    _MQTT_AVAILABLE = True
except ImportError:
    _MQTT_AVAILABLE = False


class TrackingMQTTBridge:
    def __init__(
        self,
        host: str = "localhost",
        port: int = 1883,
        table_id: int = 1,
        on_reset_score=None,
        on_reset_state=None,
    ):
        self.host = host
        self.port = port
        self.table_id = table_id
        self.on_reset_score = on_reset_score
        self.on_reset_state = on_reset_state
        self._client = None
        self._connected = False

    def start(self) -> bool:
        if not _MQTT_AVAILABLE:
            return False

        client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id="table-football-tracking",
            clean_session=True,
        )
        client.on_connect = self._on_connect
        client.on_disconnect = self._on_disconnect
        client.on_message = self._on_message
        client.reconnect_delay_set(min_delay=1, max_delay=15)

        try:
            client.connect_async(self.host, self.port, keepalive=30)
            client.loop_start()
            self._client = client
            return True
        except OSError:
            return False

    def stop(self) -> None:
        if self._client is not None:
            try:
                self._client.loop_stop()
                self._client.disconnect()
            except Exception:
                pass
            self._client = None
            self._connected = False

    def publish_status(self, status: dict) -> None:
        if not self._connected or self._client is None:
            return
        payload = {"v": 1, "ts": int(time.time() * 1000), **status}
        self._client.publish(
            "tablefootball/tracking/status",
            json.dumps(payload, separators=(",", ":")),
            qos=0,
        )

    def _on_connect(self, client, _userdata, _flags, rc, _properties=None) -> None:
        if rc == 0:
            self._connected = True
            client.subscribe("tablefootball/tracking/cmd", qos=1)
            client.subscribe(f"tablefootball/table/{self.table_id}/sync", qos=1)

    def _on_disconnect(self, _client, _userdata, _flags, _rc, _properties=None) -> None:
        self._connected = False

    def _on_message(self, _client, _userdata, msg) -> None:
        try:
            payload = json.loads(msg.payload.decode("utf-8")) if msg.payload else {}
        except (UnicodeDecodeError, json.JSONDecodeError):
            return

        if msg.topic == "tablefootball/tracking/cmd":
            cmd = payload.get("cmd")
            if cmd == "reset_score" and self.on_reset_score:
                self.on_reset_score()
            elif cmd == "reset_state" and self.on_reset_state:
                self.on_reset_state()
            return

        # Automatically reset score when server transitions table back to WAITING
        if msg.topic == f"tablefootball/table/{self.table_id}/sync":
            if payload.get("state") == "WAITING" and self.on_reset_score:
                self.on_reset_score()
