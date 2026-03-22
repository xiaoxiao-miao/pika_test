#!/usr/bin/env bash
# =============================================================================
# pika_sdk 环境一键配置脚本
#
# 适用系统: Ubuntu 22.04 / 24.04 (x86_64)
# 依赖前提: conda 已安装并初始化 (conda init bash)
#
# 用法:
#   chmod +x setup.sh
#   ./setup.sh
# =============================================================================

set -e  # 任意命令失败即退出

# --------------------------------------------------------------------------- #
# 配置项（按需修改）
# --------------------------------------------------------------------------- #
CONDA_ENV="pika_sdk"                    # conda 环境名称
PYTHON_VERSION="3.9"                    # Python 版本

# 脚本自身所在目录（即 pika_sdk 项目根目录）
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# librealsense udev rules 来源路径（相对于项目根目录的上级）
REALSENSE_RULES_SRC="$(dirname "$SCRIPT_DIR")/pika_ros/source/librealsense-2.55.1/librealsense/config/99-realsense-libusb.rules"
REALSENSE_RULES_DST="/etc/udev/rules.d/99-realsense-libusb.rules"

# Vive Tracker udev rules（HTC Vive / Valve Index 通用）
VIVE_RULES_DST="/etc/udev/rules.d/81-vive.rules"
VIVE_RULES_SRC="$(dirname "$SCRIPT_DIR")/pika_ros/scripts/81-vive.rules"

# --------------------------------------------------------------------------- #
# 颜色输出
# --------------------------------------------------------------------------- #
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
info()    { echo -e "${GREEN}[INFO]${NC}  $*"; }
warn()    { echo -e "${YELLOW}[WARN]${NC}  $*"; }
error()   { echo -e "${RED}[ERROR]${NC} $*"; exit 1; }
section() { echo -e "\n${GREEN}========== $* ==========${NC}"; }

# --------------------------------------------------------------------------- #
# 检查是否以普通用户运行（部分步骤需要 sudo）
# --------------------------------------------------------------------------- #
if [[ $EUID -eq 0 ]]; then
    error "请不要以 root 身份运行此脚本，脚本内部会在需要时调用 sudo"
fi

# --------------------------------------------------------------------------- #
# 1. 系统依赖
# --------------------------------------------------------------------------- #
section "1. 安装系统依赖"

sudo apt-get update -qq
sudo apt-get install -y \
    libusb-1.0-0 \
    libudev1 \
    libgl1-mesa-glx \
    libglib2.0-0 \
    udev

info "系统依赖安装完成"

# --------------------------------------------------------------------------- #
# 2. 串口权限：将当前用户加入 dialout 组
# --------------------------------------------------------------------------- #
section "2. 配置串口权限 (dialout 组)"

if groups "$USER" | grep -qw dialout; then
    info "用户 $USER 已在 dialout 组，跳过"
else
    sudo usermod -a -G dialout "$USER"
    warn "已将 $USER 加入 dialout 组"
    warn "需要重新登录或执行 'newgrp dialout' 后串口权限才生效"
fi

# --------------------------------------------------------------------------- #
# 3. RealSense D405 udev rules
# --------------------------------------------------------------------------- #
section "3. 安装 RealSense udev rules"

if [[ -f "$REALSENSE_RULES_SRC" ]]; then
    sudo cp "$REALSENSE_RULES_SRC" "$REALSENSE_RULES_DST"
    sudo udevadm control --reload-rules
    sudo udevadm trigger --subsystem-match=usb --action=add
    info "RealSense udev rules 已安装: $REALSENSE_RULES_DST"
else
    warn "未找到 RealSense rules 源文件: $REALSENSE_RULES_SRC"
    warn "跳过 RealSense udev rules 安装，D405 可能无法正常使用"
fi

# --------------------------------------------------------------------------- #
# 4. Vive Tracker udev rules
# --------------------------------------------------------------------------- #
section "4. 安装 Vive Tracker udev rules"

if [[ -f "$VIVE_RULES_SRC" ]]; then
    sudo cp "$VIVE_RULES_SRC" "$VIVE_RULES_DST"
    sudo udevadm control --reload-rules
    sudo udevadm trigger --subsystem-match=usb --action=add
    info "Vive Tracker udev rules 已安装: $VIVE_RULES_DST"
else
    warn "未找到 Vive rules 源文件: $VIVE_RULES_SRC"
    warn "跳过 Vive Tracker udev rules 安装"
fi

