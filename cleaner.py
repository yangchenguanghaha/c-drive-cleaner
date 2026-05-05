"""
删除清理模块
负责安全删除文件/文件夹，带确认和进度回调
"""
import os
import shutil
import subprocess
import ctypes
import threading

def delete_items(items, callback=None, use_recycle_bin=False):
    """
    删除选中项
    items: [{"path": ...}, ...]
    callback: 进度回调 function(message)
    use_recycle_bin: True=送入回收站，False=永久删除
    返回: {"success": [路径列表], "failed": [(路径, 原因)], "total_size": 释放的字节数}
    """
    result = {"success": [], "failed": [], "total_size": 0}
    
    for i, item in enumerate(items):
        path = item["path"] if isinstance(item, dict) else item
        if callback:
            callback(f"正在处理 ({i+1}/{len(items)}): {os.path.basename(path)}")
        
        # 计算大小（用于统计）
        size = 0
        if os.path.isfile(path):
            try:
                size = os.path.getsize(path)
            except OSError:
                pass
        elif os.path.isdir(path):
            size = _get_dir_size(path)
        
        if use_recycle_bin:
            ok, msg = _delete_to_recycle_bin(path)
        else:
            ok, msg = _permanent_delete(path)
        
        if ok:
            result["success"].append(path)
            result["total_size"] += size
        else:
            result["failed"].append((path, msg))
    
    if callback:
        callback(f"完成！成功: {len(result['success'])}，失败: {len(result['failed'])}")
    
    return result

def _permanent_delete(path):
    """永久删除（不进回收站）"""
    try:
        if os.path.isfile(path):
            os.remove(path)
            return True, ""
        elif os.path.isdir(path):
            shutil.rmtree(path, ignore_errors=False)
            return True, ""
        else:
            return False, "路径不存在"
    except PermissionError:
        # 尝试用 PowerShell 强制删除
        return _force_delete_powershell(path)
    except Exception as e:
        return False, str(e)

def _force_delete_powershell(path):
    """用 PowerShell 强制删除（跳过占用文件）"""
    try:
        if os.path.isdir(path):
            ps_script = f'Get-ChildItem -Path "{path}" -Recurse -ErrorAction SilentlyContinue | Remove-Item -Force -ErrorAction SilentlyContinue; Remove-Item -Path "{path}" -Recurse -Force -ErrorAction SilentlyContinue'
        else:
            ps_script = f'Remove-Item -Path "{path}" -Force -ErrorAction SilentlyContinue'
        
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script],
            capture_output=True, text=True, timeout=60
        )
        # 检查是否还存在
        if os.path.exists(path):
            return False, "文件可能被占用，无法删除"
        return True, ""
    except Exception as e:
        return False, str(e)

def _delete_to_recycle_bin(path):
    """删除到回收站（可恢复）"""
    try:
        # 使用 Shell COM 对象送入回收站
        ps_script = f'''
        $shell = New-Object -ComObject Shell.Application
        $folder = $shell.Namespace((Get-Item "{os.path.dirname(path)}").FullName)
        $item = $folder.ParseName("{os.path.basename(path)}")
        $item.InvokeVerb("delete")
        '''
        # 更可靠的方法：用 cmd 的 del /v 或者 PowerShell 的 Recycle
        ps_script2 = f'''
        Add-Type -AssemblyName Microsoft.VisualBasic
        [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteDirectory("{path}", "OnlyErrorDialogs", "SendToRecycleBin")
        '''
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script2],
            capture_output=True, text=True, timeout=60
        )
        if os.path.exists(path):
            return False, "无法送入回收站"
        return True, ""
    except Exception as e:
        return False, str(e)

def _get_dir_size(path):
    """计算文件夹大小"""
    total = 0
    try:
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

def preview_delete(items):
    """
    预览删除操作，返回预计释放的空间和文件数量
    """
    file_count = 0
    dir_count = 0
    total_size = 0
    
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
            size = _get_dir_size(path)
            total_size += size
    
    return {"file_count": file_count, "dir_count": dir_count, "total_size": total_size}

def delete_items_async(items, callback=None, use_recycle_bin=False):
    """异步删除，避免界面卡死"""
    def _worker():
        return delete_items(items, callback, use_recycle_bin)
    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    return t

def empty_recycle_bin(callback=None):
    """清空回收站"""
    try:
        ps_script = 'cmd.exe /c "rd /s /q C:\\$Recycle.Bin"'
        # 更安全的方法：用 Shell COM
        ps_script2 = '''
        $shell = New-Object -ComObject Shell.Application
        $recycle = $shell.Namespace(0xA)
        $recycle.Self.InvokeVerb("empty")
        '''
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script2],
            capture_output=True, text=True, timeout=120
        )
        if callback:
            callback("回收站已清空")
        return True, ""
    except Exception as e:
        return False, str(e)
