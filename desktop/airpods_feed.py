"""Linux AirPods Pro motion via Bluetooth Classic and AAP SensorDataWX."""
from collections import deque
from dataclasses import dataclass
import re
import socket
import struct
import subprocess
import threading
import time

from motion import Sample
from serial_feed import SerialFeed

# Wire format documented by MousePods and Auricle. See the Linux README.
HANDSHAKE = bytes.fromhex("00000400010002000000000000000000")
FEATURES = bytes.fromhex("040004004d00d700000000000000")
NOTIFICATIONS = bytes.fromhex("040004000f00ffffffff")
SENSOR_FRAME = bytes.fromhex("04000400170000001000")
PRIMARY_BUD = bytes.fromhex("040004000800")
EAR_STATUS = bytes.fromhex("040004000600")
MOTION_SERVICES = (14, 16)
ADDRESS = r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}"


@dataclass(frozen=True)
class AirPods:
    address: str
    name: str


def bluetoothctl(*args, timeout=5):
    result = subprocess.run(["bluetoothctl", *args], capture_output=True, text=True,
                            timeout=timeout, check=True)
    return result.stdout


def discover_airpods():
    devices = []
    for line in bluetoothctl("devices", "Paired").splitlines():
        match = re.fullmatch(rf"Device ({ADDRESS}) (.+)", line.strip(), re.IGNORECASE)
        if not match:
            continue
        address, name = match.groups()
        # The alias may be customized. Use BlueZ's hardware product ID as well.
        info = bluetoothctl("info", address)
        model = re.search(r"Modalias: bluetooth:v004Cp(200E|2014|2024|2027)d", info, re.IGNORECASE)
        if model or re.search(r"\bAirPods\s+Pro\b", info + "\n" + name, re.IGNORECASE):
            devices.append((AirPods(address, name), name))
    return devices


def stream_request(service, interval_us, sequence):
    setting = bytes((0x08, service, 0x10, 2, 0x1A, 5, 1)) + struct.pack("<I", interval_us)
    payload = bytes((0x08, sequence, 0x42, len(setting))) + setting
    return SENSOR_FRAME + struct.pack("<H", len(payload)) + payload


def varint(data, offset):
    value = 0
    for shift in range(0, 64, 7):
        if offset == len(data):
            break
        byte = data[offset]
        offset += 1
        value |= (byte & 127) << shift
        if byte < 128:
            return value, offset
    raise ValueError("Invalid SensorDataWX integer")


def fields(data):
    offset = 0
    while offset < len(data):
        tag, offset = varint(data, offset)
        number, kind = divmod(tag, 8)
        if kind == 0:
            value, offset = varint(data, offset)
        else:
            if kind == 2:
                size, offset = varint(data, offset)
            elif kind in (1, 5):
                size = 8 if kind == 1 else 4
            else:
                raise ValueError("Unsupported SensorDataWX field")
            end = offset + size
            if end > len(data):
                raise ValueError("Truncated SensorDataWX field")
            value, offset = data[offset:end], end
        yield number, value


def decode_samples(packet):
    if not packet.startswith(SENSOR_FRAME) or len(packet) < 12:
        return []
    size = int.from_bytes(packet[10:12], "little")
    if len(packet) != 12 + size:
        return []
    samples = []
    try:
        for field, value in fields(packet[12:]):
            if field != 7 or not isinstance(value, bytes):
                continue
            motion = dict(fields(value))
            block = motion.get(3)
            if motion.get(1) not in MOTION_SERVICES or not isinstance(block, bytes):
                continue
            if len(block) != 58 or block[0] != 1:
                continue
            timestamp = (struct.unpack_from("<Q", block, 1)[0] // 1000) & 0xFFFFFFFF
            gyro = tuple(axis * .122 for axis in struct.unpack_from("<3h", block, 26))
            gravity = struct.unpack_from("<3h", block, 44)
            linear = struct.unpack_from("<3h", block, 38)
            accel = tuple((g + a) / 1000 for g, a in zip(gravity, linear))
            samples.append(Sample(timestamp, accel, gyro))
    except ValueError:
        return []
    return samples


class AirPodsFeed:
    publish = SerialFeed.publish
    drain = SerialFeed.drain

    def __init__(self, device):
        self.device = device
        self.events = deque(maxlen=256)
        self.lock = threading.Lock()
        self.stopped = threading.Event()
        self.dropped = 0
        self.failure = None
        self.thread = threading.Thread(target=self.read, name="head-mouse-airpods", daemon=True)
        self.thread.start()

    def read(self):
        try:
            self.stream()
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            if not self.stopped.is_set():
                with self.lock:
                    self.failure = f"{error} Wear both AirPods and reconnect them in Ubuntu Bluetooth settings."

    def stream(self):
        if "Connected: yes" not in bluetoothctl("info", self.device.address):
            bluetoothctl("connect", self.device.address, timeout=12)
        if self.stopped.is_set():
            return
        with socket.socket(socket.AF_BLUETOOTH, socket.SOCK_SEQPACKET, socket.BTPROTO_L2CAP) as link:
            # Linux Bluetooth socket constants are absent from some Python builds.
            link.setsockopt(274, 4, struct.pack("BB", 2, 0))  # BT_SECURITY_MEDIUM
            options = bytearray(link.getsockopt(6, 1, 12))  # L2CAP_OPTIONS
            struct.pack_into("=H", options, 2, 2582)  # incoming MTU
            link.setsockopt(6, 1, bytes(options))
            link.settimeout(4)
            link.connect((self.device.address, 0x1001))
            link.settimeout(.2)
            for packet, delay in ((HANDSHAKE, .3), (FEATURES, .15), (NOTIFICATIONS, .15)):
                if self.stopped.is_set():
                    return
                link.sendall(packet)
                if self.stopped.wait(delay):
                    return
            try:
                # A short Activity request wakes some Pro 2 firmware before DeviceMotion6.
                link.sendall(stream_request(14, 40000, 65))
                if self.stopped.wait(.25):
                    return
                link.sendall(stream_request(16, 10000, 66))
                link.sendall(stream_request(14, 0, 67))
                self.receive(link)
            finally:
                for sequence, active_service in enumerate(MOTION_SERVICES, 68):
                    try:
                        link.sendall(stream_request(active_service, 0, sequence))
                    except OSError:
                        break

    def receive(self, link):
        last_motion = time.monotonic()
        last_timestamp = None
        status = {}
        while not self.stopped.is_set():
            if time.monotonic() - last_motion > 5:
                raise OSError("No fresh AirPods motion readings.")
            try:
                packet = link.recv(4096)
            except TimeoutError:
                continue
            if not packet:
                raise OSError("AirPods closed the Bluetooth connection.")
            for prefix, length in ((PRIMARY_BUD, 1), (EAR_STATUS, 2)):
                if packet.startswith(prefix) and len(packet) >= len(prefix) + length:
                    value = packet[len(prefix):len(prefix) + length]
                    previous = status.setdefault(prefix, value)
                    if last_timestamp is not None and value != previous:
                        raise OSError("AirPods changed earbud or wearing state. Calibrate again after reconnecting.")
                    status[prefix] = value
            for sample in decode_samples(packet):
                if sample.timestamp != last_timestamp:
                    self.publish(sample)
                    last_motion = time.monotonic()
                    last_timestamp = sample.timestamp

    def close(self):
        self.stopped.set()
        self.thread.join(timeout=.25)
