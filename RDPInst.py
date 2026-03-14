#!/usr/bin/env python3
"""
RDP Wrapper Installer - Python Version
Chuyển đổi từ RDPWInst.exe (Pascal) sang Python

Chức năng:
    -i      : Cài đặt RDP Wrapper
    -i -o   : Cài đặt + tải INI mới nhất
    -i -s   : Cài đặt vào System32
    -u      : Gỡ cài đặt RDP Wrapper
    -u -k   : Gỡ cài đặt + giữ lại cài đặt
    -w      : Cập nhật INI từ GitHub
    -r      : Khởi động lại Terminal Services

Yêu cầu: Python 3.x + quyền Administrator
"""

import os
import sys
import subprocess
import ctypes
import time
import winreg
import urllib.request
import ssl
import shutil
from pathlib import Path
from datetime import datetime

# Cấu hình
VERSION = "1.7.4"
INSTALLER_VERSION = "2.6"
INSTALL_PATH = str(Path(__file__).parent.absolute())
SYSTEM32_PATH = r"C:\Windows\System32"
DEFAULT_INI_URL = "https://raw.githubusercontent.com/sebaxakerhtc/rdpwrap.ini/master/rdpwrap.ini"

# Registry paths
REG_TERM_SERVICE = r"SYSTEM\CurrentControlSet\Services\TermService"
REG_TERM_PARAMETERS = r"SYSTEM\CurrentControlSet\Services\TermService\Parameters"
REG_TERMINAL_SERVER = r"SYSTEM\CurrentControlSet\Control\Terminal Server"

# Màu sắc
RED = '\033[91m'
GREEN = '\033[92m'
YELLOW = '\033[93m'
CYAN = '\033[96m'
RESET = '\033[0m'

def log(msg, color=""):
    """In log với màu"""
    print(f"{color}{msg}{RESET}")

def log_info(msg):
    log(f"[*] {msg}", CYAN)

def log_success(msg):
    log(f"[+] {msg}", GREEN)

def log_error(msg):
    log(f"[-] {msg}", RED)

def log_warn(msg):
    log(f"[!] {msg}", YELLOW)

def is_admin():
    """Kiểm tra quyền Administrator"""
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False

def run_as_admin():
    """Khởi động lại với quyền Admin"""
    log_warn("Đang khởi động lại với quyền Administrator...")
    script = os.path.abspath(sys.argv[0])
    params = f'/c python "{script}" {" ".join(sys.argv[1:])}'
    ctypes.windll.shell32.ShellExecuteW(None, "runas", "cmd.exe", params, None, 1)
    sys.exit()

def reg_query(hive, path, key):
    """Đọc giá trị từ registry"""
    try:
        reg_key = winreg.OpenKey(hive, path, 0, winreg.KEY_READ)
        value, _ = winreg.QueryValueEx(reg_key, key)
        winreg.CloseKey(reg_key)
        return value
    except:
        return None

def reg_set(hive, path, key, value, reg_type=winreg.REG_DWORD):
    """Ghi giá trị vào registry"""
    try:
        reg_key = winreg.CreateKey(hive, path)
        winreg.SetValueEx(reg_key, key, 0, reg_type, value)
        winreg.CloseKey(reg_key)
        return True
    except Exception as e:
        log_error(f"Lỗi ghi registry: {e}")
        return False

def reg_set_expand_string(hive, path, key, value):
    """Ghi giá trị REG_EXPAND_SZ vào registry"""
    try:
        reg_key = winreg.CreateKey(hive, path)
        winreg.SetValueEx(reg_key, key, 0, winreg.REG_EXPAND_SZ, value)
        winreg.CloseKey(reg_key)
        return True
    except Exception as e:
        log_error(f"Lỗi ghi registry: {e}")
        return False

def get_system_dll_path():
    """Lấy đường dẫn System32"""
    return os.path.join(os.environ.get('SystemRoot', r'C:\Windows'), 'System32')

