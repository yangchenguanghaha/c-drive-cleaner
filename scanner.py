"""
文件扫描模块
负责扫描指定路径下的文件和文件夹，并识别已安装软件
支持按时间筛选（筛选N天前修改的文件）
"""
import os
import threading
import time
from utils import get_folder_size, get_registry_software, find_software_by_path
from data import C_DRIVE_FOLDERS, USER_FOLDERS, APPDATA_SUBFOLDERS

class Scanner:
    def __init__(self):
        self.software_list = []
        self._cache_software = None
    
    def load_software_list(self):
        """加载已安装软件列表（缓存）"""
        if self._cache_software is None:
            self._cache_software = get_registry_software()
        self.software_list = self._cache_software
        return self.software_list
    
    def scan_path(self, path, callback=None, filter_days=None):
        """
        扫描指定路径，返回文件列表
        
        filter_days: 如果设置（如365），只返回修改时间在N天前的项目
        
        每个元素: {
            "name": 文件名/文件夹名,
            "path": 完整路径,
            "is_dir": 是否是文件夹,
            "size": 大小(字节), -1表示未计算,
            "type": "文件夹" | "文件" | "软件",
            "modified": 修改时间字符串,
            "modified_timestamp": 修改时间戳（秒）,
            "description": 用途说明,
            "checked": False,
            "size_calculated": False,
        }
        """
        items = []
        if not os.path.exists(path):
            return items
        
        # 加载软件列表（用于识别）
        self.load_software_list()
        
        try:
            entries = os.listdir(path)
        except PermissionError:
            if callback:
                callback("权限不足，无法扫描此路径")
            return items
        
        for entry in sorted(entries, key=lambda x: (not os.path.isdir(os.path.join(path, x)), x.lower())):
            full_path = os.path.join(path, entry)
            is_dir = os.path.isdir(full_path)
            
            # 获取修改时间
            try:
                mtime = os.path.getmtime(full_path)
                modified = time.strftime("%Y-%m-%d %H:%M", time.localtime(mtime))
            except OSError:
                modified = "未知"
                mtime = 0
            
            # 时间筛选：如果设置了 filter_days，只保留N天前修改的项目
            if filter_days and mtime > 0:
                days_old = (time.time() - mtime) / 86400  # 86400秒 = 1天
                if days_old < filter_days:
                    continue  # 跳过最近修改的文件
            
            # 判断类型
            item_type = "文件夹" if is_dir else "文件"
            software_info = None
            if is_dir:
                software_info = find_software_by_path(full_path, self.software_list)
                if software_info:
                    item_type = "软件"
            
            # 获取说明
            description = self._get_description(full_path, entry, is_dir)
            
            # 计算大小（文件直接算，文件夹异步算）
            if not is_dir:
                try:
                    size = os.path.getsize(full_path)
                except OSError:
                    size = -1
                size_calculated = True
            else:
                size = -1
                size_calculated = False
            
            items.append({
                "name": entry,
                "path": full_path,
                "is_dir": is_dir,
                "size": size,
                "size_calculated": size_calculated,
                "type": item_type,
                "software_info": software_info,
                "modified": modified,
                "modified_timestamp": mtime if mtime > 0 else 0,
                "description": description,
                "checked": False,
            })
        
        if callback:
            callback(f"扫描完成，共 {len(items)} 项")
        return items
    
    def _get_description(self, full_path, entry, is_dir):
        """获取文件/文件夹的用途说明"""
        # 检查 C盘根目录
        if full_path.startswith("C:\\") and len(full_path) > 3:
            parent = os.path.dirname(full_path)
            if parent.upper() == "C:\\" or parent == "C:/":
                if entry in C_DRIVE_FOLDERS:
                    return C_DRIVE_FOLDERS[entry]
        
        # 检查用户目录
        user_home = os.path.expanduser("~")
        if full_path.startswith(user_home):
            rel_path = os.path.relpath(full_path, user_home)
            parts = rel_path.split(os.sep)
            if parts[0] in USER_FOLDERS:
                return USER_FOLDERS[parts[0]]
        
        # 检查 AppData 子目录
        if "AppData" in full_path:
            return self._get_appdata_description(full_path)
        
        return ""
    
    def _get_appdata_description(self, full_path):
        """获取 AppData 子目录说明"""
        for key, desc in APPDATA_SUBFOLDERS.items():
            # key 格式如 "Local/Temp"
            appdata_path = os.path.join(os.environ.get("APPDATA", ""), "..", key)
            appdata_path = os.path.normpath(appdata_path)
            if full_path.startswith(appdata_path) or key.replace("/", "\\") in full_path:
                return desc
        return "应用程序数据，请谨慎删除。"
    
    def calculate_sizes_async(self, items, callback=None):
        """异步计算所有文件夹的大小"""
        def _worker():
            for item in items:
                if item["is_dir"] and not item["size_calculated"]:
                    size = get_folder_size(item["path"])
                    item["size"] = size
                    item["size_calculated"] = True
                    if callback:
                        callback(item)
        t = threading.Thread(target=_worker, daemon=True)
        t.start()
        return t
    
    def get_parent_path(self, path):
        """获取父路径，用于面包屑导航"""
        if not path or path == os.path.dirname(path):
            return None
        return os.path.dirname(path)
    
    def get_drive_list(self):
        """获取所有盘符"""
        import string
        drives = []
        for letter in string.ascii_uppercase:
            drive = f"{letter}:\\"
            if os.path.exists(drive):
                drives.append(drive)
        return drives
