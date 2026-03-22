#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Vive Tracker 位姿数据读取示例
每隔 0.5s 打印 T20 设备的 XYZ 位置
"""

import time
import logging
from pika.sense import Sense

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger('tracker')

TARGET_DEVICE = "T20"
MAX_WAIT_RETRIES = 10   # 最多等待设备出现 20 次
PRINT_INTERVAL = 0.5    # 打印间隔（秒）


def main():
    # 连接 Sense 设备（串口）
    sense = Sense()
    if not sense.connect():
        logger.error("连接 Sense 设备失败，请检查串口连接")
        return

    try:
        # 初始化 Vive Tracker
        tracker = sense.get_vive_tracker()
        if not tracker:
            logger.error("获取 Vive Tracker 失败，请确认已安装 pysurvive")
            return

        # 等待 Tracker 设备出现
        logger.info(f"等待 {TARGET_DEVICE} 设备上线...")
        for i in range(MAX_WAIT_RETRIES):
            devices = sense.get_tracker_devices()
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
            pose = sense.get_pose(TARGET_DEVICE)
            if pose:
                x, y, z = pose.position
                print(f"X: {x:8.4f}  Y: {y:8.4f}  Z: {z:8.4f}")
            else:
                logger.warning("未获取到位姿数据，等待下次...")
            time.sleep(PRINT_INTERVAL)

    except KeyboardInterrupt:
        print("\n已退出")
    finally:
        sense.disconnect()
        logger.info("设备已断开")


if __name__ == "__main__":
    main()
