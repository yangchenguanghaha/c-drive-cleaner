"""
文件夹用途说明数据
来源于 2026-05-04 实际排查结果
"""
# C盘根目录文件夹说明
C_DRIVE_FOLDERS = {
    "Windows": "Windows 操作系统核心文件，包含系统组件、驱动、补丁等。切勿删除！",
    "Program Files": "64位软件默认安装目录。卸载软件请通过「卸载」功能，不要手动删除。",
    "Program Files (x86)": "32位软件默认安装目录（兼容层）。卸载软件请通过「卸载」功能。",
    "ProgramData": "程序共享数据目录，存放全局配置、缓存等。部分子文件夹可安全清理。",
    "Users": "用户配置文件根目录，包含所有用户的个人数据。",
    "Recovery": "系统恢复分区映射，用于 Windows 恢复环境。切勿删除！",
    "PerfLogs": "Windows 性能日志和报告，可安全删除。",
    "$Recycle.Bin": "回收站，存放已删除文件。可用「删除」功能清空回收站。",
    "Documents and Settings": "旧版 Windows 兼容链接，指向 Users 目录。切勿删除！",
    "inetpub": "IIS Web 服务器默认目录，未启用 IIS 时可删除。",
}

# C:\Users\<用户名> 下各文件夹说明
USER_FOLDERS = {
    "Desktop": "桌面文件夹，存放桌面显示的快捷方式和文件。",
    "Documents": "文档文件夹，办公文档默认保存位置。",
    "Downloads": "下载文件夹，浏览器和其他程序下载的文件默认存放处。可定期清理不需要的文件。",
    "Pictures": "图片文件夹，照片和截图默认保存位置。",
    "Music": "音乐文件夹，音频文件默认保存位置。",
    "Videos": "视频文件夹，视频文件默认保存位置。可迁移到其他盘释放空间。",
    "AppData": "应用程序数据目录，包含 Roaming、Local、LocalLow 三个子目录。\n"
              "- Local：本地应用数据，缓存文件较多，可清理。\n"
              "- Roaming：漫游应用数据，换电脑会同步。\n"
              "- LocalLow：低权限应用数据（如浏览器临时文件）。",
    "OneDrive": "OneDrive 云盘本地同步文件夹。不需要可卸载 OneDrive。",
    "Saved Games": "游戏存档文件夹，部分游戏需手动迁移。",
    "Links": "资源管理器收藏夹链接。",
    "Contacts": "Windows 联系人（旧版），已弃用。",
    "Favorites": "Internet Explorer 收藏夹，Edge/Chrome 不使用此目录。",
    "Searches": "Windows 搜索条件保存位置。",
    ".ollama": "Ollama 大模型文件存放目录，体积较大（10GB+），建议迁移到其他盘。",
    ".cache": "应用程序缓存目录，可安全删除。",
    ".vscode": "Visual Studio Code 配置和扩展目录。",
    ".nuget": "NuGet 包管理器缓存，可清理不需要的旧版本。",
    ".cargo": "Rust Cargo 包缓存，可清理不需要的旧版本。",
    ".rustup": "Rust 工具链，如果不再使用 Rust 可卸载。",
    ".npm": "Node.js npm 缓存，可用 npm cache clean 清理。",
    ".yarn": "Yarn 缓存目录，可用 yarn cache clean 清理。",
    ".conda": "Conda 环境目录，如不再使用可删除。",
    ".oci": "Oracle Cloud Infrastructure CLI 配置，不需要可删除。",
    "go": "Go 语言工作区，旧版本可清理。",
}

# AppData 子目录说明（来源于排查报告）
APPDATA_SUBFOLDERS = {
    "Local/Temp": "系统临时文件目录。可完全清空（跳过正在使用的文件）。",
    "Local/Google/Chrome/User Data/Default/Cache": "Chrome 浏览器缓存。可完全清空来释放空间。",
    "Local/Microsoft/Edge/User Data/Default/Cache": "Edge 浏览器缓存。可完全清空来释放空间。",
    "Local/NVIDIA Corporation/Geforce Experience": "NVIDIA 显卡驱动缓存。可清理不需要的版本。",
    "Local/Temp": "用户临时文件，重启后可清空。",
    "Roaming/Microsoft/Windows/Recent": "最近使用的文件列表，可清空。",
    "Roaming/Microsoft/Windows/Templates": "Office 模板，一般很小。",
    "Local/Programs": "部分便携软件安装目录（如 Discord、Element）。不需要可删除。",
    "Roaming/腾讯": "腾讯软件（QQ/微信）数据目录。按需清理。",
    "Roaming/Microsoft/Office": "Microsoft Office 配置和数据。",
    "kingsoft": "金山软件（WPS等）配置和数据。不需要可删除。",
    "Doubao": "豆包 AI 客户端数据。不需要可清空内容保留文件夹。",
}

# 已知可安全清理的文件夹（用于提示用户）
SAFE_TO_CLEAN = [
    "Downloads",
    "Desktop/迅雷下载",
    "Desktop/迅雷云盘",
    ".cache",
    ".npm",
    ".yarn",
    "AppData/Local/Temp",
    "AppData/Local/Google/Chrome/User Data/Default/Cache",
    "AppData/Local/Microsoft/Edge/User Data/Default/Cache",
]

# 已知可安全迁移的大文件夹（用于提示用户）
SAFE_TO_MIGRATE = [
    ".ollama",
    "Videos",
    "Pictures",
    "Downloads",
    ".vscode",
    ".nuget",
    "go",
]

# 危险文件夹（提醒用户不要随意删除）
DANGER_FOLDERS = [
    "Windows",
    "Program Files",
    "Program Files (x86)",
    "ProgramData",
    "Recovery",
    "AppData/Roaming/Microsoft",
    "AppData/Local/Microsoft",
]
