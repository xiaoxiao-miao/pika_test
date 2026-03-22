#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Vive 设备检测脚本
通过捕获 libsurvive 的 stdout 日志，解析所有设备名称及硬件 ID。
不依赖任何配置文件。

用法:
    conda run -n pika_sdk python tools/detect_vive_devices.py
    conda run -n pika_sdk python tools/detect_vive_devices.py --wait 10
"""

import argparse
import io
import os
import re
import sys
import threading
import time

try:
    import pysurvive
except ImportError:
    print("[ERROR] 未找到 pysurvive，请先激活 pika_sdk conda 环境")
    sys.exit(1)


# --------------------------------------------------------------------------- #
# 捕获 C 层 stdout（libsurvive 的 Info 直接写到 C 层 stdout，不走 Python sys.stdout）
# 用 os.dup2 重定向 fd=1，才能捕获 C 库的输出
# --------------------------------------------------------------------------- #
class StdoutCapture:
    """将 C 层 stdout 重定向到管道，在后台线程中收集行。"""

    def __init__(self):
        self._lines = []
        self._lock = threading.Lock()

        # 保存原始 stdout fd
        self._orig_fd = os.dup(1)

        # 创建管道
        self._r_fd, self._w_fd = os.pipe()

        # 将 stdout(fd=1) 指向管道写端
        os.dup2(self._w_fd, 1)
        os.close(self._w_fd)

        # 用 Python 文件对象包装原始 fd，供脚本自身打印
        self._orig_stdout = io.TextIOWrapper(
            io.FileIO(self._orig_fd, mode="w", closefd=False),
            encoding="utf-8", line_buffering=True
        )

        # 启动读取线程
        self._thread = threading.Thread(target=self._reader, daemon=True)
        self._thread.start()

    def _reader(self):
        with os.fdopen(self._r_fd, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                with self._lock:
                    self._lines.append(line.rstrip())

    def get_lines(self):
        with self._lock:
            return list(self._lines)

    def restore(self):
        """恢复 stdout，停止捕获。"""
        os.dup2(self._orig_fd, 1)
        os.close(self._orig_fd)
        self._thread.join(timeout=1.0)

    def print(self, *args, **kwargs):
        """向真实终端打印（绕过重定向）。"""
        print(*args, **kwargs, file=self._orig_stdout)
        self._orig_stdout.flush()


# --------------------------------------------------------------------------- #
# 从 libsurvive 日志行中解析设备信息
# --------------------------------------------------------------------------- #

# Tracker / Watchman 日志示例：
#   Info: Adding tracked object T20 from HTC
#   Info: Device T20 has watchman FW version ... Hardware id 0x84020109 ...
TRACKER_ADD_RE = re.compile(r"Info: Adding tracked object (\S+) from")
TRACKER_HW_RE  = re.compile(r"Info: Device (\S+) has .* Hardware id (0x[0-9a-fA-F]+)")

# Reference lighthouse 日志示例：
#   Info: Using LH 1 (4d1d7a16) as reference lighthouse
LH_REF_RE = re.compile(r"Info: Using LH (\d+) \(([0-9a-fA-F]+)\) as reference lighthouse")

# 兜底：survive-cli 有时打印  "Lighthouse 0: id=4d1d7a16"
LH_ID_LINE_RE = re.compile(r"[Ll]ighthouse\s*(\d+)[:\s]+id[=:\s]+([0-9a-fA-F]+)")


def parse_log_lines(lines):
    """
    解析 libsurvive stdout 日志行，返回：
        trackers:    {name: {'hw_id': '0x...'}}
        lighthouses: {str_index: {'hex_id': 'XXXXXXXX', 'is_ref': bool}}
    """
    trackers = {}
    lighthouses = {}

    for line in lines:
        m = TRACKER_ADD_RE.search(line)
        if m:
            trackers.setdefault(m.group(1), {})

        m = TRACKER_HW_RE.search(line)
        if m:
            name, hw_id = m.group(1), m.group(2)
            trackers.setdefault(name, {})["hw_id"] = hw_id

        m = LH_REF_RE.search(line)
        if m:
            idx, hex_id = m.group(1), m.group(2).upper()
            lighthouses.setdefault(idx, {})["hex_id"] = hex_id
            lighthouses[idx]["is_ref"] = True

        m = LH_ID_LINE_RE.search(line)
        if m:
            idx, hex_id = m.group(1), m.group(2).upper()
            lighthouses.setdefault(idx, {}).setdefault("hex_id", hex_id)

    return trackers, lighthouses


# --------------------------------------------------------------------------- #
# 主逻辑
# --------------------------------------------------------------------------- #
def main():
    parser = argparse.ArgumentParser(description="检测所有 Vive 设备并输出名称及 ID")
    parser.add_argument("--wait", type=float, default=8.0,
                        help="等待设备枚举的秒数（默认 8s，确保 OOTX 握手完成）")
    args = parser.parse_args()

    cap = StdoutCapture()

    cap.print("=" * 60)
    cap.print("  Vive 设备检测（通过 libsurvive API，无需配置文件）")
    cap.print(f"  等待枚举时间: {args.wait}s")
    cap.print("=" * 60)
    cap.print(f"\n[INFO] 正在启动 libsurvive，等待 {args.wait}s...\n")

    ctx = pysurvive.SimpleContext(sys.argv[:1])
    time.sleep(args.wait)

    api_objects = list(ctx.Objects())

    cap.restore()

    log_lines = cap.get_lines()
    trackers_log, lighthouses_log = parse_log_lines(log_lines)

    # ------------------------------------------------------------------ #
    # 合并 API 对象列表与日志解析结果
    # ------------------------------------------------------------------ #
    api_map = {}
    for obj in api_objects:
        name = obj.Name().decode("utf-8", errors="replace").strip()
        api_map[name] = obj

    result_trackers    = {}
    result_lighthouses = {}

    for name, obj in api_map.items():
        if name.startswith("LH"):
            idx = name[2:]
            lh_info = lighthouses_log.get(idx, {})
            hex_id  = lh_info.get("hex_id", "")
            result_lighthouses[name] = {
                "hex_id":   hex_id,
                "label":    f"LHB-{hex_id}" if hex_id else "ID未解析(OOTX未完成，请加大 --wait)",
                "is_ref":   lh_info.get("is_ref", False),
                "from_api": True,
            }
        else:
            t_info = trackers_log.get(name, {})
            result_trackers[name] = {
                "hw_id":    t_info.get("hw_id", ""),
                "from_api": True,
            }

    # 日志中有但 API 尚未枚举完成的设备
    for name, info in trackers_log.items():
        if name not in result_trackers:
            result_trackers[name] = {"hw_id": info.get("hw_id", ""), "from_api": False}

    for idx, info in lighthouses_log.items():
        lh_name = f"LH{idx}"
        if lh_name not in result_lighthouses:
            hex_id = info.get("hex_id", "")
            result_lighthouses[lh_name] = {
                "hex_id":   hex_id,
                "label":    f"LHB-{hex_id}" if hex_id else "ID未解析",
                "is_ref":   info.get("is_ref", False),
                "from_api": False,
            }

    # ------------------------------------------------------------------ #
    # 打印结果
    # ------------------------------------------------------------------ #
    SEP = "─" * 60

    if result_trackers:
        print(SEP)
        print(f"  Tracker 设备 ({len(result_trackers)} 个)")
        print(SEP)
        for name, info in sorted(result_trackers.items()):
            hw_id  = info.get("hw_id", "")
            status = "已枚举" if info["from_api"] else "日志检测到(枚举中)"
            print(f"  名称:     {name}")
            print(f"  硬件 ID:  {hw_id if hw_id else '—'}")
            print(f"  状态:     {status}")
            print()

    if result_lighthouses:
        print(SEP)
        print(f"  Lighthouse 基站 ({len(result_lighthouses)} 个)")
        print(SEP)
        for name, info in sorted(result_lighthouses.items()):
            ref_mark = "  ★ 参考基站" if info["is_ref"] else ""
            status   = "已枚举" if info["from_api"] else "日志检测到"
            print(f"  名称:      {name}{ref_mark}")
            print(f"  实物贴纸:  {info['label']}")
            print(f"  状态:      {status}")
            print()

    if not result_trackers and not result_lighthouses:
        print("[WARN] 未检测到任何设备，请检查 USB 连接和 udev rules")
        return

    # 汇总表
    all_devices = {
        **{n: ("Tracker",    v) for n, v in result_trackers.items()},
        **{n: ("Lighthouse", v) for n, v in result_lighthouses.items()},
    }

    print(SEP)
    print(f"  汇总（共 {len(all_devices)} 个设备）")
    print(SEP)
    print(f"  {'名称':<8}  {'类型':<12}  {'ID / 实物贴纸'}")
    print(f"  {'─'*6}  {'─'*10}  {'─'*32}")
    for name, (dtype, info) in sorted(all_devices.items()):
        if dtype == "Lighthouse":
            id_str = info["label"]
            if info["is_ref"]:
                id_str += "  ★"
        else:
            id_str = info.get("hw_id", "—") or "—"
        print(f"  {name:<8}  {dtype:<12}  {id_str}")
    print("=" * 60)
    print("  ★ = 参考基站（libsurvive 定标坐标原点）")
    print("=" * 60)


if __name__ == "__main__":
    main()
