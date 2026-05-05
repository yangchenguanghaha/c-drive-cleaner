"""
文件迁移模块
负责将文件/文件夹迁移到其他盘，使用 robocopy
"""
import os
import subprocess
import threading
import ctypes

def migrate_items(items, target_dir, callback=None, delete_after=True):
    """
    迁移选中项到目标目录
    items: [{"path": ...}, ...]
    target_dir: 目标目录路径
    callback: 进度回调 function(message)
    delete_after: 迁移后是否删除原文件
    返回: {"success": [], "failed": [], "total_size": 0}
    """
    result = {"success": [], "failed": [], "total_size": 0}
    
    # 确保目标目录存在
    os.makedirs(target_dir, exist_ok=True)
    
    for i, item in enumerate(items):
        path = item["path"] if isinstance(item, dict) else item
        name = os.path.basename(path)
        dst = os.path.join(target_dir, name)
        
        if callback:
            callback(f"正在迁移 ({i+1}/{len(items)}): {name}")
        
        # 执行 robocopy
        ok, msg = _robocopy_migrate(path, dst, callback)
        
        if ok:
            # 计算大小
            size = _get_size(path)
            result["success"].append({"src": path, "dst": dst, "size": size})
            result["total_size"] += size
            
            # 迁移后删除原文件
            if delete_after:
                if callback:
                    callback(f"删除原文件: {name}")
                _safe_delete(path)
        else:
            result["failed"].append((path, msg))
    
    if callback:
        callback(f"迁移完成！成功: {len(result['success'])}，失败: {len(result['failed'])}")
    
    return result

def _robocopy_migrate(src, dst, callback=None):
    """
    使用 robocopy 迁移文件
    返回: (success, error_message)
    """
    try:
        # robocopy 参数：
        # /E - 复制所有子目录（包括空目录）
        # /Z - 可重启模式
        # /R:2 - 失败重试2次
        # /W:3 - 重试间隔3秒
        # /MT:8 - 多线程8个
        # /NFL /NDL - 不记录文件名/目录名（减少输出）
        cmd = [
            "robocopy",
            src, dst,
            "/E", "/Z", "/R:2", "/W:3", "/MT:8",
            "/NFL", "/NDL", "/NJH", "/NJS"
        ]
        
        if callback:
            callback(f"执行: {' '.join(cmd)}")
        
        process = subprocess.run(
            cmd,
            capture_output=True, text=True, timeout=3600
        )
        
        # robocopy 退出码：0-7 都是成功（表示有不同程度的复制）
        # 8+ 表示失败
        if process.returncode < 8:
            return True, ""
        else:
            return False, process.stderr or "robocopy 执行失败"
    except subprocess.TimeoutExpired:
        return False, "迁移超时（>1小时）"
    except Exception as e:
        return False, str(e)

def _safe_delete(path):
    """安全删除（迁移后清理原文件）"""
    try:
        if os.path.isfile(path):
            os.remove(path)
        elif os.path.isdir(path):
            import shutil
            shutil.rmtree(path, ignore_errors=True)
        return True
    except Exception:
        return False

def _get_size(path):
    """计算路径大小"""
    total = 0
    try:
        if os.path.isfile(path):
            return os.path.getsize(path)
        for root, dirs, files in os.walk(path, topdown=True, onerror=None, followlinks=False):
            for f in files:
                try:
                    fp = os.path.join(root, f)
                    total += os.path.getsize(fp)
                except OSError:
                    continue
    except Exception:
        pass
    return total

def preview_migrate(items, target_dir):
    """
    预览迁移操作，返回预计迁移的大小和文件数量
    """
    total_size = 0
    file_count = 0
    dir_count = 0
    
    for item in items:
        path = item["path"] if isinstance(item, dict) else item
        if not os.path.exists(path):
            continue
        if os.path.isfile(path):
            file_count += 1
            try:
                total_size += os.path.getsize(path)
            except OSError:
                pass
        elif os.path.isdir(path):
            dir_count += 1
            total_size += _get_size(path)
    
    return {
        "file_count": file_count,
        "dir_count": dir_count,
        "total_size": total_size,
        "target_dir": target_dir,
    }

def migrate_items_async(items, target_dir, callback=None, delete_after=True):
    """异步迁移，避免界面卡死"""
    def _worker():
        return migrate_items(items, target_dir, callback, delete_after)
    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    return t

def update_env_var_after_migrate(migrated_items):
    """
    迁移后检查是否需要更新环境变量
    例如：迁移 .ollama 后设置 OLLAMA_MODELS
    """
    updated = []
    for item in migrated_items:
        src = item["src"] if isinstance(item, dict) else item
        dst = item["dst"] if isinstance(item, dict) else None
        name = os.path.basename(src).lower()
        
        if name == ".ollama" and dst:
            # 设置 OLLAMA_MODELS 环境变量
            try:
                import winreg
                key = winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER,
                    r"Environment", 0, winreg.KEY_SET_VALUE
                )
                winreg.SetValueEx(key, "OLLAMA_MODELS", 0, winreg.REG_SZ, dst)
                winreg.CloseKey(key)
                
                # 广播环境变量变更
                ctypes.windll.user32.SendMessageW(0xFFFF, 0x001A, 0, 0)
                updated.append(("OLLAMA_MODELS", dst))
            except Exception:
                pass
    return updated
