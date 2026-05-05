# C Drive Cleaner (C盘清理助手)

A Windows desktop application that helps you free up disk space on your C: drive through a guided 5-step wizard.

![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)
![License](https://img.shields.io/badge/License-MIT-green.svg)

## Features

### 5-Step Guided Cleanup

1. **C: Drive Root Folders** - View all top-level folders on C: drive with explanations
2. **Installed Programs** - Scan Program Files, show publisher/size, open uninstaller
3. **Large Files (>2GB)** - Search for big files, skip system directories, delete/migrate
4. **Old AppData Folders** - Find folders in AppData\Local not modified in 365+ days
5. **Cleanup Summary** - Review all scan results before cleaning

### Key Capabilities

- **Column Sorting** - Click any column header to sort (ascending/descending)
- **Disk Space Display** - Real-time C: drive usage at the top
- **Online Lookup** - Query software publisher/info via internet
- **Multiple Operations** - Delete, migrate, compress, open folder, view details
- **Safe Skip** - Automatically skips system directories (Windows, Program Files, etc.)
- **Admin Status** - Shows whether running as administrator

## Screenshots

> Application is a Tkinter-based GUI with a step indicator, file list, and action buttons.

## Installation

### Prerequisites

- Windows 10/11
- Python 3.8 or higher

### Option 1: Run from Source

```bash
# Clone the repository
git clone https://github.com/yangchenguanghaha/c-drive-cleaner.git
cd c-drive-cleaner

# Install dependencies
pip install requests send2trash

# Run
python main.py
```

### Option 2: Run Executable

Download the latest `.exe` from the Releases page and run it directly.

## Usage

1. Launch the application
2. Follow the 5-step wizard:
   - **Step 1**: Review C: drive folder info
   - **Step 2**: Select programs to uninstall
   - **Step 3**: Find and handle large files
   - **Step 4**: Clean old AppData folders
   - **Step 5**: Confirm cleanup
3. Use column sorting to find items quickly
4. Double-click any item for more operations (delete/migrate/compress)

## Project Structure

```
c_drive_cleaner/
├── main.py          # Main application entry point
├── scanner.py       # File/folder scanning utilities
├── data.py          # Data definitions (folder info, software list)
├── utils.py         # Helper functions
├── cleaner.py       # Cleanup operations
├── migrator.py      # File migration utilities
├── uninstaller.py   # Program uninstaller
├── launcher.py      # Application launcher
├── 使用说明.md       # Chinese user guide
└── README.md        # This file
```

## Dependencies

- `requests` - Online software lookup
- `send2trash` - Safe deletion (move to recycle bin)
- `tkinter` - GUI (included with Python)

## Supported Operations

| Operation | Description |
|-----------|-------------|
| Delete | Permanently delete file/folder |
| Migrate | Move to another drive |
| Compress | Create ZIP archive |
| Open Folder | Open in Windows Explorer |
| View Content | Show folder contents |
| Properties | View detailed file/folder info |
| Online Query | Search for software info |

## Safety Features

- Skips system directories automatically
- Confirmation dialogs before deletion
- Recycle bin for safe file deletion
- 365-day filter for AppData cleanup (avoid recent data)
- Clear step-by-step flow to prevent mistakes

## Development

### Build Executable

```bash
# Install PyInstaller
pip install pyinstaller

# Build
pyinstaller "C盘清理助手_v11.spec"
```

## License

MIT License

## Author

- GitHub: [@yangchenguanghaha](https://github.com/yangchenguanghaha)

## Acknowledgments

Built with Python Tkinter, inspired by Windows disk cleanup needs.