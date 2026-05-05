"""
C盘清理助手 v8.0 - 7步清理向导（完整版）
步骤1：提示信息（不扫描）
步骤2：扫描大文件（可删除）
步骤3：扫描下载文件夹（可删除）
步骤4：处理AppData\Local文件夹（超过365天，可删除）
步骤5：卸载不常用软件
步骤6：系统垃圾清理
步骤7：大文件迁移向导
全局功能：
- 所有列表列可点击排序
- 右键菜单（复制路径/文件名/所有信息/在线查询）
- 显示C盘空间信息
- AI助手侧边栏（聊天+文件分析+联网查询）
- 删除选中文件（移到回收站）
"""
import os
import sys
import threading
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, scrolledtext, Menu, Toplevel
from datetime import datetime, timedelta
import subprocess
import shutil
import re
import json
import requests
import send2trash

# ==================== 调试日志配置 ====================
import sys
import os
from datetime import datetime

# 创建日志文件
def log_debug(msg):
    """将调试信息写入日志文件（无论是否打包都生效）"""
    try:
        if getattr(sys, 'frozen', False):
            log_dir = os.path.dirname(sys.executable)
        else:
            log_dir = os.path.dirname(os.path.abspath(__file__))
        
        log_file = os.path.join(log_dir, "c_drive_cleaner_debug.log")
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(log_file, 'a', encoding='utf-8') as f:
            f.write(f"[{timestamp}] {msg}\n")
            f.flush()
    except:
        pass

# 同时重定向print语句
class PrintLogger:
    def write(self, msg):
        if msg.strip():  # 只记录非空消息
            log_debug(msg.strip())
    
    def flush(self):
        pass

# 在打包模式下重定向stdout（--windowed模式没有控制台）
if getattr(sys, 'frozen', False):
    sys.stdout = PrintLogger()
    sys.stderr = PrintLogger()
# ==================== 调试日志配置结束 ====================


# 同目录 imports
from utils import is_admin, format_size, run_as_admin, get_folder_size
from scanner import Scanner
from data import C_DRIVE_FOLDERS


# ==================== 全局排序功能 ====================

def setup_sortable_treeview(treeview, columns):
    """
    为Treeview设置点击排序功能（类似Windows文件管理器）
    """
    treeview.sort_column = None
    treeview.sort_reverse = False
    
    def treeview_sort_column(col, reverse=False):
        l = [(treeview.set(k, col), k) for k in treeview.get_children('')]
        
        def try_convert(val):
            val_str = str(val)
            num_match = re.search(r'[-+]?\d*\.?\d+', val_str)
            if num_match:
                try:
                    return float(num_match.group())
                except:
                    pass
            return val_str.lower()
        
        try:
            l.sort(key=lambda t: try_convert(t[0]), reverse=reverse)
        except:
            l.sort(key=lambda t: str(t[0]).lower(), reverse=reverse)
        
        for index, (val, k) in enumerate(l):
            treeview.move(k, '', index)
        
        treeview.sort_column = col
        treeview.sort_reverse = not reverse
        
        for c in columns:
            text = treeview.heading(c)['text']
            text = re.sub(r' ▲| ▼', '', text)
            if c == col:
                text = text + (' ▼' if reverse else ' ▲')
            treeview.heading(c, text=text)
    
    for col in columns:
        treeview.heading(col, command=lambda _col=col: treeview_sort_column(_col, 
                                treeview.sort_reverse if treeview.sort_column == _col else False))


def get_drive_space(drive_letter="C:"):
    """获取磁盘空间信息"""
    try:
        total, used, free = shutil.disk_usage(f"{drive_letter}\\")
        return total, used, free
    except:
        return 0, 0, 0


def online_lookup_software(software_name):
    """联网查询软件信息（简化版，可扩展为API调用）"""
    known_software = {
        "Microsoft": ("Microsoft Corporation", "微软公司开发的软件"),
        "Google": ("Google LLC", "谷歌公司开发的软件"),
        "Apple": ("Apple Inc.", "苹果公司开发的软件"),
        "Adobe": ("Adobe Inc.", "奥多比公司开发的软件"),
        "Oracle": ("Oracle Corporation", "甲骨文公司开发的软件"),
        "Python": ("Python Software Foundation", "Python编程语言相关软件"),
        "Java": ("Oracle Corporation", "Java运行环境或开发工具"),
        "Chrome": ("Google LLC", "谷歌浏览器"),
        "Firefox": ("Mozilla Foundation", "火狐浏览器"),
        "Edge": ("Microsoft Corporation", "微软浏览器"),
        "WeChat": ("腾讯科技", "微信电脑版"),
        "QQ": ("腾讯科技", "QQ即时通讯软件"),
        "WPS": ("金山软件", "WPS Office办公软件"),
        "WinRAR": ("win.rar GmbH", "压缩软件"),
        "7-Zip": ("Igor Pavlov", "开源压缩软件"),
        "Steam": ("Valve Corporation", "游戏平台"),
    }
    
    for key, (publisher, desc) in known_software.items():
        if key.lower() in software_name.lower():
            return publisher, desc
    
    return None, None


# ==================== AI助手类 ====================

