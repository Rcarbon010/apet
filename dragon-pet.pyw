# -*- coding: utf-8 -*-
"""双击启动（无控制台）。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))

from main import main

if __name__ == "__main__":
    main()
