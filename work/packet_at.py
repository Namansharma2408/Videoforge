"""Show which packets sit around a byte offset in a rendered file."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

video = Path(sys.argv[1])
target = int(sys.argv[2]) if len(sys.argv) > 2 else 2097152

out = subprocess.run(
    ["ffprobe", "-v", "error", "-show_packets", "-show_entries",
     "packet=stream_index,pts_time,pos,size,flags", "-of", "json", str(video)],
    capture_output=True, text=True,
).stdout
packets = json.loads(out)["packets"]
for index, packet in enumerate(packets):
    pos = int(packet.get("pos", 0))
    size = int(packet.get("size", 0))
    if pos <= target < pos + size or abs(pos - target) < 50000:
        print(index, "stream", packet.get("stream_index"), "pts", packet.get("pts_time"),
              "pos", pos, "size", size, packet.get("flags"))