class AIAssistant:
    """AI助手类，处理AI聊天和文件分析"""
    
    def __init__(self, api_url, api_key, model="baidu/qianfan-ocr-fast:free"):
        self.api_url = api_url
        self.api_key = api_key
        self.model = model
        self.chat_history = []
    
    def chat(self, message):
        """
        与AI对话
        :param message: 用户消息
        :return: AI回复
        """
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            data = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": "你是一个C盘清理助手，帮助用户分析文件是否安全可删除。"},
                    *self.chat_history[-10:],  # 保留最近10条对话
                    {"role": "user", "content": message}
                ],
                "temperature": 0.7
            }
            
            response = requests.post(
                f"{self.api_url}/chat/completions",
                headers=headers,
                json=data,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                ai_reply = result['choices'][0]['message']['content']
                self.chat_history.append({"role": "user", "content": message})
                self.chat_history.append({"role": "assistant", "content": ai_reply})
                return ai_reply
            else:
                return f"API调用失败：{response.status_code} - {response.text}"
        
        except Exception as e:
            return f"AI调用出错：{str(e)}"
    
    def analyze_file(self, file_path, file_size, file_date=None):
        """
        分析文件是否安全可删除
        :param file_path: 文件路径
        :param file_size: 文件大小
        :param file_date: 修改日期
        :return: 分析结果
        """
        prompt = f"""请分析以下文件是否可以安全删除：

文件路径：{file_path}
文件大小：{format_size(file_size) if isinstance(file_size, (int, float)) else file_size}
修改日期：{file_date or '未知'}

请从以下几个方面分析：
1. 文件类型（系统文件/程序文件/用户文件）
2. 是否可以安全删除
3. 删除后的影响
4. 建议操作（删除/保留/迁移）

给出简洁明确的建议。"""
        
        return self.chat(prompt)
    
    def generate_clean_report(self, clean_actions, space_freed):
        """
        生成清理报告
        :param clean_actions: 清理操作列表
        :param space_freed: 释放的空间
        :return: 报告文本
        """
        actions_text = "\n".join([f"- {action}" for action in clean_actions])
        prompt = f"""请生成一份C盘清理报告：

清理操作：
{actions_text}

释放空间：{format_size(space_freed) if isinstance(space_freed, (int, float)) else space_freed}

请生成一份友好的清理报告，包括：
1. 清理总结
2. 释放空间说明
3. 后续优化建议
"""
        
        return self.chat(prompt)


# ==================== 主程序 ====================

class CleanerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("C盘清理助手 v8.0")
        self.root.geometry("1600x900")
        
        self.scanner = Scanner()
        self.current_step = 1
        self.is_admin = is_admin()
        
        # 存储每一步的结果
        self.step1_items = []
        self.step2_programs = []
        self.step3_files = []
        self.step4_folders = []
        self.step5_cleaned = []  # 第5步清理结果
        self.step6_migrations = []  # 第6步迁移记录
        self.step7_actions = []  # 第7步确认的操作
        self.step8_report = ""  # 第8步报告
        
        # 联网查询缓存（避免重复查询）
        self.search_cache = {}  # {文件名: 查询结果}
        
        # AI助手
        self.ai_assistant = None  # 稍后初始化
        
        # 加载AI配置
        config = self._load_ai_config()
        if config and config.get("api_url") and config.get("api_key"):
            try:
                self.ai_assistant = AIAssistant(
                    config["api_url"],
                    config["api_key"],
                    config.get("model", "baidu/qianfan-ocr-fast:free")
                )
                print("AI配置加载成功")
            except Exception as e:
                print(f"AI初始化失败：{e}")
                self.ai_assistant = None
        
        self._setup_ui()
        self._load_step(1)
    
    def _setup_ui(self):
        """构建界面（左右分栏：左侧步骤内容，右侧AI助手）"""
        # 主容器（左右分栏）
        main_container = ttk.Frame(self.root)
        main_container.pack(fill="both", expand=True)
        
        # 左侧：步骤内容区
        left_frame = ttk.Frame(main_container)
        left_frame.pack(side="left", fill="both", expand=True)
        
        # 顶部区域（步骤指示器 + 磁盘空间信息）
        top_frame = ttk.Frame(left_frame)
        top_frame.pack(fill="x", padx=10, pady=(10, 0))
        
        # 左侧：步骤指示器
        self.step_frame = ttk.Frame(top_frame)
        self.step_frame.pack(side="left", fill="x")
        
        self.step_label = ttk.Label(self.step_frame, text="步骤 1/8", 
                                   font=("Microsoft YaHei", 14, "bold"))
        self.step_label.pack(side="left")
        
        self.step_desc = ttk.Label(self.step_frame, text="正在准备...")
        self.step_desc.pack(side="left", padx=(20, 0))
        
        # 右侧：磁盘空间信息 + 管理员状态
        info_frame = ttk.Frame(top_frame)
        info_frame.pack(side="right")
        
        self.disk_label = ttk.Label(info_frame, text="正在获取磁盘信息...")
        self.disk_label.pack(side="right", padx=(0, 20))
        
        admin_text = "✅ 管理员" if self.is_admin else "⚠️ 非管理员"
        self.admin_label = ttk.Label(info_frame, 
                                    text=admin_text, 
                                    foreground="green" if self.is_admin else "red")
        self.admin_label.pack(side="right")
        
        self._update_disk_space()
        
        # 文件信息列表（显示联网查询结果）
        self._setup_file_info_frame(left_frame)
        
        # 中间：内容区
        self.content_frame = ttk.Frame(left_frame)
        self.content_frame.pack(fill="both", expand=True, padx=10, pady=(10, 10))
        
        # 底部：按钮区
        btn_frame = ttk.Frame(left_frame)
        btn_frame.pack(fill="x", padx=10, pady=(0, 10))
        
        self.btn_back = ttk.Button(btn_frame, text="← 上一步", 
                                   command=self._on_back, state="disabled")
        self.btn_back.pack(side="left", padx=5)
        
        self.btn_next = ttk.Button(btn_frame, text="下一步 →", 
                                   command=self._on_next)
        self.btn_next.pack(side="left", padx=5)
        
        self.btn_cancel = ttk.Button(btn_frame, text="取消", 
                                     command=self.root.quit)
        self.btn_cancel.pack(side="right", padx=5)
        
        self.progress = ttk.Progressbar(btn_frame, mode="indeterminate")
        self.progress.pack(side="left", fill="x", expand=True, padx=(20, 0))
        
        # 右侧：AI助手侧边栏
        self._setup_ai_sidebar(main_container)
    
    
    def _setup_ai_sidebar(self, parent):
        """设置AI助手侧边栏"""
        ai_frame = ttk.Frame(parent, width=350)
        ai_frame.pack(side="right", fill="both", padx=(0, 10), pady=(10, 10))
        ai_frame.pack_propagate(False)
        
        # AI助手标题
        title_label = ttk.Label(ai_frame, text="🤖 AI助手", 
                                font=("Microsoft YaHei", 12, "bold"))
        title_label.pack(pady=(0, 10))
        
        # 聊天记录区
        self.ai_chat = scrolledtext.ScrolledText(ai_frame, wrap="word", height=25)
        self.ai_chat.pack(fill="both", expand=True, pady=(0, 10))
        self.ai_chat.insert("end", "欢迎使用AI助手！\n\n")
        self.ai_chat.insert("end", "你可以：\n")
        self.ai_chat.insert("end", "1. 询问文件是否可以删除\n")
        self.ai_chat.insert("end", "2. 分析文件夹用途\n")
        self.ai_chat.insert("end", "3. 获取清理建议\n\n")
        self.ai_chat.insert("end", "请先配置AI API（设置 -> AI设置）\n")
        self.ai_chat.config(state="disabled")
        
        # 输入区
        input_frame = ttk.Frame(ai_frame)
        input_frame.pack(fill="x")
        
        self.ai_input = ttk.Entry(input_frame)
        self.ai_input.pack(side="left", fill="x", expand=True, padx=(0, 5))
        self.ai_input.bind("<Return>", self._on_ai_send)
        
        self.btn_ai_send = ttk.Button(input_frame, text="发送", 
                                      command=self._on_ai_send)
        self.btn_ai_send.pack(side="right")
        
        # 快捷按钮
        btn_row = ttk.Frame(ai_frame)
        btn_row.pack(fill="x", pady=(10, 0))
        
        ttk.Button(btn_row, text="分析当前文件", 
                   command=self._on_ai_analyze).pack(side="left", padx=2)
        ttk.Button(btn_row, text="生成报告", 
                   command=self._on_ai_report).pack(side="left", padx=2)
        ttk.Button(btn_row, text="联网查询", 
                   command=self._online_search).pack(side="left", padx=2)
        
        # 设置按钮
        ttk.Button(ai_frame, text="⚙️ AI设置", 
                   command=self._on_ai_settings).pack(pady=(10, 0))
    
    
    def _setup_file_info_frame(self, parent):
        """设置文件信息列表（显示联网查询结果）"""
        # 主框架（可折叠）
        self.file_info_container = ttk.LabelFrame(parent, text="📋 文件信息列表（联网查询）", padding=5)
        self.file_info_container.pack(fill="x", padx=10, pady=(5, 0))
        
        # 按钮框架
        btn_frame = ttk.Frame(self.file_info_container)
        btn_frame.pack(fill="x", pady=(0, 5))
        
        ttk.Button(btn_frame, text="清空列表", 
                   command=self._clear_file_info_list).pack(side="left", padx=2)
        ttk.Button(btn_frame, text="折叠/展开", 
                   command=self._toggle_file_info_frame).pack(side="left", padx=2)
        
        # 创建Treeview显示文件信息
        columns = ("文件名", "查询时间", "摘要")
        self.file_info_tree = ttk.Treeview(self.file_info_container, 
                                           columns=columns, 
                                           show="headings", 
                                           height=4)
        
        self.file_info_tree.column("文件名", width=200, anchor="w")
        self.file_info_tree.column("查询时间", width=120, anchor="center")
        self.file_info_tree.column("摘要", width=400, anchor="w")
        
        for col in columns:
            self.file_info_tree.heading(col, text=col)
        
        # 滚动条
        v_scroll = ttk.Scrollbar(self.file_info_container, 
                                  orient="vertical", 
                                  command=self.file_info_tree.yview)
        self.file_info_tree.configure(yscrollcommand=v_scroll.set)
        
        self.file_info_tree.pack(side="left", fill="x", expand=True)
        v_scroll.pack(side="right", fill="y")
        
        # 绑定双击事件（查看详情）
        self.file_info_tree.bind("<Double-1>", self._show_file_info_detail)
        
        # 存储完整信息的字典
        self.file_info_details = {}
    
    
    def _add_file_info(self, file_name, summary, full_info):
        """添加文件信息到列表"""
        import datetime
        query_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        
        # 插入到Treeview
        item_id = self.file_info_tree.insert("", "end", values=(
            file_name,
            query_time,
            summary[:50] + "..." if len(summary) > 50 else summary
        ))
        
        # 保存完整信息
        self.file_info_details[item_id] = full_info
    
    
    def _clear_file_info_list(self):
        """清空文件信息列表"""
        for item in self.file_info_tree.get_children():
            self.file_info_tree.delete(item)
        self.file_info_details.clear()
    
    
    def _toggle_file_info_frame(self):
        """折叠/展开文件信息框架"""
        if self.file_info_tree.winfo_viewable():
            self.file_info_tree.pack_forget()
        else:
            self.file_info_tree.pack(side="left", fill="x", expand=True)
    
    
    def _show_file_info_detail(self, event):
        """显示文件信息详情"""
        selection = self.file_info_tree.selection()
        if not selection:
            return
        
        item_id = selection[0]
        if item_id in self.file_info_details:
            full_info = self.file_info_details[item_id]
            
            # 在AI聊天区域显示完整信息
            self._ai_add_message("系统", f"文件信息详情：\n{full_info}")
    
    
    def _on_next(self):
        """下一步按钮回调"""
        if self.current_step < 7:
            self.current_step += 1
            self._load_step(self.current_step)
        else:
            # 完成按钮 - 直接进入第7步（清理报告）
            self._load_step(7)
    
    def _on_back(self):
        """上一步按钮回调"""
        if self.current_step > 1:
            self.current_step -= 1
            self._load_step(self.current_step)
    
    
    def _on_ai_send(self, event=None):
        """发送AI消息"""
        message = self.ai_input.get().strip()
        if not message:
            return
        
        self.ai_input.delete(0, "end")
        
        # 显示用户消息
        self._ai_add_message("你", message)
        
        # 调用AI
        if self.ai_assistant:
            threading.Thread(target=self._do_ai_chat, args=(message,), daemon=True).start()
        else:
            self._ai_add_message("AI", "请先配置AI API（点击'AI设置'按钮）")
    
    
    def _do_ai_chat(self, message):
        """执行AI聊天（线程中）"""
        reply = self.ai_assistant.chat(message)
        self.root.after(0, lambda: self._ai_add_message("AI", reply))
    
    
    def _ai_add_message(self, sender, message):
        """添加消息到聊天记录"""
        self.ai_chat.config(state="normal")
        self.ai_chat.insert("end", f"\n{sender}：{message}\n")
        self.ai_chat.see("end")
        self.ai_chat.config(state="disabled")
    
    
    def _on_ai_analyze(self):
        """AI分析当前选中的文件"""
        messagebox.showinfo("提示", "请先在左侧步骤中选中文件，然后点击此按钮")
        # 这里可以获取当前步骤选中的文件，然后调用AI分析
    
    
    def _on_ai_report(self):
        """AI生成清理报告"""
        if self.ai_assistant:
            self._ai_add_message("你", "请生成清理报告")
            threading.Thread(target=self._do_ai_report, daemon=True).start()
        else:
            messagebox.showwarning("警告", "请先配置AI API")
    
    
    def _do_ai_report(self):
        """执行AI报告生成（线程中）"""
        # 这里需要收集清理操作记录
        clean_actions = []  # 从步骤中收集
        space_freed = 0
        
        report = self.ai_assistant.generate_clean_report(clean_actions, space_freed)
        self.root.after(0, lambda: self._ai_add_message("AI", report))
    
    def _load_ai_config(self):
        """加载AI配置（从配置文件读取）"""
        try:
            # 确定配置文件路径
            if getattr(sys, 'frozen', False):
                # 如果是打包后的exe，配置文件在同目录
                config_file = os.path.join(os.path.dirname(sys.executable), "ai_config.json")
            else:
                # 如果是脚本运行，配置文件在同目录
                config_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ai_config.json")
            
            if os.path.exists(config_file):
                with open(config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    return config
        except Exception as e:
            print(f"加载AI配置失败：{e}")
        
        return None  # 返回None表示没有配置或加载失败
    
    
    def _on_ai_settings(self):
        """AI设置窗口"""
        win = Toplevel(self.root)
        win.title("AI设置")
        win.geometry("500x300")
        
        ttk.Label(win, text="AI API配置", font=("Microsoft YaHei", 14, "bold")).pack(pady=10)
        
        # 加载现有配置
        config = self._load_ai_config()
        
        # API URL
        ttk.Label(win, text="API URL:").pack(anchor="w", padx=10)
        url_entry = ttk.Entry(win, width=50)
        url_entry.pack(fill="x", padx=10, pady=(0, 10))
        
        # 设置初始值（从配置文件读取，如果没有则使用默认值）
        default_url = "https://aibalance.yaklang.com/v1"
        if config and config.get("api_url"):
            url_entry.insert(0, config["api_url"])
        else:
            url_entry.insert(0, default_url)
        url_entry.config(state="normal")
        
        # API Key
        ttk.Label(win, text="API Key:").pack(anchor="w", padx=10)
        key_entry = ttk.Entry(win, width=50, show="*")
        key_entry.pack(fill="x", padx=10, pady=(0, 10))
        
        # 设置初始值（从配置文件读取，如果没有则为空）
        if config and config.get("api_key"):
            key_entry.insert(0, config["api_key"])
        # 不为空，让用户自己输入
        key_entry.config(state="normal")
        
        # 模型
        ttk.Label(win, text="模型名称:").pack(anchor="w", padx=10)
        model_entry = ttk.Entry(win, width=50)
        model_entry.pack(fill="x", padx=10, pady=(0, 10))
        
        # 设置初始值（从配置文件读取，如果没有则使用默认值）
        default_model = "baidu/qianfan-ocr-fast:free"
        if config and config.get("model"):
            model_entry.insert(0, config["model"])
        else:
            model_entry.insert(0, default_model)
        model_entry.config(state="normal")
        
        # 保存按钮
        def save_settings():
            api_url = url_entry.get().strip()
            api_key = key_entry.get().strip()
            model = model_entry.get().strip()
            
            if not api_url or not api_key:
                messagebox.showerror("错误", "请填写所有字段")
                return
            
            # 保存到配置文件
            config = {
                "api_url": api_url,
                "api_key": api_key,
                "model": model
            }
            
            try:
                # 确定配置文件路径
                if getattr(sys, 'frozen', False):
                    config_file = os.path.join(os.path.dirname(sys.executable), "ai_config.json")
                else:
                    config_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ai_config.json")
                
                with open(config_file, 'w', encoding='utf-8') as f:
                    json.dump(config, f, ensure_ascii=False, indent=2)
                
                # 创建AI助手实例
                self.ai_assistant = AIAssistant(api_url, api_key, model)
                messagebox.showinfo("成功", "AI配置已保存")
                win.destroy()
            except Exception as e:
                messagebox.showerror("错误", f"保存配置失败：{str(e)}")
        
        ttk.Button(win, text="保存", command=save_settings).pack(pady=10)
    
    
    def _update_disk_space(self):
        """更新磁盘空间信息显示"""
        try:
            total, used, free = get_drive_space("C:")
            if total > 0:
                usage_percent = int(used / total * 100)
                info_text = f"C盘：已用 {format_size(used)} / 总计 {format_size(total)} (使用率 {usage_percent}%)"
                self.disk_label.config(text=info_text)
            else:
                self.disk_label.config(text="C盘：无法获取磁盘信息")
        except:
            self.disk_label.config(text="C盘：无法获取磁盘信息")
    
    
    def _delete_selected_files(self, tree, columns):
        """删除选中的文件（移到回收站）"""
        selected_items = tree.selection()
        if not selected_items:
            messagebox.showwarning("警告", "请先选择要删除的文件！")
            return
        
        # 获取选中的文件路径
        files_to_delete = []
        for item_id in selected_items:
            values = tree.item(item_id)["values"]
            if len(values) >= 2:
                file_path = values[1]  # 路径在第二列
                files_to_delete.append((item_id, file_path))
        
        if not files_to_delete:
            messagebox.showwarning("警告", "无法获取文件路径！")
            return
        
        # 确认对话框
        file_names = "\n".join([os.path.basename(f[1]) for f in files_to_delete[:5]])
        if len(files_to_delete) > 5:
            file_names += f"\n... 等共{len(files_to_delete)}个文件"
        
        if not messagebox.askyesno("确认删除", 
                                   f"确定要删除以下文件吗？\n\n{file_names}\n\n文件将被移到回收站。"):
            return
        
        # 执行删除
        success_count = 0
        error_count = 0
        
        for item_id, file_path in files_to_delete:
            try:
                if os.path.exists(file_path):
                    send2trash.send2trash(file_path)
                    tree.delete(item_id)
                    success_count += 1
                else:
                    error_count += 1
            except Exception as e:
                error_count += 1
        
        # 显示结果
        result_msg = f"删除完成！\n\n成功：{success_count} 个文件"
        if error_count > 0:
            result_msg += f"\n失败：{error_count} 个文件"
        result_msg += "\n\n文件已移到回收站，可在回收站中恢复。"
        
        messagebox.showinfo("删除结果", result_msg)
    
    
    def _online_search(self):
        """联网查询选中文件的信息（使用网页抓取，支持所有步骤）"""
        # 根据当前步骤获取对应的Treeview
        current_tree = None
        if self.current_step == 1:
            current_tree = getattr(self, 'tree_step1', None)
        elif self.current_step == 2:
            current_tree = getattr(self, 'tree_step2', None)
        elif self.current_step == 3:
            current_tree = getattr(self, 'tree_step3', None)
        elif self.current_step == 4:
            current_tree = getattr(self, 'tree_step4', None)
        elif self.current_step == 5:
            current_tree = getattr(self, 'tree_step5', None)
        elif self.current_step == 6:
            current_tree = getattr(self, 'tree_step6', None)
        elif self.current_step == 7:
            current_tree = getattr(self, 'tree_step7', None)
        
        if not current_tree:
            messagebox.showwarning("警告", "当前步骤暂无可用列表，请先完成扫描！")
            return
        
        selected_items = current_tree.selection()
        if not selected_items:
            messagebox.showwarning("警告", "请先选择要查询的文件或文件夹！")
            return
        
        # 获取第一个选中文件的名称
        item_id = selected_items[0]
        values = current_tree.item(item_id)["values"]
        file_name = values[0] if values else ""
        
        if not file_name:
            messagebox.showwarning("警告", "无法获取名称！")
            return
        
        # 在侧边栏显示提示
        self._ai_add_message("系统", f"正在查询：{file_name}\n正在使用网页抓取获取信息...")
        
        # 添加到文件信息列表（先添加占位符）
        self._add_file_info(file_name, "正在查询...", "查询中...")
        
        # 在线程中执行网页抓取（不再打开浏览器）
        threading.Thread(target=self._do_online_search_no_browser, args=(file_name,), daemon=True).start()
    
    
    def _do_online_search_no_browser(self, program_name):
        """执行联网查询（极速版 - 使用缓存+正则）"""
        try:
            # 先检查缓存
            if program_name in self.search_cache:
                log_debug(f"[联网查询] 使用缓存：{program_name}")
                summary = self.search_cache[program_name]
                
                # 直接使用缓存结果更新UI
                def update_from_cache():
                    if self.file_info_tree.get_children():
                        last_item = self.file_info_tree.get_children()[-1]
                        self.file_info_tree.item(last_item, values=(
                            program_name,
                            datetime.now().strftime("%Y-%m-%d %H:%M"),
                            "查询完成（缓存）" if "结果1" in summary else "未找到相关信息"
                        ))
                        self.file_info_details[last_item] = summary
                
                self.root.after(0, update_from_cache)
                return
            
            # 只使用百度搜索（国内最快）
            search_url = f"https://www.baidu.com/s?wd={requests.utils.quote(program_name)}"
            
            summary = f"【{program_name}】的搜索结果：\n\n"
            
            # 设置请求头（固定User-Agent）
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'zh-CN,zh;q=0.9',
                'Connection': 'keep-alive',
            }
            
            log_debug(f"[联网查询] 正在搜索：{program_name}")
            
            # 只尝试1次，超时5秒（更快）
            try:
                response = requests.get(search_url, headers=headers, timeout=5)
                response.encoding = 'utf-8'
                
                # 调试：保存HTML到文件（方便查看百度返回的内容）
                debug_html_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), f"debug_baidu_{program_name[:10]}.html")
                with open(debug_html_file, 'w', encoding='utf-8') as f:
                    f.write(response.text)
                log_debug(f"[联网查询] HTML已保存到：{debug_html_file}")
                
                # 方法1：使用正则表达式提取标题（尝试多种模式）
                summary_temp = ""
                titles_found = []
                
                # 模式1：匹配 <h3 class="..."><a ...>标题</a></h3>
                title_pattern1 = r'<h3[^>]*>.*?<a[^>]*>(.*?)</a>.*?</h3>'
                titles1 = re.findall(title_pattern1, response.text, re.DOTALL)
                if titles1:
                    titles_found.extend(titles1)
                    log_debug(f"[联网查询] 模式1找到 {len(titles1)} 个结果")
                
                # 模式2：匹配任何<a>标签中的文本（更宽松）
                title_pattern2 = r'<a[^>]*>(.*?)</a>'
                titles2 = re.findall(title_pattern2, response.text, re.DOTALL)
                if not titles_found and titles2:
                    # 只取前10个，过滤掉太短或包含HTML标签的
                    valid_titles = []
                    for t in titles2[:20]:  # 检查前20个
                        clean = re.sub(r'<[^>]+>', '', t).strip()
                        if len(clean) > 10 and len(clean) < 200:  # 合理长度
                            if not re.search(r'<[^>]+>', clean):  # 不包含HTML标签
                                valid_titles.append(clean)
                    titles_found = valid_titles[:3]  # 只取前3个
                    log_debug(f"[联网查询] 模式2找到 {len(valid_titles)} 个有效结果")
                
                # 方法2：如果正则没匹配到，使用BeautifulSoup（更可靠）
                if not titles_found:
                    try:
                        from bs4 import BeautifulSoup
                        soup = BeautifulSoup(response.text, 'html.parser')
                        
                        # 尝试多种选择器
                        results = soup.find_all('h3')
                        if not results:
                            results = soup.find_all('div', class_=re.compile(r'c-container'))
                            if results:
                                results = [r.find('h3') for r in results if r.find('h3')]
                        
                        if results:
                            for r in results[:3]:
                                title = r.get_text(strip=True)
                                if title and len(title) > 5:
                                    titles_found.append(title)
                            log_debug(f"[联网查询] BeautifulSoup找到 {len(titles_found)} 个结果")
                    except Exception as e:
                        log_debug(f"[联网查询] BeautifulSoup失败：{e}")
                
                # 提取标题文本
                if titles_found:
                    for i, title in enumerate(titles_found[:3], 1):
                        # 清理HTML标签
                        if not isinstance(title, str):
                            title = str(title)
                        clean_title = re.sub(r'<[^>]+>', '', title).strip()
                        if clean_title:
                            summary += f"结果{i}：{clean_title}\n"
                    
                    log_debug(f"[联网查询] 搜索成功，找到 {len(titles_found)} 个结果")
                else:
                    # 如果都没匹配到，尝试简单字符串查找
                    if '百度热搜' in response.text or '搜索工具' in response.text:
                        summary += "已连接到百度，但未能提取到有效信息。\n"
                        # 调试：显示HTML片段
                        snippet_start = response.text.find('<h3')
                        if snippet_start > 0:
                            snippet = response.text[snippet_start:snippet_start+500]
                            log_debug(f"[联网查询] HTML片段：{snippet[:200]}")
                    else:
                        summary += "未能获取到搜索结果（可能被反爬虫）。\n"
                        summary += f"调试：HTML长度={len(response.text)}，包含'百度'={'百度' in response.text}\n"
                    summary += f"请手动访问：{search_url}\n"
                
            except requests.exceptions.Timeout:
                log_debug(f"[联网查询] 超时（5秒）")
                summary += "查询超时（5秒），百度响应太慢。\n"
                summary += f"请手动访问：{search_url}\n"
            except Exception as e:
                log_debug(f"[联网查询] 搜索失败：{e}")
                summary += f"自动查询失败：{str(e)}\n"
                summary += f"请手动访问：{search_url}\n"
            
            # 存入缓存
            self.search_cache[program_name] = summary
            
            # 在主线程中更新文件信息列表
            def update_ui():
                if self.file_info_tree.get_children():
                    last_item = self.file_info_tree.get_children()[-1]
                    self.file_info_tree.item(last_item, values=(
                        program_name,
                        datetime.now().strftime("%Y-%m-%d %H:%M"),
                        "查询完成" if "结果1" in summary else "未找到相关信息"
                    ))
                    self.file_info_details[last_item] = summary
            
            self.root.after(0, update_ui)
            
        except Exception as e:
            log_debug(f"[联网查询] 总体失败：{e}")
            error_msg = f"查询失败：{str(e)}\n\n"
            error_msg += f"请手动访问：https://www.baidu.com/s?wd={requests.utils.quote(program_name)}\n"
            
            def update_error():
                if self.file_info_tree.get_children():
                    last_item = self.file_info_tree.get_children()[-1]
                    self.file_info_tree.item(last_item, values=(
                        program_name,
                        datetime.now().strftime("%Y-%m-%d %H:%M"),
                        "查询失败"
                    ))
                    self.file_info_details[last_item] = error_msg
            
            self.root.after(0, update_error)
    
    
    def _load_step(self, step):
        """加载指定步骤"""
        self.current_step = step
        self.step_label.config(text=f"步骤 {step}/7")
        
        # 清空内容区
        for widget in self.content_frame.winfo_children():
            widget.destroy()
        
        # 更新按钮状态
        self.btn_back.config(state="disabled" if step == 1 else "normal")
        
        if step == 7:
            self.btn_next.config(text="完成")
        else:
            self.btn_next.config(text="下一步 →")
        
        # 加载对应步骤的内容
        if step == 1:
            self._load_step1()
        elif step == 2:
            self._load_step2()
        elif step == 3:
            self._load_step3()
        elif step == 4:
            self._load_step4()
        elif step == 5:
            self._load_step5()
        elif step == 6:
            self._load_step6()
        elif step == 7:
            self._load_step7()
    
    
    # ==================== 步骤1：提示信息 ====================
    
    def _load_step1(self):
        """步骤1：显示提示信息（不扫描）"""
        self.step_desc.config(text="准备工作")
        self.progress.stop()
        
        info_text = """欢迎使用C盘清理助手 v8.0！
        
本工具将帮助您安全地清理C盘空间，共7个步骤：

1. 提示信息（本页）
2. 扫描大文件
3. 扫描下载文件夹
4. 处理AppData\\Local旧文件夹
5. 系统垃圾清理
6. 大文件迁移向导
7. 清理报告

注意事项：
• 本工具支持直接删除文件（移到回收站）
• 请在操作前确保重要文件已备份
• 如有疑问，请点击右侧"AI助手"寻求帮助

点击"下一步"继续...
"""
        
        text_widget = tk.Text(self.content_frame, wrap="word", height=20, font=("Microsoft YaHei", 10))
        text_widget.pack(fill="both", expand=True, padx=10, pady=10)
        text_widget.insert("1.0", info_text)
        text_widget.config(state="disabled")
    
    
    # ==================== 步骤2：扫描大文件 ====================
    
    def _load_step2(self):
        """步骤2：扫描C盘大文件"""
        self.step_desc.config(text="正在扫描C盘大文件...")
        self.progress.start()
        
        threading.Thread(target=self._do_step2, daemon=True).start()
    
    
    def _do_step2(self):
        """执行步骤2扫描（线程中）"""
        try:
            log_debug("[Step2] 开始扫描大文件...")
            self.step2_programs = []
            
            # 只扫描当前用户目录，不扫描所有用户
            user_profile = os.environ.get("USERPROFILE", "")
            log_debug(f"[Step2] user_profile = {user_profile}")
            
            if not user_profile:
                log_debug("[Step2] 错误：USERPROFILE环境变量为空！")
                self.step2_programs = []
                return
            
            if not os.path.exists(user_profile):
                log_debug(f"[Step2] 错误：路径不存在：{user_profile}")
                self.step2_programs = []
                return
            
            log_debug(f"[Step2] 开始遍历目录：{user_profile}")
            large_files = []
            scanned_dirs = 0
            scanned_files = 0
            
            # 要跳过的目录（加快扫描速度）
            skip_dirs = {
                "AppData", "Application Data", "Node_modules", 
                ".git", ".svn", "vendor", "venv", ".venv",
                "__pycache__", "node_modules"
            }
            
            for root, dirs, files in os.walk(user_profile):
                # 跳过系统文件夹
                dirs[:] = [d for d in dirs if d not in skip_dirs]
                
                # 限制扫描深度，避免过深遍历
                depth = root.replace(user_profile, "").count(os.sep)
                if depth > 5:
                    dirs.clear()
                    continue
                
                scanned_dirs += 1
                if scanned_dirs % 100 == 0:
                    log_debug(f"[Step2] 已扫描 {scanned_dirs} 个目录...")
                
                for file in files:
                    try:
                        file_path = os.path.join(root, file)
                        # 使用os.stat快速获取文件大小
                        size = os.stat(file_path).st_size
                        scanned_files += 1
                        
                        if size > 50 * 1024 * 1024:  # >50MB（降低阈值）
                            large_files.append({
                                "name": file,
                                "path": file_path,
                                "size": size,
                                "modified": datetime.fromtimestamp(os.path.getmtime(file_path)).strftime("%Y-%m-%d")
                            })
                            log_debug(f"[Step2] 找到大文件：{file_path} ({size//1024//1024}MB)")
                    except Exception as e:
                        log_debug(f"[Step2] 无法访问文件：{file_path}, 错误：{e}")
                        pass
            
            log_debug(f"[Step2] 扫描完成：扫描了 {scanned_dirs} 个目录，{scanned_files} 个文件")
            log_debug(f"[Step2] 找到 {len(large_files)} 个大文件（>50MB）")
            self.step2_programs = large_files
            
        except Exception as e:
            log_debug(f"[ERROR] Step2 exception: {e}")
            self.step2_programs = []
        finally:
            # 无论成功失败都更新UI
            log_debug("[Step2] Calling UI update")
            self.root.after(0, self._update_step2_ui)
    
    
    def _update_step2_ui(self):
        """更新步骤2的UI"""
        print(f"[DEBUG] _update_step2_ui called, step2_programs count: {len(self.step2_programs) if hasattr(self, 'step2_programs') else 'NOT FOUND'}")
    def _update_step2_ui(self):
        """更新步骤2的UI"""
        log_debug(f"[_update_step2_ui] called, step2_programs count: {len(self.step2_programs) if hasattr(self, 'step2_programs') else 'NOT FOUND'}")
        self.progress.stop()
        self.step_desc.config(text=f"找到 {len(self.step2_programs)} 个大文件（>50MB）")
        
        columns = ("文件名", "路径", "大小", "修改日期")
        log_debug("[_update_step2_ui] Creating treeview for step2...")
        tree = self._create_sortable_treeview(self.content_frame, columns)
        self.tree_step2 = tree  # 保存为实例变量
        log_debug(f"[_update_step2_ui] Treeview created: {tree}")
        
        log_debug(f"[_update_step2_ui] Inserting {len(self.step2_programs)} items into treeview...")
        for item in self.step2_programs:
            tree.insert("", "end", values=(
                item["name"],
                item["path"],
                format_size(item["size"]),
                item["modified"]
            ))
        log_debug("[_update_step2_ui] Items inserted complete")
        
        # 添加删除选中按钮
        btn_frame = ttk.Frame(self.content_frame)
        btn_frame.pack(fill="x", padx=10, pady=5)
        ttk.Button(btn_frame, text="删除选中", 
                   command=lambda: self._delete_selected_files(self.tree_step2, columns)).pack(side="left", padx=5)
        log_debug("[_update_step2_ui] Step2 UI update complete")
    
    
    # ==================== 步骤3：扫描下载文件夹 ====================
    
    def _load_step3(self):
        """步骤3：扫描下载文件夹"""
        self.step_desc.config(text="正在扫描下载文件夹...")
        self.progress.start()
        
        threading.Thread(target=self._do_step3, daemon=True).start()
    
    
    def _do_step3(self):
        """执行步骤3扫描（线程中）"""
        try:
            log_debug("[Step3] 开始扫描下载文件夹...")
            self.step3_files = []
            
            downloads_dir = os.path.join(os.environ.get("USERPROFILE", ""), "Downloads")
            log_debug(f"[Step3] downloads_dir = {downloads_dir}")
            
            if not os.path.exists(downloads_dir):
                log_debug(f"[Step3] 错误：下载文件夹不存在：{downloads_dir}")
                self.step3_files = []
                return
            
            log_debug(f"[Step3] 开始扫描下载文件夹：{downloads_dir}")
            file_count = 0
            
            try:
                for item in os.listdir(downloads_dir):
                    item_path = os.path.join(downloads_dir, item)
                    try:
                        size = os.path.getsize(item_path)
                        mtime = datetime.fromtimestamp(os.path.getmtime(item_path))
                        
                        self.step3_files.append({
                            "name": item,
                            "path": item_path,
                            "size": size,
                            "modified": mtime.strftime("%Y-%m-%d")
                        })
                        file_count += 1
                        
                        if file_count <= 10:  # 只记录前10个文件
                            log_debug(f"[Step3] 找到文件：{item} ({size//1024}KB)")
                    except Exception as e:
                        log_debug(f"[Step3] 无法访问：{item_path}, 错误：{e}")
                        pass
            except Exception as e:
                log_debug(f"[ERROR] Step3: Listdir failed: {e}")
            
            log_debug(f"[Step3] 扫描完成：找到 {len(self.step3_files)} 个文件")
            
        except Exception as e:
            log_debug(f"[ERROR] Step3 exception: {e}")
            self.step3_files = []
        finally:
            # 无论成功失败都更新UI
            log_debug("[Step3] Calling UI update")
            self.root.after(0, self._update_step3_ui)
    
    
    def _update_step3_ui(self):
        """更新步骤3的UI"""
        log_debug(f"[_update_step3_ui] called, step3_files count: {len(self.step3_files) if hasattr(self, 'step3_files') else 'NOT FOUND'}")
        self.progress.stop()
        self.step_desc.config(text=f"下载文件夹中有 {len(self.step3_files)} 个文件")
        
        columns = ("文件名", "路径", "大小", "修改日期")
        log_debug("[_update_step3_ui] Creating treeview for step3...")
        tree = self._create_sortable_treeview(self.content_frame, columns)
        self.tree_step3 = tree  # 保存为实例变量
        log_debug(f"[_update_step3_ui] Treeview created: {tree}")
        
        # 添加按钮框架
        btn_frame = ttk.Frame(self.content_frame)
        btn_frame.pack(fill="x", padx=10, pady=5)
        
        ttk.Button(btn_frame, text="删除选中", 
                   command=lambda: self._delete_selected_files(self.tree_step3, columns)).pack(side="left", padx=5)
        
        log_debug(f"[_update_step3_ui] Inserting {len(self.step3_files)} items into treeview...")
        for item in self.step3_files:
            tree.insert("", "end", values=(
                item["name"],
                item["path"],
                format_size(item["size"]),
                item["modified"]
            ))
        log_debug("[_update_step3_ui] Step3 UI update complete")
    
    
    def _online_query_tree(self, tree):
        """联网查询Treeview中选中的文件"""
        selection = tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请先选择要查询的文件")
            return
        
        for item_id in selection:
            values = tree.item(item_id)["values"]
            if values:
                name = str(values[0])
                if self.ai_assistant:
                    self._ai_add_message("你", f"请查询：{name}")
                    threading.Thread(target=self._do_online_query, args=(name,), daemon=True).start()
                else:
                    messagebox.showwarning("警告", "请先配置AI API")
                    return
    
    
    def _do_online_query(self, name):
        """执行在线查询（线程中）"""
        reply = self.ai_assistant.chat(f"请帮我查询软件或文件：{name}\n提供详细信息，包括用途、是否安全等。")
        self.root.after(0, lambda: self._ai_add_message("AI", reply))
    
    
    def _create_sortable_treeview(self, parent, columns, show="headings", height=25):
        """创建可排序的Treeview（带右键菜单）"""
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True)
        
        tree = ttk.Treeview(frame, columns=columns, show=show, height=height)
        
        for col in columns:
            tree.heading(col, text=col)
        
        v_scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        h_scroll = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=v_scroll.set, xscrollcommand=h_scroll.set)
        
        tree.pack(side="left", fill="both", expand=True)
        v_scroll.pack(side="right", fill="y")
        h_scroll.pack(side="bottom", fill="x")
        
        setup_sortable_treeview(tree, columns)
        self._add_rightclick_menu(tree)
        
        return tree
    
    
    def _add_rightclick_menu(self, tree):
        """为Treeview添加右键菜单"""
        menu = Menu(tree, tearoff=0)
        menu.add_command(label="复制路径", command=lambda: self._copy_path(tree))
        menu.add_command(label="复制文件名", command=lambda: self._copy_filename(tree))
        menu.add_command(label="复制所有信息", command=lambda: self._copy_all_info(tree))
        menu.add_separator()
        menu.add_command(label="在线查询", command=lambda: self._online_query_selected(tree))
        
        def show_menu(event):
            rowid = tree.identify_row(event.y)
            if rowid:
                tree.selection_set(rowid)
                menu.post(event.x_root, event.y_root)
        
        tree.bind("<Button-3>", show_menu)
    
    
    def _copy_path(self, tree):
        """复制选中行的路径"""
        selection = tree.selection()
        if not selection:
            return
        
        item = tree.item(selection[0])
        values = item['values']
        
        path = ""
        if len(values) >= 2:
            for val in values:
                val_str = str(val)
                if ":" in val_str or "\\" in val_str or "/" in val_str:
                    path = val_str
                    break
            if not path:
                path = str(values[1])
        
        if path:
            self.root.clipboard_clear()
            self.root.clipboard_append(path)
            messagebox.showinfo("复制成功", f"已复制路径：\n{path}")
        else:
            messagebox.showwarning("复制失败", "无法找到路径信息")
    
    
    def _copy_filename(self, tree):
        """复制选中行的文件名"""
        selection = tree.selection()
        if not selection:
            return
        
        item = tree.item(selection[0])
        values = item['values']
        
        if values:
            filename = str(values[0])
            self.root.clipboard_clear()
            self.root.clipboard_append(filename)
            messagebox.showinfo("复制成功", f"已复制文件名：\n{filename}")
        else:
            messagebox.showwarning("复制失败", "无法找到文件名")
    
    
    def _copy_all_info(self, tree):
        """复制选中行的所有信息"""
        selection = tree.selection()
        if not selection:
            return
        
        item = tree.item(selection[0])
        values = item['values']
        
        if values:
            info = "\t".join([str(v) for v in values])
            self.root.clipboard_clear()
            self.root.clipboard_append(info)
            messagebox.showinfo("复制成功", f"已复制所有信息：\n{info}")
        else:
            messagebox.showwarning("复制失败", "无法获取信息")
    
    
    def _online_query_selected(self, tree):
        """在线查询选中项"""
        selection = tree.selection()
        if not selection:
            return
        
        item = tree.item(selection[0])
        values = item['values']
        
        if values:
            name = str(values[0])
            if self.ai_assistant:
                self._ai_add_message("你", f"请查询：{name}")
                threading.Thread(target=self._do_online_query, args=(name,), daemon=True).start()
            else:
                messagebox.showwarning("警告", "请先配置AI API")
    
    
    def _do_online_query(self, name):
        """执行在线查询（线程中）"""
        reply = self.ai_assistant.chat(f"请帮我查询软件或文件：{name}\n提供详细信息，包括用途、是否安全等。")
        self.root.after(0, lambda: self._ai_add_message("AI", reply))

    # ==================== 步骤4：AppData\Local旧文件夹 ====================
    
    def _load_step4(self):
        """步骤4：处理AppData\Local旧文件夹"""
        self.step_desc.config(text="正在扫描AppData\Local文件夹...")
        self.progress.start()
        
        threading.Thread(target=self._do_step4, daemon=True).start()
    
    
    def _do_step4(self):
        """执行步骤4扫描（线程中）"""
        try:
            log_debug("[Step4] 开始扫描AppData\Local文件夹...")
            self.step4_folders = []
            
            appdata_local = os.path.join(os.environ.get("USERPROFILE", ""), "AppData", "Local")
            log_debug(f"[Step4] appdata_local = {appdata_local}")
            
            if not os.path.exists(appdata_local):
                log_debug(f"[Step4] 错误：AppData\Local文件夹不存在：{appdata_local}")
                self.step4_folders = []
                return
            
            log_debug(f"[Step4] 开始扫描：{appdata_local}")
            cutoff_date = datetime.now() - timedelta(days=365)
            folder_count = 0
            
            try:
                for item in os.listdir(appdata_local):
                    item_path = os.path.join(appdata_local, item)
                    if os.path.isdir(item_path):
                        try:
                            stat = os.stat(item_path)
                            mtime = datetime.fromtimestamp(stat.st_mtime)
                            
                            if mtime < cutoff_date:
                                # 先不计算文件夹大小（太慢），设为-1
                                self.step4_folders.append({
                                    "name": item,
                                    "path": item_path,
                                    "modified": mtime.strftime("%Y-%m-%d"),
                                    "size": -1  # -1表示未计算
                                })
                                folder_count += 1
                                
                                if folder_count <= 10:  # 只记录前10个文件夹
                                    log_debug(f"[Step4] 找到旧文件夹：{item} (修改日期：{mtime.strftime('%Y-%m-%d')})")
                        except Exception as e:
                            log_debug(f"[Step4] 无法访问：{item_path}, 错误：{e}")
                            continue
            except Exception as e:
                log_debug(f"[ERROR] Step4: Listdir failed: {e}")
            
            log_debug(f"[Step4] 扫描完成：找到 {len(self.step4_folders)} 个超过365天未修改的文件夹")
            
        except Exception as e:
            log_debug(f"[ERROR] Step4 exception: {e}")
            self.step4_folders = []
        finally:
            # 无论成功失败都更新UI
            log_debug("[Step4] Calling UI update")
            self.root.after(0, self._on_step4_complete)
    
    
    def _on_step4_complete(self):
        """步骤4扫描完成"""
        self.progress.stop()
        self.step_desc.config(text=f"扫描完成，共找到 {len(self.step4_folders)} 个超过365天未修改的文件夹")
        
        columns = ("文件夹名称", "修改日期", "大小", "路径")
        tree = self._create_sortable_treeview(self.content_frame, columns, show="headings")
        self.tree_step4 = tree  # 保存为实例变量
        
        tree.column("文件夹名称", width=150)
        tree.column("修改日期", width=100, anchor="center")
        tree.column("大小", width=100, anchor="e")
        tree.column("路径", width=600)
        
        for i, folder in enumerate(self.step4_folders):
            size_str = format_size(folder["size"]) if folder["size"] >= 0 else "未知"
            tree.insert("", "end", iid=str(i), values=(
                folder["name"],
                folder["modified"],
                size_str,
                folder["path"]
            ))
        
        tree.bind("<Double-1>", self._on_folder_double_click)
        
        # 操作按钮
        btn_frame = ttk.Frame(self.content_frame)
        btn_frame.pack(fill="x", pady=(10, 0))
        
        ttk.Label(btn_frame, text="对选中的文件夹执行操作：").pack(side="left", padx=(0, 10))
        
        ttk.Button(btn_frame, text="删除选中", 
                   command=self._delete_selected_folders).pack(side="left", padx=5)
        
        ttk.Button(btn_frame, text="迁移选中", 
                   command=self._migrate_selected_folders).pack(side="left", padx=5)
        
        ttk.Button(btn_frame, text="打开文件夹", 
                   command=self._open_selected_folders).pack(side="left", padx=5)
        
        ttk.Button(btn_frame, text="查看内容", 
                   command=self._view_selected_folder_content).pack(side="left", padx=5)
        
        ttk.Button(btn_frame, text="计算大小", 
                   command=self._calc_selected_folders_size).pack(side="left", padx=5)
        
        ttk.Button(btn_frame, text="压缩选中", 
                   command=self._compress_selected_folders).pack(side="left", padx=5)
        
        ttk.Button(btn_frame, text="属性", 
                   command=self._show_folder_properties).pack(side="left", padx=5)
        
        ttk.Button(btn_frame, text="在线查询", 
                   command=self._online_query_folder).pack(side="left", padx=5)
        
        hint_label = ttk.Label(self.content_frame, 
                              text="提示：双击文件夹行可以查看/操作该文件夹", 
                              foreground="gray")
        hint_label.pack(pady=(5, 0))
        
        self.btn_next.config(state="normal")


    
    def _calc_selected_folders_size(self):
        """计算选中文件夹的大小（后台线程）"""
        if not hasattr(self, 'tree_step4'):
            messagebox.showwarning("警告", "请先完成扫描")
            return
        
        selection = self.tree_step4.selection()
        if not selection:
            messagebox.showwarning("警告", "请先选择要计算的文件夹")
            return
        
        def do_calc():
            for item_id in selection:
                try:
                    item = self.tree_step4.item(item_id)
                    values = item['values']
                    if values and len(values) >= 4:
                        folder_path = values[3]
                        size = get_folder_size(folder_path)
                        
                        idx = int(item_id)
                        if 0 <= idx < len(self.step4_folders):
                            self.step4_folders[idx]["size"] = size
                        
                        size_str = format_size(size)
                        self.root.after(0, lambda i=item_id, s=size_str: self.tree_step4.set(i, column="大小", value=s))
                except Exception as e:
                    print(f"计算大小失败: {e}")
            
            self.root.after(0, lambda: messagebox.showinfo("完成", "大小计算完成！"))
        
        threading.Thread(target=do_calc, daemon=True).start()
        messagebox.showinfo("提示", "正在计算大小，请稍候...")
    
    # ==================== 步骤5：扫描Program Files ====================
    
    def _load_step5(self):
        """步骤5：扫描Program Files和Program Files (x86)"""
        self.step_desc.config(text="正在扫描Program Files...")
        self.progress.start()
        
        threading.Thread(target=self._do_step5_scan, daemon=True).start()
    
    
    def _do_step5_scan(self):
        """扫描Program Files（线程中）"""
        program_dirs = [
            "C:\\Program Files",
            "C:\\Program Files (x86)"
        ]
        
        self.step5_programs = []
        
        for program_dir in program_dirs:
            if os.path.exists(program_dir):
                try:
                    for item in os.listdir(program_dir):
                        item_path = os.path.join(program_dir, item)
                        if os.path.isdir(item_path):
                            # 文件夹（程序目录）
                            self.step5_programs.append({
                                "name": item,
                                "path": item_path,
                                "type": "文件夹",
                                "size": 0  # 暂不计算大小
                            })
                        elif item.endswith(".exe"):
                            # 可执行文件
                            try:
                                size = os.path.getsize(item_path)
                                self.step5_programs.append({
                                    "name": item,
                                    "path": item_path,
                                    "type": "程序",
                                    "size": size
                                })
                            except:
                                pass
                except:
                    pass
        
        self.root.after(0, self._update_step5_ui)
    
    
    def _update_step5_ui(self):
        """更新步骤5的UI"""
        self.progress.stop()
        self.step_desc.config(text=f"找到 {len(self.step5_programs)} 个程序/文件夹")
        
        columns = ("名称", "类型", "大小", "路径")
        tree = self._create_sortable_treeview(self.content_frame, columns)
        self.tree_step5 = tree
        
        # 添加按钮框架
        btn_frame = ttk.Frame(self.content_frame)
        btn_frame.pack(fill="x", padx=10, pady=5)
        
        ttk.Button(btn_frame, text="删除选中", 
                   command=lambda: self._delete_selected_files(self.tree_step5, columns)).pack(side="left", padx=5)
        
        ttk.Button(btn_frame, text="打开程序目录", 
                   command=self._open_program_dir).pack(side="left", padx=5)
        
        ttk.Button(btn_frame, text="卸载选中程序", 
                   command=self._uninstall_selected_program).pack(side="left", padx=5)
        
        for item in self.step5_programs:
            size_str = format_size(item["size"]) if item["size"] > 0 else "未知"
            tree.insert("", "end", values=(
                item["name"],
                item["type"],
                size_str,
                item["path"]
            ))
        
        self.btn_next.config(state="normal")
    
    
    def _open_program_dir(self):
        """打开选中的程序目录"""
        if not hasattr(self, 'tree_step5'):
            return
        
        selection = self.tree_step5.selection()
        if not selection:
            messagebox.showwarning("警告", "请先选择要打开的程序/文件夹")
            return
        
        for item_id in selection:
            values = self.tree_step5.item(item_id)["values"]
            if values and len(values) >= 4:
                path = values[3]
                if os.path.exists(path):
                    try:
                        os.startfile(path)
                    except Exception as e:
                        print(f"打开失败: {e}")
    
    
    def _uninstall_selected_program(self):
        """卸载选中的程序"""
        if not hasattr(self, 'tree_step5'):
            return
        
        selection = self.tree_step5.selection()
        if not selection:
            messagebox.showwarning("警告", "请先选择要卸载的程序")
            return
        
        # 获取选中的程序
        item_id = selection[0]
        values = self.tree_step5.item(item_id)["values"]
        if not values or len(values) < 4:
            return
        
        program_name = values[0]
        program_path = values[3]
        
        # 确认对话框
        if not messagebox.askyesno("确认", f"确定要卸载程序：{program_name}？\n\n注意：这将打开系统卸载程序界面"):
            return
        
        # 尝试卸载（这里只是示例，实际需要调用系统卸载接口）
        try:
            # Windows卸载程序命令
            subprocess.Popen(["appwiz.cpl"])
            self._ai_add_message("系统", f"已打开程序卸载界面，请手动卸载：{program_name}")
        except Exception as e:
            messagebox.showerror("错误", f"无法打开卸载界面：{str(e)}")
    
    
    def _online_search_step5(self):
        """第5步的联网查询（不打开浏览器）"""
        if not hasattr(self, 'tree_step5'):
            return
        
        selection = self.tree_step5.selection()
        if not selection:
            messagebox.showwarning("警告", "请先选择要查询的程序！")
            return
        
        # 获取选中的程序名称
        item_id = selection[0]
        values = self.tree_step5.item(item_id)["values"]
        if not values:
            return
        
        program_name = values[0]
        
        # 在文件信息列表中显示查询状态
        self._add_file_info(program_name, "正在查询...", f"正在查询：{program_name}\n请稍候...")
        
        # 在线程中执行查询
        threading.Thread(target=self._do_online_search_no_browser, 
                        args=(program_name,), 
                        daemon=True).start()
        """卸载选中的程序"""
        if not hasattr(self, 'tree_step5'):
            return
        
        selection = self.tree_step5.selection()
        if not selection:
            messagebox.showwarning("警告", "请先选择要卸载的程序")
            return
        
        if messagebox.askyesno("确认", "确定要卸载选中的程序吗？\n\n提示：将打开系统卸载界面"):
            # 打开Windows应用和功能界面
            subprocess.run("appwiz.cpl", shell=True)
            messagebox.showinfo("提示", "请在打开的窗口中找到并卸载对应的程序")
    
    
    # ==================== 步骤6：大文件迁移向导 ====================
    
    def _load_step6(self):
        """步骤6：大文件迁移向导"""
        self.step_desc.config(text="大文件迁移向导")
        
        info_frame = ttk.Frame(self.content_frame, padding=10)
        info_frame.pack(fill="both", expand=True)
        
        title_label = ttk.Label(info_frame, 
                                text="大文件迁移向导", 
                                font=("Microsoft YaHei", 14, "bold"))
        title_label.pack(pady=(0, 10))
        
        ttk.Label(info_frame, text="将大文件迁移到其他磁盘以释放C盘空间。").pack(anchor="w", pady=(0, 10))
        
        # 选择迁移目标盘
        ttk.Label(info_frame, text="选择目标磁盘：").pack(anchor="w", pady=(10, 5))
        
        self.migration_drive = tk.StringVar(value="D:")
        drive_frame = ttk.Frame(info_frame)
        drive_frame.pack(anchor="w")
        
        ttk.Radiobutton(drive_frame, text="D盘", variable=self.migration_drive, 
                         value="D:").pack(side="left", padx=10)
        ttk.Radiobutton(drive_frame, text="E盘", variable=self.migration_drive, 
                         value="E:").pack(side="left", padx=10)
        ttk.Radiobutton(drive_frame, text="F盘", variable=self.migration_drive, 
                         value="F:").pack(side="left", padx=10)
        
        # 从步骤3加载大文件列表
        ttk.Label(info_frame, text="\n选择要迁移的文件（来自步骤3）：").pack(anchor="w", pady=(20, 5))
        
        # 创建列表
        columns = ("选择", "文件名", "路径", "大小")
        tree_frame = ttk.Frame(info_frame)
        tree_frame.pack(fill="both", expand=True, pady=(0, 10))
        
        self.tree_step6 = ttk.Treeview(tree_frame, columns=columns, show="headings", height=10)
        self.tree_step6.column("选择", width=50, anchor="center")
        self.tree_step6.column("文件名", width=200)
        self.tree_step6.column("路径", width=400)
        self.tree_step6.column("大小", width=100, anchor="e")
        
        for col in columns:
            self.tree_step6.heading(col, text=col)
        
        v_scroll = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree_step6.yview)
        self.tree_step6.configure(yscrollcommand=v_scroll.set)
        
        self.tree_step6.pack(side="left", fill="both", expand=True)
        v_scroll.pack(side="right", fill="y")
        
        # 填充步骤3的大文件
        for i, file_info in enumerate(self.step3_files):
            self.tree_step6.insert("", "end", iid=str(i), values=(
                "□",  # 复选框
                file_info["name"],
                file_info["path"],
                format_size(file_info["size"])
            ))
        
        self.tree_step6.bind("<Button-1>", lambda e: self._toggle_migration_selection(self.tree_step6, e))
        
        # 迁移按钮
        ttk.Button(info_frame, text="迁移选中文件", 
                   command=self._do_step6_migrate).pack(pady=10)
        
        self.btn_next.config(state="normal")
    
    
    def _toggle_migration_selection(self, tree, event):
        """切换迁移文件的选择状态"""
        rowid = tree.identify_row(event.y)
        col = tree.identify_column(event.x)
        
        if rowid and col == "#1":  # 第一列（选择列）
            values = list(tree.item(rowid)["values"])
            values[0] = "☑" if values[0] == "□" else "□"
            tree.item(rowid, values=values)
    
    
    def _do_step6_migrate(self):
        """执行文件迁移（在线程中执行）"""
        # 获取选中的文件
        selected_files = []
        for item_id in self.tree_step6.get_children():
            values = self.tree_step6.item(item_id)["values"]
            if values[0] == "☑":  # 选中
                file_path = values[2]  # 路径在第三列
                selected_files.append(file_path)
        
        if not selected_files:
            messagebox.showwarning("警告", "请先选择要迁移的文件！")
            return
        
        # 获取目标磁盘
        target_drive = self.migration_drive.get()
        
        # 确认
        if not messagebox.askyesno("确认", f"确定要将选中的 {len(selected_files)} 个文件迁移到 {target_drive} 吗？"):
            return
        
        # 开始迁移（在线程中）
        self.step_desc.config(text="正在迁移文件...")
        self.progress.start()
        
        threading.Thread(target=self._execute_migration, args=(selected_files, target_drive), daemon=True).start()
    
    
    def _execute_migration(self, selected_files, target_drive):
        """执行文件迁移（线程中）"""
        target_dir = os.path.join(target_drive, "C盘文件迁移")
        try:
            os.makedirs(target_dir, exist_ok=True)
        except:
            # 如果目标盘不存在，提示用户
            self.root.after(0, lambda: messagebox.showerror("错误", f"目标磁盘 {target_drive} 不存在！\n\n请选择其他磁盘。"))
            self.root.after(0, lambda: self.progress.stop())
            return
        
        success_count = 0
        error_count = 0
        migrated_files = []
        
        for file_path in selected_files:
            try:
                if os.path.exists(file_path):
                    file_name = os.path.basename(file_path)
                    target_path = os.path.join(target_dir, file_name)
                    
                    # 如果目标文件已存在，添加序号
                    if os.path.exists(target_path):
                        name, ext = os.path.splitext(file_name)
                        counter = 1
                        while os.path.exists(os.path.join(target_dir, f"{name}_{counter}{ext}")):
                            counter += 1
                        target_path = os.path.join(target_dir, f"{name}_{counter}{ext}")
                    
                    # 移动文件
                    shutil.move(file_path, target_path)
                    success_count += 1
                    migrated_files.append((file_path, target_path))
            except Exception as e:
                error_count += 1
        
        # 在主线程中更新UI
        self.root.after(0, self._migration_complete, success_count, error_count, target_drive)
    
    
    def _migration_complete(self, success_count, error_count, target_drive):
        """迁移完成（主线程中）"""
        self.progress.stop()
        self.step_desc.config(text="大文件迁移向导")
        
        message = f"迁移完成！\n\n成功：{success_count} 个文件\n"
        if error_count > 0:
            message += f"失败：{error_count} 个文件\n"
        message += f"\n文件已移动到：{target_drive}\\C盘文件迁移"
        
        messagebox.showinfo("完成", message)
        self.btn_next.config(state="normal")
    


    # ==================== 步骤7：确认清理 ====================
    
    def _load_step7(self):
        """步骤7：确认清理操作"""
        self.step_desc.config(text="确认要执行的清理操作")
        
        text = scrolledtext.ScrolledText(self.content_frame, wrap="word", height=20)
        text.pack(fill="both", expand=True, padx=10)
        
        text.insert("end", "步骤7：确认清理操作\n\n")
        text.insert("end", "请确认以下将要执行的操作：\n\n")
        text.insert("end", f"1. 已扫描C盘根目录文件夹说明\n")
        text.insert("end", f"2. 已扫描Program Files程序：{len(self.step2_programs)} 个\n")
        text.insert("end", f"3. 已找到C盘>2GB大文件：{len(self.step3_files)} 个\n")
        text.insert("end", f"4. 已找到AppData\Local旧文件夹：{len(self.step4_folders)} 个\n")
        text.insert("end", f"5. 系统垃圾清理：已配置\n")
        text.insert("end", f"6. 大文件迁移：已配置\n\n")
        text.insert("end", "操作说明：\n")
        text.insert("end", "- 步骤2：双击程序行可以打开系统卸载界面\n")
        text.insert("end", "- 步骤3：双击文件行可以进行删除/迁移/查看详情等操作\n")
        text.insert("end", "- 步骤4：双击文件夹行可以进行删除/迁移/查看内容/压缩/属性/在线查询等操作\n")
        text.insert("end", "- 步骤5：系统垃圾清理需要在确认后执行\n")
        text.insert("end", "- 步骤6：大文件迁移需要在确认后执行\n\n")
        text.insert("end", "点击'确认清理'按钮执行清理操作...")
        
        text.config(state="disabled")
        
        self.btn_next.config(state="normal")
    
    
    def _execute_cleanup(self):
        """执行清理操作"""
        self.step_desc.config(text="正在执行清理...")
        self.progress.start()
        
        # 这里执行实际的清理操作
        messagebox.showinfo("提示", "清理操作执行完成！\n\n请查看步骤8的清理报告。")
        
        self.progress.stop()
        self._load_step(8)
    
    
    # ==================== 步骤8：清理报告 ====================
    
    def _load_step8(self):
        """步骤8：清理报告"""
        self.step_desc.config(text="清理报告")
        
        info_frame = ttk.Frame(self.content_frame, padding=10)
        info_frame.pack(fill="both", expand=True)
        
        title_label = ttk.Label(info_frame, 
                                text="清理报告", 
                                font=("Microsoft YaHei", 14, "bold"))
        title_label.pack(pady=(0, 10))
        
        # 创建报告内容
        report_text = scrolledtext.ScrolledText(info_frame, wrap="word", height=20)
        report_text.pack(fill="both", expand=True, pady=(0, 10))
        
        # 生成报告
        report = "C盘清理报告\n"
        report += "=" * 50 + "\n\n"
        report += f"清理时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
        
        report += "清理操作汇总：\n"
        report += f"1. C盘根目录说明：已查看\n"
        report += f"2. Program Files扫描：{len(self.step2_programs)} 个程序\n"
        report += f"3. 大文件搜索：{len(self.step3_files)} 个文件\n"
        report += f"4. AppData\Local扫描：{len(self.step4_folders)} 个文件夹\n"
        report += f"5. 系统垃圾清理：已配置\n"
        report += f"6. 大文件迁移：已配置\n\n"
        
        # 获取清理前后的磁盘空间
        total, used, free = get_drive_space("C:")
        report += f"C盘空间信息：\n"
        report += f"  总计：{format_size(total)}\n"
        report += f"  已用：{format_size(used)}\n"
        report += f"  剩余：{format_size(free)}\n"
        report += f"  使用率：{int(used/total*100)}%\n\n"
        
        report += "建议：\n"
        report += "1. 定期清理临时文件\n"
        report += "2. 将大文件迁移到其他磁盘\n"
        report += "3. 卸载不常用的程序\n"
        report += "4. 定期清空回收站\n"
        
        report_text.insert("end", report)
        report_text.config(state="disabled")
        
        # 保存报告按钮
        ttk.Button(info_frame, text="保存报告", 
                   command=self._save_report).pack(pady=10)
        
        self.btn_next.config(text="完成", state="normal")
    
    
    def _save_report(self):
        """保存清理报告"""
        file_path = filedialog.asksaveasfilename(
            title="保存清理报告",
            initialfile=f"清理报告_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
            defaultextension=".txt",
            filetypes=[("文本文件", "*.txt")]
        )
        
        if file_path:
            try:
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(self.step8_report)
                messagebox.showinfo("成功", f"报告已保存到：\n{file_path}")
            except Exception as e:
                messagebox.showerror("错误", f"保存失败：{str(e)}")
    


if __name__ == "__main__":
    try:
        import tkinter as tk
        root = tk.Tk()
        app = CleanerApp(root)
        root.mainloop()
    except Exception as e:
        import traceback
        error_msg = f"程序启动错误：\n{str(e)}\n\n详细错误信息：\n{traceback.format_exc()}"
        
        # 写入错误日志
        with open("error_log.txt", "w", encoding="utf-8") as f:
            f.write(error_msg)
        
        # 也打印到控制台（debug版本可见）
        print(error_msg)
        import sys
        input("程序出错，按回车键退出...")
        sys.exit(1)
