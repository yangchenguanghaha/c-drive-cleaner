"""
软件卸载模块
负责卸载已安装软件，并清理残留文件和注册表项
"""
import os
import subprocess
import threading
import ctypes
import winreg

def uninstall_software(software_list, callback=None):
    """
    卸载选中的软件
    software_list: [{"name": ..., "uninstall_string": ..., "is_msiexec": ..., ...}, ...]
    callback: 进度回调 function(message)
    返回: {"success": [], "failed": [], "residual": []}
    """
    result = {"success": [], "failed": [], "residual": []}
    
    for i, sw in enumerate(software_list):
        name = sw.get("name", "未知软件")
        if callback:
            callback(f"正在卸载 ({i+1}/{len(software_list)}): {name}")
        
        ok, msg = _uninstall_single(sw, callback)
        
        if ok:
            result["success"].append(sw)
            if callback:
                callback(f"✓ {name} 卸载成功")
            
            # 扫描残留
            residuals = clean_residual(sw, callback)
            result["residual"].extend(residuals)
        else:
            result["failed"].append((sw, msg))
            if callback:
                callback(f"✗ {name} 卸载失败: {msg}")
    
    if callback:
        callback(f"卸载完成！成功: {len(result['success'])}，失败: {len(result['failed'])}")
    
    return result

def _uninstall_single(sw, callback=None):
    """
    卸载单个软件
    返回: (success, error_message)
    """
    uninstall_string = sw.get("uninstall_string", "")
    if not uninstall_string:
        return False, "无卸载命令"
    
    is_msiexec = sw.get("is_msiexec", False)
    
    try:
        if is_msiexec:
            # MSI 卸载：msiexec /x {GUID} /quiet /norestart
            # 提取 GUID
            guid = _extract_guid(uninstall_string)
            if not guid:
                return False, "无法提取 MSI GUID"
            
            cmd = f'msiexec.exe /x {guid} /quiet /norestart'
            if callback:
                callback(f"执行: {cmd}")
            
            # 用管理员权限运行
            result = _run_as_admin_ps(cmd)
        else:
            # EXE 卸载器
            # 解析卸载命令（可能带引号）
            exe_path, params = _parse_uninstall_string(uninstall_string)
            if not exe_path or not os.path.exists(exe_path):
                return False, "卸载程序不存在"
            
            # 添加静默卸载参数
            if params:
                full_cmd = f'"{exe_path}" {params} /S'
            else:
                full_cmd = f'"{exe_path}" /S'
            
            if callback:
                callback(f"执行: {full_cmd}")
            
            result = _run_as_admin_ps(full_cmd)
        
        return result
    except Exception as e:
        return False, str(e)

def _extract_guid(uninstall_string):
    """从卸载字符串中提取 MSI GUID"""
    import re
    # 匹配 {GUID} 格式
    match = re.search(r'\{[0-9A-Fa-f\-]+\}', uninstall_string)
    if match:
        return match.group(0)
    return None

def _parse_uninstall_string(uninstall_string):
    """解析卸载字符串，返回 (exe路径, 参数)"""
    uninstall_string = uninstall_string.strip()
    
    # 如果是 msiexec 开头，按 MSI 处理
    if "msiexec" in uninstall_string.lower():
        return None, None
    
    # 格式可能是："C:\Path\uninstall.exe" --param1 --param2
    if uninstall_string.startswith('"'):
        # 带引号路径
        end_quote = uninstall_string.index('"', 1)
        exe_path = uninstall_string[1:end_quote]
        params = uninstall_string[end_quote+1:].strip()
        return exe_path, params
    else:
        # 不带引号
        parts = uninstall_string.split(' ', 1)
        exe_path = parts[0]
        params = parts[1] if len(parts) > 1 else ""
        return exe_path, params

def _run_as_admin_ps(cmd):
    """
    用 PowerShell 提权运行命令
    返回: (success, error_message)
    """
    try:
        # 用 ShellExecute 提权执行命令
        ctypes.windll.shell32.ShellExecuteW(
            None, "runas", "cmd.exe", f'/c "{cmd}"', None, 0
        )
        return True, ""
    except Exception as e:
        return False, str(e)

def clean_residual(sw, callback=None):
    """
    卸载后清理残留文件和注册表项
    返回残留项列表
    """
    residuals = []
    
    # 清理安装目录残留
    install_loc = sw.get("install_location", "")
    if install_loc and os.path.exists(install_loc):
        try:
            import shutil
            shutil.rmtree(install_loc, ignore_errors=True)
            residuals.append(("文件夹", install_loc))
            if callback:
                callback(f"已清理残留文件夹: {install_loc}")
        except Exception:
            pass
    
    # 清理注册表残留
    reg_key = sw.get("registry_key", "")
    if reg_key:
        try:
            hkey = sw.get("hkey", winreg.HKEY_LOCAL_MACHINE)
            # 删除卸载注册表项
            key_parts = reg_key.rsplit("\\", 1)
            if len(key_parts) == 2:
                parent_key = winreg.OpenKey(hkey, key_parts[0], 0, winreg.KEY_WRITE | winreg.KEY_WOW64_64KEY)
                winreg.DeleteKey(parent_key, key_parts[1])
                residuals.append(("注册表", reg_key))
                if callback:
                    callback(f"已清理注册表残留: {reg_key}")
        except Exception:
            pass
    
    return residuals

def uninstall_software_async(software_list, callback=None):
    """异步卸载，避免界面卡死"""
    def _worker():
        return uninstall_software(software_list, callback)
    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    return t

def is_software(path, software_list):
    """
    判断路径是否对应已安装软件
    返回: (is_sw, software_info)
    """
    from utils import find_software_by_path
    sw = find_software_by_path(path, software_list)
    if sw:
        return True, sw
    return False, None
