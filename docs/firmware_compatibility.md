# Firmware Compatibility

SDK behavior depends on firmware support. Keep this file updated whenever firmware protocol or characteristic behavior changes.

## Compatibility Matrix

| Feature | Required Firmware Support | SDK Surface |
|---|---|---|
| BLE command write | `ae03` write characteristic | `send_raw`, sensor stream requests, robot adjustment |
| EDU typed control | `ae03` EDU JSON parser / Dev PC WS EDU adapter | movement, interaction, ear, expression, audio APIs |
| BLE config write | `ae01` write characteristic, config JSON parser | `set_volume()` |
| Device status notify | `ae02` notify / indicate | action completion state |
| IMU / TOF sensor stream | `ae04` notify / indicate JSON | `request_imu_stream`, `request_tof_stream` |
| Action definition read | `ae10` read characteristic | `get_action_list()` |
| Dev PC WebSocket sensor mirror | `DEV_PC_AUDIO_WS_ENABLE`, text JSON mirror | `DevPcWebSocketHost` |
| Dev PC WebSocket sensor control | `sensor_stream` text command | `request_imu_stream(..., transport="ws")`, `request_tof_stream(..., transport="ws")` |
| Bidirectional PCM audio | Dev PC audio WebSocket firmware path | `examples/05_audio/bidirectional_pcm_ws_host.py` |
| Robot adjustment | `MODE_ROBOT_ADJUST = 0x0A` | `syn_pose_adjust`, `syn_foot_adjust`, `syn_joint_adjust` |

## Firmware Notes

- Some older firmware builds may not report `interaction_task_status`; `perform_action()` completion waiting is less reliable without it.
- High-level movement, interaction, ear, expression, and audio APIs target the new EDU typed command path. Legacy raw control remains available only through explicit low-level APIs such as `send_raw()`.
- WebSocket IMU/TOF stream control targets `{"cmd":"sensor_stream",...}`. BLE stream control still uses the legacy sensor mode packet on `ae03`.
- Some builds tie IMU/TOF reporting to notification routing; the SDK subscribes to both `ae02` and `ae04` by default.
- `set_volume()` requires the firmware config parser to accept `{"cmd":1,"volume":0-4}` on `ae01`.
- `ae10` action list reading is optional and may not exist on all firmware versions.
- WebSocket sensor mirror and bidirectional audio require firmware configuration and LAN reachability.

## Recommended Release Practice

For each SDK release, document:

- Tested robot model.
- Tested firmware version or commit.
- Supported BLE characteristics.
- Supported WebSocket features.
- Known limitations.
