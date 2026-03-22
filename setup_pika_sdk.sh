# 1. conda 环境：创建名为 pika_sdk 的 conda 环境，Python 版本为 3.9
conda create -n pika_sdk python=3.9 -y
conda run -n pika_sdk pip install pyserial numpy opencv-python pyrealsense2

# 2. wxpython：Ubuntu 24.04 需要预编译 wheel，其他系统直接安装
conda run -n pika_sdk pip install -U -f https://extras.wxpython.org/wxPython4/extras/linux/gtk3/ubuntu-24.04 wxpython
conda run -n pika_sdk pip install Gooey

# 3. 安装 pika_sdk 本体（开发模式）,安装 pysurvive（包含 libsurvive）和
conda run -n pika_sdk pip install -e . 

# 4. 配置vive udev 规则
sudo cp /home/gn/anaconda3/envs/pika_sdk/lib/python3.9/site-packages/pysurvive/libsurvive/useful_files/81-vive.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules && sudo udevadm trigger

# 5. 将当前用户添加到 dialout 组以访问串口设备
sudo usermod -a -G dialout $USER # 需要注销后重新登陆生效
python examples/sense/get_version_info.py # 测试安装是否成功，输出版本信息

# 6. 基站设置：确保 Vive 基站已正确安装并通电，且 Tracker 能被系统识别。如果使用的是 T20，确保它已连接到 USB 并被系统识别。
cd ~/pika_ros/install && ./survive-cli --force-calibrate

#7. 运行测试节点
python examples/sense/02_vive_tracker.py

#8. 配置pika usb rules
sudo cp config/99-realsense-libusb.rules /etc/udev/rules.d/ # d405版本，匹配rs 2.55.1.6486
sudo udevadm control --reload-rules && sudo udevadm trigger # 需要重新插拔设备生效