def get_system_info():
    """Lấy thông tin hệ thống"""
    arch = os.environ.get('PROCESSOR_ARCHITECTURE', '')
    is_64bit = arch == 'AMD64'
    return {
        'arch': 'x64' if is_64bit else 'x86',
        'is_64bit': is_64bit,
        'system_dll': get_system_dll_path()
    }

def check_installed():
    """Kiểm tra RDP Wrapper đã cài đặt chưa"""
    service_dll = reg_query(winreg.HKEY_LOCAL_MACHINE, REG_TERM_PARAMETERS, "ServiceDll")
    
    if service_dll is None:
        return None, "Cannot read ServiceDll"
    
    service_dll_lower = service_dll.lower()
    
    if 'rdpwrap.dll' in service_dll_lower:
        return True, service_dll
    elif 'termsrv.dll' in service_dll_lower:
        return False, service_dll
    else:
        return None, f"Third-party library: {service_dll}"

def check_termsrv_version():
    """Kiểm tra phiên bản Terminal Services"""
    service_dll = reg_query(winreg.HKEY_LOCAL_MACHINE, REG_TERM_PARAMETERS, "ServiceDll")
    
    if service_dll is None:
        log_error("Không thể đọc đường dẫn termsrv.dll")
        return False
    
    # Expand environment variables
    service_dll = os.path.expandvars(service_dll)
    
    # Get file version
    try:
        from win32api import GetFileVersionInfo
        # Fallback: use PowerShell
        result = subprocess.run(
            f'powershell -Command "(Get-Item \\"{service_dll}\\").VersionInfo.FileVersion"',
            shell=True, capture_output=True, text=True
        )
        if result.returncode == 0:
            version = result.stdout.strip()
            log_info(f"Terminal Services version: {version}")
            return True
    except:
        pass
    
    log_info(f"Terminal Services DLL: {service_dll}")
    return True

def stop_term_service():
    """Dừng Terminal Services"""
    log_info("Đang dừng Terminal Services...")
    result = subprocess.run(['net', 'stop', 'TermService', '/y'], 
                          capture_output=True, text=True)
    if result.returncode != 0:
        log_warn(f"Lỗi khi dừng service: {result.stderr}")
    time.sleep(1)
    return True

def start_term_service():
    """Khởi động Terminal Services"""
    log_info("Đang khởi động Terminal Services...")
    result = subprocess.run(['net', 'start', 'TermService'], 
                          capture_output=True, text=True)
    if result.returncode != 0:
        log_warn(f"Lỗi khi khởi động service: {result.stderr}")
    
    # Start UmRdpService
    subprocess.run(['net', 'start', 'UmRdpService'], capture_output=True)
    return True

