#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""独立的启动器，用于诊断程序启动问题"""

import sys
import traceback

try:
    print("正在导入main模块...")
    import main
    
    print("导入成功，正在启动程序...")
    app = main.CleanerApp()
    print("程序已启动，进入主循环...")
    app.root.mainloop()
    
except Exception as e:
    error_msg = f"程序启动失败！\n\n错误类型：{type(e).__name__}\n错误信息：{str(e)}\n\n详细错误信息：\n{traceback.format_exc()}"
    
    # 写入错误日志
    log_file = "startup_error.txt"
    with open(log_file, "w", encoding="utf-8") as f:
        f.write(error_msg)
    
    # 显示错误
    print("=" * 60)
    print(error_msg)
    print("=" * 60)
    print(f"\n错误信息已保存到：{log_file}")
    print("\n请查看上述错误信息，或联系开发者。")
    
    # 等待用户按键
    input("\n按回车键退出...")
    sys.exit(1)
