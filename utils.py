"""
工具函数模块
提供管理员提权、PowerShell执行、文件大小格式化等功能
"""
import ctypes
import subprocess
import os
import sys
import winreg
import threading

def is_admin():
    """检测是否以管理员权限运行"""
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False

def run_as_admin():
    """以管理员权限重新启动程序"""
    if is_admin():
        return True
    try:
        # 获取当前脚本路径
        script = os.path.abspath(sys.argv[0])
        ctypes.windll.shell32.ShellExecuteW(
            None, "runas", sys.executable, f'"{script}"', None, 1
        )
        sys.exit(0)
    except Exception as e:
        return False, str(e)
    return False

def format_size(bytes_val):
    """将字节数格式化为人类可读的字符串"""
    if bytes_val < 0:
        return "0 B"
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if bytes_val < 1024.0:
            return f"{bytes_val:.2f} {unit}"
        bytes_val /= 1024.0
    return f"{bytes_val:.2f} PB"

def get_folder_size(path):
    """计算文件夹大小（字节），异步友好"""
    total = 0
    try:
        for root, dirs, files in os.walk(path, topdown=True, onerror=None, followlinks=False):
            for f in files:
                try:
                    fp = os.path.join(root, f)
                    total += os.path.getsize(fp)
                except (OSError, TypeError):
                    continue
    except (OSError, TypeError):
        pass
    return total

def get_folder_size_async(path, callback=None):
    """异步计算文件夹大小，计算完成后调用 callback(size)"""
    def _worker():
        size = get_folder_size(path)
        if callback:
            callback(path, size)
    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    return t

def run_powershell(script, as_admin=False, wait=True):
    """
    执行 PowerShell 命令，返回 (stdout, stderr, exit_code)
    """
    cmd = [
        "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
        "-Command", script
    ]
    if as_admin:
        # 用 ShellExecute 提权执行
        script_escaped = script.replace('"', '`"')
        ps_cmd = f'powershell -NoProfile -ExecutionPolicy Bypass -Command "{script_escaped}"'
        ctypes.windll.shell32.ShellExecuteW(
            None, "runas", "cmd.exe", f'/c "{ps_cmd}"', None, 0
        )
        return "", "", 0
    
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=300
        )
        return result.stdout.strip(), result.stderr.strip(), result.returncode
    except subprocess.TimeoutExpired:
        return "", "命令执行超时", -1
    except Exception as e:
        return "", str(e), -1

def get_registry_software():
    """
    读取注册表中的已安装软件列表
    返回列表：[{"name": ..., "publisher": ..., "version": ..., "uninstall_string": ..., "registry_key": ..., "is_msiexec": ...}, ...]
    """
    software_list = []
    reg_paths = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    ]
    
    for hkey, path in reg_paths:
        try:
            key = winreg.OpenKey(hkey, path, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY)
        except FileNotFoundError:
            continue
        except Exception:
            continue
        
        try:
            subkey_count = winreg.QueryInfoKey(key)[0]
        except Exception:
            subkey_count = 0
        
        for i in range(subkey_count):
            try:
                subkey_name = winreg.EnumKey(key, i)
                subkey_path = f"{path}\\{subkey_name}"
                try:
                    subkey = winreg.OpenKey(hkey, subkey_path, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY)
                except Exception:
                    continue
                
                try:
                    display_name = winreg.QueryValueEx(subkey, "DisplayName")[0]
                except Exception:
                    display_name = ""
                
                if not display_name:
                    winreg.CloseKey(subkey)
                    continue
                
                try:
                    publisher = winreg.QueryValueEx(subkey, "Publisher")[0]
                except Exception:
                    publisher = ""
                
                try:
                    version = winreg.QueryValueEx(subkey, "DisplayVersion")[0]
                except Exception:
                    version = ""
                
                try:
                    uninstall_string = winreg.QueryValueEx(subkey, "UninstallString")[0]
                except Exception:
                    uninstall_string = ""
                
                try:
                    install_location = winreg.QueryValueEx(subkey, "InstallLocation")[0]
                except Exception:
                    install_location = ""
                
                is_msiexec = False
                if "{" in uninstall_string or "msiexec" in uninstall_string.lower():
                    is_msiexec = True
                
                software_list.append({
                    "name": display_name,
                    "publisher": publisher,
                    "version": version,
                    "uninstall_string": uninstall_string,
                    "install_location": install_location,
                    "registry_key": subkey_path,
                    "hkey": hkey,
                    "is_msiexec": is_msiexec,
                })
                winreg.CloseKey(subkey)
            except Exception:
                continue
        try:
            winreg.CloseKey(key)
        except Exception:
            pass
    
    return software_list

def find_software_by_path(path, software_list):
    """
    根据文件路径/文件夹路径，在软件列表中查找匹配的软件
    返回匹配的软件字典，未找到返回 None
    """
    path_lower = path.lower().rstrip('\\')
    
    for sw in software_list:
        # 匹配安装路径
        if sw.get("install_location"):
            sw_path = sw["install_location"].lower().rstrip('\\')
            if sw_path and (path_lower == sw_path or path_lower.startswith(sw_path)):
                return sw
        
        # 从卸载字符串中提取路径匹配
        if sw.get("uninstall_string"):
            ustr = sw["uninstall_string"].lower()
            # 从路径中提取软件名进行模糊匹配
            folder_name = os.path.basename(path_lower)
            if folder_name and folder_name in ustr:
                return sw
    
    # 模糊匹配：软件名包含在路径中
    folder_name = os.path.basename(path_lower)
    for sw in software_list:
        sw_name = sw["name"].lower()
        if folder_name and (folder_name in sw_name or sw_name in folder_name):
            return sw
    
    return None

def delete_file_or_folder(path, callback=None):
    """
    删除文件或文件夹（跳过占用文件）
    callback(progress_str) 可选进度回调
    返回 (success, failed_list)
    """
    failed = []
    try:
        if os.path.isfile(path):
            os.remove(path)
            if callback:
                callback(f"已删除文件: {path}")
        elif os.path.isdir(path):
            import shutil
            shutil.rmtree(path, ignore_errors=True)
            if callback:
                callback(f"已删除文件夹: {path}")
        return True, failed
    except Exception as e:
        failed.append((path, str(e)))
        return False, failed

def set_environment_variable(name, value, scope="User"):
    """
    设置环境变量
    scope: "User" 或 "Machine"
    """
    try:
        import ctypes.wintypes
        if scope == "User":
            reg_key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, r"Environment", 0,
                winreg.KEY_SET_VALUE
            )
        else:
            reg_key = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment",
                0, winreg.KEY_SET_VALUE
            )
        winreg.SetValueEx(reg_key, name, 0, winreg.REG_SZ, value)
        winreg.CloseKey(reg_key)
        
        # 广播环境变量变更消息
        ctypes.windll.user32.SendMessageW(0xFFFF, 0x001A, 0, 0)
        return True, ""
    except Exception as e:
        return False, str(e)