# --------------------------------------------------------------------------- #
# 5. 创建 conda 环境
# --------------------------------------------------------------------------- #
section "5. 创建 conda 环境: $CONDA_ENV (Python $PYTHON_VERSION)"

# 确保 conda 命令可用
if ! command -v conda &>/dev/null; then
    error "未找到 conda，请先安装 Miniconda/Anaconda 并执行 'conda init bash'"
fi

# 激活 conda base（处理未初始化的 shell）
# shellcheck disable=SC1091
source "$(conda info --base)/etc/profile.d/conda.sh"

if conda env list | grep -qw "^$CONDA_ENV"; then
    warn "conda 环境 '$CONDA_ENV' 已存在，跳过创建"
else
    conda create -y -n "$CONDA_ENV" python="$PYTHON_VERSION"
    info "conda 环境 '$CONDA_ENV' 创建完成"
fi

conda activate "$CONDA_ENV"
info "已激活环境: $CONDA_ENV"

# --------------------------------------------------------------------------- #
# 6. 安装 Python 依赖包
# --------------------------------------------------------------------------- #
section "6. 安装 Python 依赖"

# 升级 pip
pip install --upgrade pip -q

# 先安装 wxpython（Ubuntu 24.04 需要预编译 wheel）
UBUNTU_VER=$(lsb_release -rs 2>/dev/null || echo "0")
info "检测到 Ubuntu $UBUNTU_VER"

if python -c "import wx" &>/dev/null 2>&1; then
    info "wxpython 已安装，跳过"
else
    if [[ "$UBUNTU_VER" == "24.04" ]]; then
        info "Ubuntu 24.04: 从预编译 wheel 安装 wxpython..."
        pip install \
            -f https://extras.wxpython.org/wxPython4/extras/linux/gtk3/ubuntu-24.04 \
            wxpython
    elif [[ "$UBUNTU_VER" == "22.04" ]]; then
        info "Ubuntu 22.04: 从预编译 wheel 安装 wxpython..."
        pip install \
            -f https://extras.wxpython.org/wxPython4/extras/linux/gtk3/ubuntu-22.04 \
            wxpython
    else
        warn "未知 Ubuntu 版本，尝试直接 pip 安装 wxpython（可能需要编译，耗时较长）"
        pip install wxpython
    fi
fi

# 安装其余依赖（pyrealsense2 指定版本以匹配 librealsense-2.55.1）
pip install \
    pyserial \
    "numpy<2.1" \
    opencv-python \
    "pyrealsense2==2.55.1.6486" \
    pysurvive \
    Gooey

info "Python 依赖安装完成"

# --------------------------------------------------------------------------- #
# 7. 以开发模式安装 pika_sdk 本体
# --------------------------------------------------------------------------- #
section "7. 安装 pika_sdk (开发模式)"

cd "$SCRIPT_DIR"
pip install -e .
info "pika_sdk 已以开发模式安装"

# --------------------------------------------------------------------------- #
# 8. 验证关键包
# --------------------------------------------------------------------------- #
section "8. 验证安装"

python - <<'EOF'
import importlib, sys

packages = {
    "serial":        "pyserial",
    "numpy":         "numpy",
    "cv2":           "opencv-python",
    "pyrealsense2":  "pyrealsense2",
    "pysurvive":     "pysurvive",
    "wx":            "wxpython",
    "gooey":         "Gooey",
    "pika":          "pika_sdk (local)",
}

ok = True
for mod, name in packages.items():
    try:
        m = importlib.import_module(mod)
        ver = getattr(m, "__version__", "?")
        print(f"  ✓  {name:<30} ({ver})")
    except ImportError as e:
        print(f"  ✗  {name:<30} 导入失败: {e}")
        ok = False

sys.exit(0 if ok else 1)
EOF

# --------------------------------------------------------------------------- #
# 完成
# --------------------------------------------------------------------------- #
section "安装完成"

echo ""
echo "  conda 环境名: $CONDA_ENV"
echo "  激活方式:     conda activate $CONDA_ENV"
echo ""
echo "  注意事项:"
echo "  1. 如果刚才新加入了 dialout 组，请执行以下命令之一使其生效:"
echo "       newgrp dialout          # 在当前终端立即生效"
echo "       # 或重新登录系统"
echo ""
echo "  2. 连接 RealSense D405 后，如首次使用请重新插拔 USB"
echo ""
echo "  3. 运行示例:"
echo "       conda activate $CONDA_ENV"
echo "       cd $SCRIPT_DIR"
echo "       python examples/sense/sense_example.py"
echo "       python examples/sense/02_vive_tracker.py"
