#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""测试程序启动"""

import sys
import traceback

try:
    print("开始导入main模块...")
    import main
    print("main模块导入成功")
    
    print("开始创建CleanerApp实例...")
    app = main.CleanerApp()
    print("实例创建成功，开始主循环...")
    app.root.mainloop()
    
except Exception as e:
    print(f"错误: {e}")
    traceback.print_exc()
    input("按回车键退出...")
