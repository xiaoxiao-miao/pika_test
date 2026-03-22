#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
直接使用 ViveTracker 类获取 T20 设备的 XYZ 位置
每隔 0.5s 打印一次，不依赖 Sense 串口设备
"""

import time
import logging
from pika.tracker.vive_tracker import ViveTracker

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger('tracker')

TARGET_DEVICE = "T20"
MAX_WAIT_RETRIES = 20   # 最多等待设备出现 20 次
PRINT_INTERVAL = 0.5    # 打印间隔（秒）


def main():
    tracker = ViveTracker()

    if not tracker.connect():
        logger.error("Vive Tracker 初始化失败")
        return

    try:
        # 等待 Tracker 设备出现
        logger.info(f"等待 {TARGET_DEVICE} 设备上线...")
        for i in range(MAX_WAIT_RETRIES):
            devices = tracker.get_devices()
            if TARGET_DEVICE in devices:
                logger.info(f"检测到 {TARGET_DEVICE}，开始读取位姿")
                break
            logger.info(f"未检测到 {TARGET_DEVICE}，重试 ({i+1}/{MAX_WAIT_RETRIES})，当前设备: {devices}")
            time.sleep(1.0)
        else:
            logger.warning(f"超时：未能检测到 {TARGET_DEVICE}")
            return

        # 持续打印 XYZ
        logger.info("按 Ctrl+C 退出\n")
        while True:
            pose = tracker.get_pose(TARGET_DEVICE)
            if pose:
                x, y, z = pose.position
                print(f"X: {x:8.4f}  Y: {y:8.4f}  Z: {z:8.4f}")
            else:
                logger.warning("未获取到位姿数据，等待下次...")
            time.sleep(PRINT_INTERVAL)

    except KeyboardInterrupt:
        print("\n已退出")
    finally:
        tracker.disconnect()
        logger.info("Tracker 已断开")


if __name__ == "__main__":
    main()
