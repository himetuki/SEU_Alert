# -*- coding: utf-8 -*-
"""PyInstaller 便携版入口：探测已有实例或选择端口后启动后台。

PyInstaller one-dir 打包本文件；运行期数据/配置目录 = exe 同级目录。
"""
from seu_alert.launcher import main

if __name__ == "__main__":
    raise SystemExit(main(["--mode", "portable"]))