def install_wrapper(online=False, system32=False):
    """Cài đặt RDP Wrapper"""
    log_info("Đang kiểm tra cài đặt...")
    
    # Kiểm tra đã cài đặt chưa
    installed, path = check_installed()
    
    if installed:
        log_error("RDP Wrapper đã được cài đặt!")
        return False
    
    if installed is None:
        log_error(f"Không thể cài đặt: {path}")
        return False
    
    log_info("Đang cài đặt...")
    
    # Xác định đường dẫn cài đặt
    sys_info = get_system_info()
    if system32:
        wrapper_path = os.path.join(sys_info['system_dll'], 'rdpwrap.dll')
    else:
        wrapper_path = os.path.join(INSTALL_PATH, 'rdpwrap.dll')
    
    # Tạo thư mục
    wrapper_dir = os.path.dirname(wrapper_path)
    if not os.path.exists(wrapper_dir):
        os.makedirs(wrapper_path)
        log_success(f"Đã tạo thư mục: {wrapper_dir}")
    
    # Copy files (giả định đã có sẵn trong thư mục chạy)
    current_dir = os.path.dirname(os.path.abspath(__file__))
    
    # Copy rdpwrap.dll
    src_dll = os.path.join(current_dir, 'rdpwrap.dll')
    if os.path.exists(src_dll):
        shutil.copy2(src_dll, wrapper_path)
        log_success(f"Đã copy rdpwrap.dll -> {wrapper_path}")
    else:
        log_error(f"Không tìm thấy rdpwrap.dll trong thư mục hiện tại")
        return False
    
    # Copy rdpwrap.ini
    src_ini = os.path.join(current_dir, 'rdpwrap.ini')
    dest_ini = os.path.join(wrapper_dir, 'rdpwrap.ini')
    
    if online:
        # Tải INI từ GitHub
        log_info("Đang tải INI file mới nhất...")
        if download_ini(DEFAULT_INI_URL, dest_ini):
            log_success("Đã tải INI file mới nhất")
        else:
            log_warn("Không tải được INI, sử dụng file có sẵn")
            if os.path.exists(src_ini):
                shutil.copy2(src_ini, dest_ini)
    else:
        if os.path.exists(src_ini):
            shutil.copy2(src_ini, dest_ini)
            log_success(f"Đã copy rdpwrap.ini -> {dest_ini}")
    
    # Cấu hình ServiceDll
    log_info("Đang cấu hình registry...")
    reg_set_expand_string(
        winreg.HKEY_LOCAL_MACHINE,
        REG_TERM_PARAMETERS,
        "ServiceDll",
        wrapper_path
    )
    
    # Kiểm tra dependencies
    check_dependencies()
    
    # Dừng và khởi động service
    stop_term_service()
    time.sleep(1)
    start_term_service()
    time.sleep(1)
    
    # Cấu hình registry bổ sung
    configure_registry(True)
    
    # Cấu hình firewall
    configure_firewall(True)
    
    log_success("Cài đặt hoàn tất!")
    return True

def uninstall_wrapper(keep_settings=False):
    """Gỡ cài đặt RDP Wrapper"""
    log_info("Đang kiểm tra cài đặt...")
    
    installed, path = check_installed()
    
    if not installed:
        log_error("RDP Wrapper chưa được cài đặt!")
        return False
    
    log_info("Đang gỡ cài đặt...")
    
    # Reset ServiceDll
    log_info("Đang khôi phục ServiceDll...")
    reg_set_expand_string(
        winreg.HKEY_LOCAL_MACHINE,
        REG_TERM_PARAMETERS,
        "ServiceDll",
        r"%SystemRoot%\System32\termsrv.dll"
    )
    
    # Dừng service
    stop_term_service()
    
    # Xóa files
    wrapper_dir = os.path.dirname(path)
    ini_file = os.path.join(wrapper_dir, 'rdpwrap.ini')
    dll_file = path
    
    try:
        if os.path.exists(ini_file):
            os.remove(ini_file)
            log_success(f"Đã xóa: {ini_file}")
        if os.path.exists(dll_file):
            os.remove(dll_file)
            log_success(f"Đã xóa: {dll_file}")
        if os.path.exists(wrapper_dir) and wrapper_dir != r"C:\Program Files\RDP Wrapper":
            os.rmdir(wrapper_dir)
            log_success(f"Đã xóa thư mục: {wrapper_dir}")
    except Exception as e:
        log_warn(f"Lỗi khi xóa files: {e}")
    
    # Khởi động lại service
    start_term_service()
    time.sleep(1)
    
    if not keep_settings:
        configure_registry(False)
        configure_firewall(False)
    
    log_success("Gỡ cài đặt hoàn tất!")
    return True

