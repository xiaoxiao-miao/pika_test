#!/usr/bin/env python3
import cv2


def main():
    for i in range(8):
        cap = cv2.VideoCapture(i)
        if cap.isOpened():
            ret, frame = cap.read()
            if not ret or frame is None:
                cap.release()
                continue
            print("port:", "/dev/video"+str(i))
            while True:
                ret, frame = cap.read()
                if ret and frame is not None:
                    cv2.imshow("/dev/video"+str(i), frame)
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
    # ros_operator = RosOperator()
    # if ros_operator.init_camera():
    #     print("camera opened")
    #     ros_operator.run()
    # else:
    #     print("camera error")

if __name__ == '__main__':
    main()