def download_ini(url, dest_path):
    """Tải INI file từ URL"""
    try:
        # Bỏ qua SSL verification
        ssl_context = ssl.create_default_context()
        ssl_context.check_hostname = False
        ssl_context.verify_mode = ssl.CERT_NONE
        
        req = urllib.request.Request(url, headers={'User-Agent': 'RDP Wrapper Update'})
        with urllib.request.urlopen(req, context=ssl_context, timeout=30) as response:
            content = response.read().decode('utf-8')
        
        with open(dest_path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        return True
    except Exception as e:
        log_error(f"Lỗi tải INI: {e}")
        return False

def check_update(source_url=""):
    """Kiểm tra và cập nhật INI"""
    if not source_url:
        source_url = DEFAULT_INI_URL
    
    log_info("Đang kiểm tra cập nhật...")
    
    installed, path = check_installed()
    
    if not installed:
        log_error("RDP Wrapper chưa được cài đặt!")
        return False
    
    # Đường dẫn INI hiện tại
    wrapper_dir = os.path.dirname(path)
    current_ini = os.path.join(wrapper_dir, 'rdpwrap.ini')
    
    if not os.path.exists(current_ini):
        log_error("Không tìm thấy INI file hiện tại")
        return False
    
    # Đọc ngày cập nhật hiện tại
    try:
        with open(current_ini, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Tìm dòng Updated=
        current_date = None
        for line in content.split('\n'):
            if line.startswith('Updated='):
                current_date = line.split('=')[1].strip()
                break
        
        if current_date:
            log_info(f"Ngày cập nhật hiện tại: {current_date}")
    except:
        pass
    
    # Tải INI mới
    log_info("Đang tải INI file mới nhất...")
    temp_ini = current_ini + '.new'
    
    if download_ini(source_url, temp_ini):
        # Kiểm tra ngày
        try:
            with open(temp_ini, 'r', encoding='utf-8') as f:
                new_content = f.read()
            
            new_date = None
            for line in new_content.split('\n'):
                if line.startswith('Updated='):
                    new_date = line.split('=')[1].strip()
                    break
            
            if new_date:
                log_info(f"Ngày cập nhật mới: {new_date}")
        except:
            pass
        
        # Thay thế file
        stop_term_service()
        time.sleep(0.5)
        
        try:
            os.remove(current_ini)
            os.rename(temp_ini, current_ini)
            log_success("Đã cập nhật INI file")
        except Exception as e:
            log_error(f"Lỗi thay thế INI: {e}")
            if os.path.exists(temp_ini):
                os.remove(temp_ini)
        
        start_term_service()
        
        log_success("Cập nhật hoàn tất!")
        return True
    else:
        log_error("Cập nhật thất bại")
        return False

def check_dependencies():
    """Kiểm tra và cấu hình dependencies"""
    log_info("Đang kiểm tra dependencies...")
    
    # CertPropSvc
    result = subprocess.run(['sc', 'query', 'CertPropSvc'], capture_output=True, text=True)
    if 'DISABLED' in result.stdout:
        subprocess.run(['sc', 'config', 'CertPropSvc', 'start= demand'], capture_output=True)
        log_info("Đã cấu hình CertPropSvc")
    
    # SessionEnv
    result = subprocess.run(['sc', 'query', 'SessionEnv'], capture_output=True, text=True)
    if 'DISABLED' in result.stdout:
        subprocess.run(['sc', 'config', 'SessionEnv', 'start= demand'], capture_output=True)
        log_info("Đã cấu hình SessionEnv")

def configure_registry(enable=True):
    """Cấu hình registry cho RDP"""
    log_info(f"Đang cấu hình registry ({'enable' if enable else 'disable'})...")
    
    # fDenyTSConnections
    reg_set(
        winreg.HKEY_LOCAL_MACHINE,
        REG_TERMINAL_SERVER,
        "fDenyTSConnections",
        0 if enable else 1
    )
    
    if enable:
        # Enable Concurrent Sessions
        reg_set(
            winreg.HKEY_LOCAL_MACHINE,
            r"SYSTEM\CurrentControlSet\Control\Terminal Server\Licensing Core",
            "EnableConcurrentSessions",
            1
        )
        
        # Allow Multiple TS Sessions
        reg_set(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon",
            "AllowMultipleTSSessions",
            1
        )
        
        # Add RDPClip
        reg_set(
            winreg.HKEY_LOCAL_MACHINE,
            r"SYSTEM\CurrentControlSet\Control\Terminal Server\AddIns\Clip Redirector",
            "Name",
            "RDPClip"
        )
        reg_set(
            winreg.HKEY_LOCAL_MACHINE,
            r"SYSTEM\CurrentControlSet\Control\Terminal Server\AddIns\Clip Redirector",
            "Type",
            3
        )
        
        # Add RDPDND
        reg_set(
            winreg.HKEY_LOCAL_MACHINE,
            r"SYSTEM\CurrentControlSet\Control\Terminal Server\AddIns\DND Redirector",
            "Name",
            "RDPDND"
        )
        reg_set(
            winreg.HKEY_LOCAL_MACHINE,
            r"SYSTEM\CurrentControlSet\Control\Terminal Server\AddIns\DND Redirector",
            "Type",
            3
        )

def configure_firewall(enable=True):
    """Cấu hình firewall cho RDP"""
    log_info(f"Đang cấu hình firewall ({'enable' if enable else 'disable'})...")
    
    if enable:
        subprocess.run([
            'netsh', 'advfirewall', 'firewall', 'add', 
            'rule', 'name=Remote Desktop',
            'dir=in', 'protocol=tcp', 'localport=3389',
            'profile=any', 'action=allow'
        ], capture_output=True)
        
        subprocess.run([
            'netsh', 'advfirewall', 'firewall', 'add', 
            'rule', 'name=Remote Desktop',
            'dir=in', 'protocol=udp', 'localport=3389',
            'profile=any', 'action=allow'
        ], capture_output=True)
    else:
        subprocess.run([
            'netsh', 'advfirewall', 'firewall', 'delete', 
            'rule', 'name=Remote Desktop'
        ], capture_output=True)

def restart_service():
    """Khởi động lại Terminal Services"""
    log_info("Đang khởi động lại...")
    
    stop_term_service()
    time.sleep(1)
    start_term_service()
    
    log_success("Hoàn tất!")
    return True

def print_usage():
    """In hướng dẫn sử dụng"""
    print(f"""
RDP Wrapper Library v{VERSION}
Installer v{INSTALLER_VERSION}
Copyright (C) Stas'M Corp. 2018
Mod by sebaxakerhtc 2021

CÁCH SỬ DỤNG:
  python RDPInst.py [-i|-i -s|-i -o|-w|-u|-u -k|-r]

  -i          Cài đặt RDP Wrapper (mặc định vào Program Files)
  -i -s       Cài đặt vào System32
  -i -o       Cài đặt + tải INI file mới nhất
  -w          Kiểm tra và cập nhật INI file
  -u          Gỡ cài đặt RDP Wrapper
  -u -k       Gỡ cài đặt + giữ lại cài đặt
  -r          Khởi động lại Terminal Services

VÍ DỤ:
  python RDPInst.py -i         # Cài đặt
  python RDPInst.py -i -o      # Cài đặt + cập nhật INI
  python RDPInst.py -w         # Chỉ cập nhật INI
  python RDPInst.py -u         # Gỡ cài đặt
  python RDPInst.py -r         # Khởi động lại service
""")

def main():
    """Hàm chính"""
    # Kiểm tra quyền Admin
    if not is_admin():
        run_as_admin()
    
    print(f"\nRDP Wrapper Library v{VERSION}")
    print(f"Installer v{INSTALLER_VERSION}")
    print(f"Copyright (C) Stas'M Corp. 2018")
    print()
    
    if len(sys.argv) < 2:
        print_usage()
        return
    
    action = sys.argv[1]
    
    if action == '-l':
        # License
        print("""
Apache License 2.0
See: http://www.apache.org/licenses/LICENSE-2.0
""")
        return
    
    if action == '-i':
        # Install
        online = '-o' in sys.argv
        system32 = '-s' in sys.argv
        install_wrapper(online, system32)
        
    elif action == '-u':
        # Uninstall
        keep = '-k' in sys.argv
        uninstall_wrapper(keep)
        
    elif action == '-w':
        # Update INI
        source = sys.argv[2] if len(sys.argv) > 2 else ""
        check_update(source)
        
    elif action == '-r':
        # Restart
        restart_service()
        
    else:
        print_usage()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nĐã hủy")
    except Exception as e:
        log_error(f"Lỗi: {e}")
        import traceback
        traceback.print_exc()
