#!/usr/bin/env python3
"""
RDP Wrapper Manager - Python Version
Quản lý RDP Wrapper với giao diện đẹp hơn

Yêu cầu: 
    - Python 3.x
    - Chạy với quyền Administrator
    - pip install colorama

Cài đặt: pip install colorama
"""

import os
import sys
import subprocess
import ctypes
import time
import winreg
import ssl
import urllib.request
import shutil
from pathlib import Path
from colorama import init, Fore, Style

# Khởi động colorama cho Windows
init(autoreset=True)

# Cấu hình
RDP_PORT = 65534
INSTALL_PATH = r"C:\Program Files\RDP Wrapper"

# Registry paths
REG_TERM_SERVICE = r"SYSTEM\CurrentControlSet\Services\TermService"
REG_TERM_PARAMETERS = r"SYSTEM\CurrentControlSet\Services\TermService\Parameters"
REG_TERMINAL_SERVER = r"SYSTEM\CurrentControlSet\Control\Terminal Server"
REG_RDP_TCP = r"SYSTEM\CurrentControlSet\Control\Terminal Server\WinStations\RDP-Tcp"

# Màu sắc
class Colors:
    RED = Fore.RED
    GREEN = Fore.GREEN
    YELLOW = Fore.YELLOW
    BLUE = Fore.BLUE
    CYAN = Fore.CYAN
    MAGENTA = Fore.MAGENTA
    WHITE = Fore.WHITE
    BOLD = Style.BRIGHT
    RESET = Style.RESET_ALL

def is_admin():
    """Kiểm tra quyền Administrator"""
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False

def run_as_admin():
    """Khởi động lại với quyền Admin"""
    print(f"{Colors.YELLOW}Đang khởi động lại với quyền Administrator...{Colors.RESET}")
    script = os.path.abspath(sys.argv[0])
    params = f'/c python "{script}"'
    ctypes.windll.shell32.ShellExecuteW(None, "runas", "cmd.exe", params, None, 1)
    sys.exit()

def reg_query(hive, path, key):
    """Đọc giá trị từ registry"""
    try:
        reg_key = winreg.OpenKey(hive, path, 0, winreg.KEY_READ)
        value, _ = winreg.QueryValueEx(reg_key, key)
        winreg.CloseKey(reg_key)
        return value
    except FileNotFoundError:
        return None
    except Exception as e:
        return None

def reg_set(hive, path, key, value, reg_type=winreg.REG_DWORD):
    """Ghi giá trị vào registry"""
    try:
        reg_key = winreg.CreateKey(hive, path)
        winreg.SetValueEx(reg_key, key, 0, reg_type, value)
        winreg.CloseKey(reg_key)
        return True
    except Exception as e:
        print(f"{Colors.RED}Lỗi ghi registry: {e}{Colors.RESET}")
        return False

def exec_cmd(cmd, capture=True):
    """Thực thi lệnh cmd"""
    try:
        if capture:
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
            return result.returncode, result.stdout, result.stderr
        else:
            return subprocess.call(cmd, shell=True), "", ""
    except Exception as e:
        return -1, "", str(e)

def get_status_summary():
    """Lấy tóm tắt trạng thái hiện tại - trả về dict"""
    status = {}
    
    # RDP Status
    rdp_enabled = get_rdp_enabled()
    if rdp_enabled is True:
        status['rdp'] = ('Enabled', True)
    elif rdp_enabled is False:
        status['rdp'] = ('Disabled', False)
    else:
        status['rdp'] = ('Unknown', None)
    
    # Port
    port = get_rdp_port()
    status['port'] = (str(port), port == 65534)
    
    # Single Session
    single = get_single_session()
    if single is True:
        status['single'] = ('Enabled', True)
    elif single is False:
        status['single'] = ('Disabled', False)
    else:
        status['single'] = ('Unknown', None)
    
    # NLA
    sec = reg_query(winreg.HKEY_LOCAL_MACHINE, REG_RDP_TCP, "SecurityLayer")
    auth = reg_query(winreg.HKEY_LOCAL_MACHINE, REG_RDP_TCP, "UserAuthentication")
    if sec == 2 and auth == 1:
        status['nla'] = ('Enabled (NLA)', True)
    else:
        status['nla'] = ('Disabled', False)
    
    # Shadow
    shadow = reg_query(winreg.HKEY_LOCAL_MACHINE, REG_RDP_TCP, "Shadow")
    if shadow == 1:
        status['shadow'] = ('Enabled w/ permission', True)
    elif shadow == 2:
        status['shadow'] = ('Enabled w/o permission', True)
    else:
        status['shadow'] = ('Disabled', False)
    
    # H264
    h264 = get_h264_status()
    if h264 is True:
        status['h264'] = ('Enabled', True)
    elif h264 is False:
        status['h264'] = ('Disabled', False)
    else:
        status['h264'] = ('Not Configured', None)
    
    # TermService State
    ts_state = get_term_service_state()
    status['ts'] = (ts_state, 'RUNNING' in ts_state)
    
    # Wrapper
    service_dll = get_service_dll()
    if service_dll and 'rdpwrap' in service_dll.lower():
        status['wrapper'] = ('Installed', True)
    elif service_dll and 'termsrv' in service_dll.lower():
        status['wrapper'] = ('Not Installed', False)
    else:
        status['wrapper'] = ('Unknown', None)
    
    return status

def print_status_bar():
    """In thanh trạng thái tự động ở phía trên menu"""
    status = get_status_summary()
    
    print(f"\n{Colors.CYAN}{'═'*64}{Colors.RESET}")
    print(f"{Colors.CYAN}{' TRẠNG THÁI RDP HIỆN TẠI ':^64}{Colors.RESET}")
    print(f"{Colors.CYAN}{'═'*64}{Colors.RESET}")
    
    # Helper function for status color
    def status_color(val, is_good, is_neutral=False):
        if is_neutral:
            return f"{Colors.YELLOW}{val}{Colors.RESET}"
        if is_good is True:
            return f"{Colors.GREEN}{val}{Colors.RESET}"
        elif is_good is False:
            return f"{Colors.RED}{val}{Colors.RESET}"
        else:
            return f"{Colors.YELLOW}{val}{Colors.RESET}"
    
    # Row 1: RDP + Port
    rdp_val, rdp_ok = status['rdp']
    port_val, port_ok = status['port']
    print(f"  RDP: {status_color(rdp_val, rdp_ok):12} | "
          f"Port: {status_color(port_val, port_ok, True):8} | "
          f"TermService: {status_color(*status['ts'])}")
    
    # Row 2: Single Session + NLA
    single_val, single_ok = status['single']
    nla_val, nla_ok = status['nla']
    print(f"  Single Session: {status_color(single_val, single_ok):12} | "
          f"NLA: {status_color(nla_val, nla_ok):12} | "
          f"Wrapper: {status_color(*status['wrapper'])}")
    
    # Row 3: Shadow + H264
    shadow_val, shadow_ok = status['shadow']
    h264_val, h264_ok = status['h264']
    print(f"  Shadow: {status_color(shadow_val, shadow_ok):12} | "
          f"H264: {status_color(h264_val, h264_ok)}")
    
    print(f"{Colors.CYAN}{'═'*64}{Colors.RESET}\n")

def print_header(title):
    """In header đẹp"""
    print(f"\n{Colors.CYAN}{'='*64}{Colors.RESET}")
    print(f"{Colors.CYAN}{title:^64}{Colors.RESET}")
    print(f"{Colors.CYAN}{'='*64}{Colors.RESET}\n")

def quick_install():
    """Cài đặt nhanh: RDP Wrapper + Cài đặt RDP khuyến nghị"""
    print_header("CÀI ĐẶT NHANH - FULL INSTALL")
    
    # Import từ RDPInst để kiểm tra
    try:
        import RDPInst
        rdpinst = RDPInst
    except ImportError:
        print(f"\n{Colors.RED}[LỖI]{Colors.RESET} Không tìm thấy RDPInst.py")
        input(f"\n{Colors.YELLOW}Nhấn Enter để tiếp tục...{Colors.RESET}")
        return
    
    # Chạy trực tiếp - Không cần xác nhận
    print(f"\n{Colors.CYAN}[*]{Colors.RESET} Đang kiểm tra RDP Wrapper...")
    
    # Bước 1: Cài đặt RDP Wrapper nếu chưa có
    installed, path = rdpinst.check_installed()
    
    if installed:
        print(f"  {Colors.GREEN}✓{Colors.RESET} RDP Wrapper đã được cài đặt")
    else:
        # Chưa cài đặt (installed = False hoặc None) - kiểm tra file rdpwrap.dll
        current_dir = os.path.dirname(os.path.abspath(__file__))
        dll_path = os.path.join(current_dir, 'rdpwrap.dll')
        
        if not os.path.exists(dll_path):
            print(f"\n{Colors.YELLOW}[INFO]{Colors.RESET} Chưa có rdpwrap.dll")
            print(f"  Tải về từ GitHub...")
            
            # Tải rdpwrap.dll
            DLL_URL = "https://github.com/affinityv/rdpwrap/raw/master/res/rdpwrap.dll"
            try:
                import urllib.request
                print(f"  {Colors.CYAN}[*]{Colors.RESET} Đang tải rdpwrap.dll...")
                urllib.request.urlretrieve(DLL_URL, dll_path)
                print(f"  {Colors.GREEN}✓{Colors.RESET} Đã tải rdpwrap.dll")
            except Exception as e:
                print(f"  {Colors.RED}✗{Colors.RESET} Không thể tải rdpwrap.dll: {e}")
                print(f"  {Colors.YELLOW}[INFO]{Colors.RESET} Bạn cần tải thủ công và đặt vào thư mục chạy chương trình")
                input(f"\n{Colors.YELLOW}Nhấn Enter để tiếp tục...{Colors.RESET}")
                return
        
        # Cài đặt RDP Wrapper thủ công (để tránh lỗi file đang sử dụng)
        print(f"\n{Colors.CYAN}[*]{Colors.RESET} Đang cài đặt RDP Wrapper...")
        
        try:
            # Xác định đường dẫn cài đặt
            INSTALL_PATH = r"C:\Program Files\RDP Wrapper"
            wrapper_path = os.path.join(INSTALL_PATH, 'rdpwrap.dll')
            wrapper_dir = os.path.dirname(wrapper_path)
            
            # Tạo thư mục nếu chưa có
            if not os.path.exists(wrapper_dir):
                os.makedirs(wrapper_dir)
                print(f"  {Colors.GREEN}✓{Colors.RESET} Đã tạo thư mục: {wrapper_dir}")
            
            # Copy rdpwrap.dll
            dest_dll = os.path.join(wrapper_dir, 'rdpwrap.dll')
            shutil.copy2(dll_path, dest_dll)
            print(f"  {Colors.GREEN}✓{Colors.RESET} Đã copy rdpwrap.dll")
            
            # Copy/Tải rdpwrap.ini
            current_dir = os.path.dirname(os.path.abspath(__file__))
            src_ini = os.path.join(current_dir, 'rdpwrap.ini')
            dest_ini = os.path.join(wrapper_dir, 'rdpwrap.ini')
            
            # Tải INI từ GitHub
            INI_URL = "https://raw.githubusercontent.com/affinityv/rdpwrap/master/res/rdpwrap.ini"
            try:
                import urllib.request
                print(f"  {Colors.CYAN}[*]{Colors.RESET} Đang tải rdpwrap.ini...")
                urllib.request.urlretrieve(INI_URL, dest_ini)
                print(f"  {Colors.GREEN}✓{Colors.RESET} Đã tải rdpwrap.ini")
            except:
                if os.path.exists(src_ini):
                    shutil.copy2(src_ini, dest_ini)
                    print(f"  {Colors.GREEN}✓{Colors.RESET} Đã copy rdpwrap.ini")
            
            # Cấu hình Registry ServiceDll
            import winreg
            reg_key = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SYSTEM\CurrentControlSet\Services\TermService\Parameters",
                0,
                winreg.KEY_SET_VALUE
            )
            winreg.SetValueEx(reg_key, "ServiceDll", 0, winreg.REG_EXPAND_SZ, wrapper_path)
            winreg.CloseKey(reg_key)
            print(f"  {Colors.GREEN}✓{Colors.RESET} Đã cấu hình Registry")
            
            print(f"  {Colors.GREEN}✓{Colors.RESET} RDP Wrapper đã được cài đặt")
            
        except Exception as e:
            print(f"  {Colors.RED}✗{Colors.RESET} Lỗi cài đặt: {e}")
            # Thử khởi động lại service
            subprocess.run(['net', 'start', 'TermService'], capture_output=True)
            input(f"\n{Colors.YELLOW}Nhấn Enter để tiếp tục...{Colors.RESET}")
            return
    
    # Bước 2-7: Cấu hình RDP
    print(f"\n{Colors.CYAN}[*]{Colors.RESET} Đang cấu hình RDP...")
    print(f"{Colors.YELLOW}Đang áp dụng các cài đặt sau:{Colors.RESET}")
    print("  1. Cài đặt RDP Wrapper (nếu chưa có)")
    print("  2. RDP: Enabled")
    print("  3. Port: 65534")
    print("  4. Single Session per User: Enabled")
    print("  5. NLA: Enabled")
    print("  6. Shadow: Enabled with user permission")
    print("  7. H264 (AVC444): Enabled")
    print()
    try:
        # 2. Enable RDP
        reg_set(winreg.HKEY_LOCAL_MACHINE, REG_TERMINAL_SERVER, "fDenyTSConnections", 0)
        print(f"  {Colors.GREEN}✓{Colors.RESET} RDP: Enabled")
        
        # 3. Set Port
        reg_set(winreg.HKEY_LOCAL_MACHINE, REG_RDP_TCP, "PortNumber", 65534)
        # Update firewall
        subprocess.run(['netsh', 'advfirewall', 'firewall', 'delete', 'rule', 'name=Remote Desktop'], 
                      capture_output=True)
        subprocess.run(['netsh', 'advfirewall', 'firewall', 'add', 'rule', 
                       'name=Remote Desktop', 'dir=in', 'protocol=tcp', 
                       'localport=65534', 'profile=any', 'action=allow'],
                       capture_output=True)
        print(f"  {Colors.GREEN}✓{Colors.RESET} Port: 65534")
        
        # 4. Single Session
        reg_set(winreg.HKEY_LOCAL_MACHINE, REG_TERMINAL_SERVER, "fSingleSessionPerUser", 1)
        print(f"  {Colors.GREEN}✓{Colors.RESET} Single Session: Enabled")
        
        # 5. NLA
        reg_set(winreg.HKEY_LOCAL_MACHINE, REG_RDP_TCP, "SecurityLayer", 2)
        reg_set(winreg.HKEY_LOCAL_MACHINE, REG_RDP_TCP, "UserAuthentication", 1)
        print(f"  {Colors.GREEN}✓{Colors.RESET} NLA: Enabled")
        
        # 6. Shadow with user permission (1)
        reg_set(winreg.HKEY_LOCAL_MACHINE, REG_RDP_TCP, "Shadow", 1)
        print(f"  {Colors.GREEN}✓{Colors.RESET} Shadow: Enabled with user permission")
        
        # 7. H264 AVC444
        reg_set(winreg.HKEY_LOCAL_MACHINE,
                r"SOFTWARE\Policies\Microsoft\Windows NT\Terminal Services",
                "AVC444ModePreferred", 1)
        print(f"  {Colors.GREEN}✓{Colors.RESET} H264 (AVC444): Enabled")
        
        print(f"\n{Colors.GREEN}[OK]{Colors.RESET} Cấu hình RDP hoàn tất!")
        
        # Tự động khởi động lại Terminal Services
        print(f"\n{Colors.CYAN}[*]{Colors.RESET} Đang khởi động lại Terminal Services...")
        subprocess.run(['net', 'stop', 'TermService', '/y'], capture_output=True)
        time.sleep(2)
        subprocess.run(['net', 'start', 'TermService'], capture_output=True)
        subprocess.run(['net', 'start', 'UmRdpService'], capture_output=True)
        
        print(f"\n{Colors.GREEN}[OK]{Colors.RESET} Terminal Services đã được khởi động lại!")
        print(f"\n{Colors.GREEN}{'='*64}{Colors.RESET}")
        print(f"{Colors.GREEN}CÀI ĐẶT HOÀN TẤT!{Colors.RESET}")
        print(f"{Colors.GREEN}{'='*64}{Colors.RESET}")
        time.sleep(3)
        
    except Exception as e:
        print(f"\n{Colors.RED}[LỖI]{Colors.RESET} {e}")
    
    input(f"\n{Colors.YELLOW}Nhấn Enter để tiếp tục...{Colors.RESET}")

def install_rdp_wrapper():
    """Cài đặt RDP Wrapper"""
    print_header("CÀI ĐẶT RDP WRAPPER")
    
    # Import từ RDPInst
    try:
        import RDPInst
        rdpinst = RDPInst
    except ImportError:
        print(f"\n{Colors.RED}[LỖI]{Colors.RESET} Không tìm thấy RDPInst.py")
        print(f"{Colors.YELLOW}[INFO]{Colors.RESET} Đảm bảo RDPInst.py cùng thư mục với RDP_Manager.py")
        input(f"\n{Colors.YELLOW}Nhấn Enter để tiếp tục...{Colors.RESET}")
        return
    
    # Kiểm tra đã cài đặt chưa
    installed, path = rdpinst.check_installed()
    
    if installed:
        print(f"\n{Colors.YELLOW}[INFO]{Colors.RESET} RDP Wrapper đã được cài đặt!")
        print(f"  Đường dẫn: {path}")
        input(f"\n{Colors.YELLOW}Nhấn Enter để tiếp tục...{Colors.RESET}")
        return
    
    if installed is None:
        print(f"\n{Colors.RED}[LỖI]{Colors.RESET} Không thể cài đặt: {path}")
        input(f"\n{Colors.YELLOW}Nhấn Enter để tiếp tục...{Colors.RESET}")
        return
    
    print(f"{Colors.YELLOW}[CẢNH BÁO]:{Colors.RESET} Cần có file rdpwrap.dll trong thư mục chạy")
    confirm = input("Tiếp tục? (Y/N): ").strip().upper()
    
    if confirm != 'Y':
        print(f"\n{Colors.YELLOW}Đã hủy{Colors.RESET}")
        time.sleep(1)
        return
    
    print(f"\n{Colors.CYAN}[*]{Colors.RESET} Đang dừng Terminal Services...")
    # Dừng TermService trước khi cài đặt
    result = subprocess.run(['net', 'stop', 'TermService', '/y'], 
                          capture_output=True, text=True)
    if result.returncode != 0:
        print(f"  {Colors.YELLOW}[!]{Colors.RESET} Không thể dừng service (có thể đã dừng)")
    else:
        print(f"  {Colors.GREEN}✓{Colors.RESET} Đã dừng Terminal Services")
    time.sleep(2)
    
    # Kiểm tra và tải rdpwrap.dll nếu chưa có
    current_dir = os.path.dirname(os.path.abspath(__file__))
    dll_path = os.path.join(current_dir, 'rdpwrap.dll')
    
    if not os.path.exists(dll_path):
        print(f"\n{Colors.YELLOW}[INFO]{Colors.RESET} Chưa có rdpwrap.dll")
        print(f"  {Colors.CYAN}[*]{Colors.RESET} Đang tải rdpwrap.dll từ GitHub...")
        
        DLL_URL = "https://github.com/affinityv/rdpwrap/raw/master/res/rdpwrap.dll"
        try:
            import urllib.request
            urllib.request.urlretrieve(DLL_URL, dll_path)
            print(f"  {Colors.GREEN}✓{Colors.RESET} Đã tải rdpwrap.dll")
        except Exception as e:
            print(f"  {Colors.RED}✗{Colors.RESET} Không thể tải rdpwrap.dll: {e}")
            print(f"  {Colors.YELLOW}[INFO]{Colors.RESET} Thử khởi động lại service...")
            subprocess.run(['net', 'start', 'TermService'], capture_output=True)
            input(f"\n{Colors.YELLOW}Nhấn Enter để tiếp tục...{Colors.RESET}")
            return
    else:
        print(f"\n{Colors.GREEN}[OK]{Colors.RESET} Tìm thấy rdpwrap.dll")
    
    print(f"\n{Colors.CYAN}[*]{Colors.RESET} Đang cài đặt RDP Wrapper...")
    
    # Cài đặt thủ công để tránh lỗi file đang sử dụng
    try:
        INSTALL_PATH = r"C:\Program Files\RDP Wrapper"
        wrapper_path = os.path.join(INSTALL_PATH, 'rdpwrap.dll')
        wrapper_dir = os.path.dirname(wrapper_path)
        
        # Tạo thư mục nếu chưa có
        if not os.path.exists(wrapper_dir):
            os.makedirs(wrapper_dir)
            print(f"  {Colors.GREEN}✓{Colors.RESET} Đã tạo thư mục: {wrapper_dir}")
        
        # Copy rdpwrap.dll
        dest_dll = os.path.join(wrapper_dir, 'rdpwrap.dll')
        shutil.copy2(dll_path, dest_dll)
        print(f"  {Colors.GREEN}✓{Colors.RESET} Đã copy rdpwrap.dll")
        
        # Tải/Copy rdpwrap.ini
        src_ini = os.path.join(current_dir, 'rdpwrap.ini')
        dest_ini = os.path.join(wrapper_dir, 'rdpwrap.ini')
        
        INI_URL = "https://raw.githubusercontent.com/affinityv/rdpwrap/master/res/rdpwrap.ini"
        try:
            import urllib.request
            print(f"  {Colors.CYAN}[*]{Colors.RESET} Đang tải rdpwrap.ini...")
            urllib.request.urlretrieve(INI_URL, dest_ini)
            print(f"  {Colors.GREEN}✓{Colors.RESET} Đã tải rdpwrap.ini")
        except:
            if os.path.exists(src_ini):
                shutil.copy2(src_ini, dest_ini)
                print(f"  {Colors.GREEN}✓{Colors.RESET} Đã copy rdpwrap.ini")
        
        # Cấu hình Registry ServiceDll
        import winreg
        reg_key = winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SYSTEM\CurrentControlSet\Services\TermService\Parameters",
            0,
            winreg.KEY_SET_VALUE
        )
        winreg.SetValueEx(reg_key, "ServiceDll", 0, winreg.REG_EXPAND_SZ, wrapper_path)
        winreg.CloseKey(reg_key)
        print(f"  {Colors.GREEN}✓{Colors.RESET} Đã cấu hình Registry")
        
        print(f"\n{Colors.GREEN}[OK]{Colors.RESET} Cài đặt hoàn tất!")
        
    except Exception as e:
        print(f"\n{Colors.RED}[LỖI]{Colors.RESET} {e}")
    
    # Khởi động lại TermService
    print(f"\n{Colors.CYAN}[*]{Colors.RESET} Đang khởi động lại Terminal Services...")
    subprocess.run(['net', 'start', 'TermService'], capture_output=True)
    subprocess.run(['net', 'start', 'UmRdpService'], capture_output=True)
    print(f"  {Colors.GREEN}✓{Colors.RESET} Done!")
    
    input(f"\n{Colors.YELLOW}Nhấn Enter để tiếp tục...{Colors.RESET}")

def uninstall_rdp_wrapper():
    """Gỡ cài đặt RDP Wrapper"""
    print_header("GỠ CÀI ĐẶT RDP WRAPPER")
    
    # Import từ RDPInst
    try:
        import RDPInst
        rdpinst = RDPInst
    except ImportError:
        print(f"\n{Colors.RED}[LỖI]{Colors.RESET} Không tìm thấy RDPInst.py")
        input(f"\n{Colors.YELLOW}Nhấn Enter để tiếp tục...{Colors.RESET}")
        return
    
    # Kiểm tra đã cài đặt chưa
    installed, path = rdpinst.check_installed()
    
    if not installed:
        print(f"\n{Colors.YELLOW}[INFO]{Colors.RESET} RDP Wrapper chưa được cài đặt!")
        input(f"\n{Colors.YELLOW}Nhấn Enter để tiếp tục...{Colors.RESET}")
        return
    
    print(f"{Colors.YELLOW}[CẢNH BÁO]:{Colors.RESET} Sau khi gỡ, RDP có thể không hoạt động")
    confirm = input("Tiếp tục? (Y/N): ").strip().upper()
    
    if confirm != 'Y':
        print(f"\n{Colors.YELLOW}Đã hủy{Colors.RESET}")
        time.sleep(1)
        return
    
    print(f"\n{Colors.CYAN}[*]{Colors.RESET} Đang gỡ cài đặt RDP Wrapper...")
    
    try:
        rdpinst.uninstall_wrapper()
        print(f"\n{Colors.GREEN}[OK]{Colors.RESET} Gỡ cài đặt hoàn tất!")
    except Exception as e:
        print(f"\n{Colors.RED}[LỖI]{Colors.RESET} {e}")
    
    input(f"\n{Colors.YELLOW}Nhấn Enter để tiếp tục...{Colors.RESET}")

def restore_default():
    """Khôi phục cài đặt mặc định của Windows"""
    print_header("KHÔI PHỤC CÀI ĐẶT MẶC ĐỊNH")
    
    print(f"{Colors.YELLOW}Đang khôi phục các cài đặt sau:{Colors.RESET}")
    print("  1. RDP: Disabled")
    print("  2. Port: 3389")
    print("  3. Single Session per User: Disabled")
    print("  4. NLA: Disabled")
    print("  5. Shadow: Disabled")
    print("  6. H264 (AVC444): Disabled")
    print()
    
    confirm = input("  Xác nhận? (Y/N): ").strip().upper()
    
    if confirm != 'Y':
        print(f"\n{Colors.YELLOW}Đã hủy{Colors.RESET}")
        time.sleep(1)
        return
    
    print(f"\n{Colors.CYAN}[*]{Colors.RESET} Đang khôi phục...")
    
    try:
        # 1. Disable RDP
        reg_set(winreg.HKEY_LOCAL_MACHINE, REG_TERMINAL_SERVER, "fDenyTSConnections", 1)
        print(f"  {Colors.GREEN}✓{Colors.RESET} RDP: Disabled")
        
        # 2. Reset Port to 3389
        reg_set(winreg.HKEY_LOCAL_MACHINE, REG_RDP_TCP, "PortNumber", 3389)
        # Reset firewall
        subprocess.run(['netsh', 'advfirewall', 'firewall', 'delete', 'rule', 'name=Remote Desktop'], 
                      capture_output=True)
        subprocess.run(['netsh', 'advfirewall', 'firewall', 'add', 'rule', 
                       'name=Remote Desktop', 'dir=in', 'protocol=tcp', 
                       'localport=3389', 'profile=any', 'action=allow'],
                       capture_output=True)
        print(f"  {Colors.GREEN}✓{Colors.RESET} Port: 3389")
        
        # 3. Disable Single Session
        reg_set(winreg.HKEY_LOCAL_MACHINE, REG_TERMINAL_SERVER, "fSingleSessionPerUser", 0)
        print(f"  {Colors.GREEN}✓{Colors.RESET} Single Session: Disabled")
        
        # 4. Disable NLA
        reg_set(winreg.HKEY_LOCAL_MACHINE, REG_RDP_TCP, "SecurityLayer", 0)
        reg_set(winreg.HKEY_LOCAL_MACHINE, REG_RDP_TCP, "UserAuthentication", 0)
        print(f"  {Colors.GREEN}✓{Colors.RESET} NLA: Disabled")
        
        # 5. Disable Shadow
        reg_set(winreg.HKEY_LOCAL_MACHINE, REG_RDP_TCP, "Shadow", 0)
        print(f"  {Colors.GREEN}✓{Colors.RESET} Shadow: Disabled")
        
        # 6. Disable H264 AVC444
        reg_set(winreg.HKEY_LOCAL_MACHINE,
                r"SOFTWARE\Policies\Microsoft\Windows NT\Terminal Services",
                "AVC444ModePreferred", 0)
        print(f"  {Colors.GREEN}✓{Colors.RESET} H264 (AVC444): Disabled")
        
        print(f"\n{Colors.GREEN}[OK]{Colors.RESET} Khôi phục mặc định hoàn tất!")
        
        # Tự động khởi động lại Terminal Services
        print(f"\n{Colors.CYAN}[*]{Colors.RESET} Đang khởi động lại Terminal Services...")
        subprocess.run(['net', 'stop', 'TermService', '/y'], capture_output=True)
        time.sleep(2)
        subprocess.run(['net', 'start', 'TermService'], capture_output=True)
        subprocess.run(['net', 'start', 'UmRdpService'], capture_output=True)
        
        print(f"\n{Colors.GREEN}[OK]{Colors.RESET} Terminal Services đã được khởi động lại!")
        time.sleep(3)
        
    except Exception as e:
        print(f"\n{Colors.RED}[LỖI]{Colors.RESET} {e}")
    
    input(f"\n{Colors.YELLOW}Nhấn Enter để tiếp tục...{Colors.RESET}")

def print_menu():
    """In menu chính"""
    os.system('cls' if os.name == 'nt' else 'clear')
    
    # Hiển thị trạng thái tự động ở phía trên
    print_status_bar()
    
    print(f"{Colors.CYAN}{'='*64}{Colors.RESET}")
    print(f"{Colors.CYAN}{'RDP WRAPPER MANAGER - Python Version':^64}{Colors.RESET}")
    print(f"{Colors.CYAN}{'='*64}{Colors.RESET}\n")
    
    options = [
        ("1", "Cài đặt Nhanh (Recommended Settings)"),
        ("2", "Xem chi tiết trạng thái (Diagnostics)"),
        ("3", "Bật/Tắt RDP (Enable/Disable RDP)"),
        ("4", "Bật/Tắt Single Session per User"),
        ("5", "Đặt chế độ xác thực NLA"),
        ("6", "Đặt chế độ Session Shadowing"),
        ("7", "Cập nhật RDP Wrapper INI"),
        ("8", "Khởi động lại Terminal Services"),
        ("9", "Test kết nối RDP (mstsc)"),
        ("A", "Cấu hình port RDP"),
        ("B", "Bật/Tắt H264 Mode (AVC444)"),
        ("C", "Bật/Tắt Ẩn người dùng cuối"),
        ("D", "Bật/Tắt Honor Legacy Settings"),
        ("I", "Cài đặt RDP Wrapper"),
        ("J", "Gỡ cài đặt RDP Wrapper"),
        ("R", "Khôi phục cài đặt mặc định"),
        ("0", "Thoát"),
    ]
    
    for num, desc in options:
        print(f"  {Colors.GREEN}[{num}]{Colors.RESET} {desc}")
    
    print(f"\n{Colors.YELLOW}Lưu ý: Cần chạy với quyền Administrator{Colors.RESET}")
    print(f"{Colors.CYAN}{'='*64}{Colors.RESET}\n")

def get_service_dll():
    """Lấy đường dẫn ServiceDll của TermService"""
    return reg_query(winreg.HKEY_LOCAL_MACHINE, REG_TERM_PARAMETERS, "ServiceDll")

def get_hide_users_status():
    """Lấy trạng thái Hide Users (dontdisplaylastusername)"""
    val = reg_query(
        winreg.HKEY_LOCAL_MACHINE,
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System",
        "dontdisplaylastusername"
    )
    if val is None:
        return None
    return val == 1

def set_hide_users(enable=True):
    """Bật/Tắt ẩn người dùng cuối"""
    reg_path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System"
    reg_set(
        winreg.HKEY_LOCAL_MACHINE,
        reg_path,
        "dontdisplaylastusername",
        1 if enable else 0
    )
    return True

def get_legacy_settings_status():
    """Lấy trạng thái HonorLegacySettings"""
    val = reg_query(
        winreg.HKEY_LOCAL_MACHINE,
        REG_TERMINAL_SERVER,
        "HonorLegacySettings"
    )
    if val is None:
        return None
    return val == 1

def set_legacy_settings(enable=True):
    """Bật/Tắt Honor Legacy Settings"""
    reg_set(
        winreg.HKEY_LOCAL_MACHINE,
        REG_TERMINAL_SERVER,
        "HonorLegacySettings",
        1 if enable else 0
    )
    return True

def get_listener_status():
    """Kiểm tra RDP Listener có đang hoạt động không"""
    try:
        result = subprocess.run(
            ['powershell', '-Command', 
             'Get-ChildItem -Path "RDS:\\ListenerRDP" -ErrorAction SilentlyContinue | Select-Object -First 1'],
            capture_output=True, text=True
        )
        # Cách khác: kiểm tra qua netstat
        result2 = subprocess.run(['netstat', '-an'], capture_output=True, text=True)
        for line in result2.stdout.split('\n'):
            if 'LISTENING' in line and ':3389' in line:
                return True
        return False
    except:
        return None

def get_wrapper_version():
    """Lấy phiên bản RDP Wrapper"""
    service_dll = get_service_dll()
    if service_dll and 'rdpwrap' in service_dll.lower():
        # Expand environment variables
        dll_path = os.path.expandvars(service_dll)
        try:
            result = subprocess.run(
                f'powershell -Command "(Get-Item \\"{dll_path}\\").VersionInfo.FileVersion"',
                shell=True, capture_output=True, text=True
            )
            if result.returncode == 0 and result.stdout.strip():
                return result.stdout.strip()
        except:
            pass
    return None

def get_termsrv_version():
    """Lấy phiên bản Terminal Services (termsrv.dll)"""
    system_root = os.environ.get('SystemRoot', r'C:\Windows')
    termsrv_path = os.path.join(system_root, 'System32', 'termsrv.dll')
    try:
        result = subprocess.run(
            f'powershell -Command "(Get-Item \\"{termsrv_path}\\").VersionInfo.FileVersion"',
            shell=True, capture_output=True, text=True
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()
    except:
        pass
    return None

def check_support_status():
    """Kiểm tra trạng thái hỗ trợ"""
    termsrv_version = get_termsrv_version()
    if not termsrv_version:
        return 0, "Unknown"
    
    # Kiểm tra INI file
    service_dll = get_service_dll()
    if service_dll and 'rdpwrap' in service_dll.lower():
        ini_path = os.path.join(os.path.dirname(os.path.expandvars(service_dll)), 'rdpwrap.ini')
        if os.path.exists(ini_path):
            try:
                with open(ini_path, 'r', encoding='utf-8', errors='ignore') as f:
                    ini_content = f.read()
                
                # Check if version is in INI
                if f"[{termsrv_version}]" in ini_content:
                    return 2, "Fully supported"
                
                # Check if partial
                major_minor = '.'.join(termsrv_version.split('.')[:2])
                if major_minor in ['10.0', '6.3', '6.2', '6.1', '6.0']:
                    return 1, "Partially supported"
            except:
                pass
    
    return 0, "Not supported"

def get_h264_status():
    """Lấy trạng thái H264 mode"""
    val = reg_query(
        winreg.HKEY_LOCAL_MACHINE,
        r"SOFTWARE\Policies\Microsoft\Windows NT\Terminal Services",
        "AVC444ModePreferred"
    )
    if val is None:
        return None
    return val == 1

def set_h264_mode(enable=True):
    """Bật/Tắt chế độ H264 444 Mode"""
    reg_path = r"SOFTWARE\Policies\Microsoft\Windows NT\Terminal Services"
    
    if enable:
        reg_set(
            winreg.HKEY_LOCAL_MACHINE,
            reg_path,
            "AVC444ModePreferred",
            1
        )
        return True
    else:
        reg_set(
            winreg.HKEY_LOCAL_MACHINE,
            reg_path,
            "AVC444ModePreferred",
            0
        )
        return True

def get_term_service_state():
    """Lấy trạng thái TermService"""
    code, stdout, _ = exec_cmd('sc query TermService')
    if code == 0:
        for line in stdout.split('\n'):
            if 'STATE' in line:
                return line.split(':')[-1].strip()
    return "Unknown"

def get_rdp_port():
    """Lấy port RDP hiện tại"""
    port = reg_query(winreg.HKEY_LOCAL_MACHINE, REG_RDP_TCP, "PortNumber")
    return port if port else 3389

def get_rdp_enabled():
    """Kiểm tra RDP có được bật không"""
    val = reg_query(winreg.HKEY_LOCAL_MACHINE, REG_TERMINAL_SERVER, "fDenyTSConnections")
    return val == 0 if val is not None else None

def get_single_session():
    """Lấy cấu hình Single Session per User"""
    val = reg_query(winreg.HKEY_LOCAL_MACHINE, REG_TERMINAL_SERVER, "fSingleSessionPerUser")
    return val == 1 if val is not None else None

def get_nla_status():
    """Lấy trạng thái NLA"""
    sec = reg_query(winreg.HKEY_LOCAL_MACHINE, REG_RDP_TCP, "SecurityLayer")
    auth = reg_query(winreg.HKEY_LOCAL_MACHINE, REG_RDP_TCP, "UserAuthentication")
    
    if sec == 2 and auth == 1:
        return "NLA Enabled"
    elif sec == 1:
        return "TLS"
    elif sec == 0:
        return "RDP Security Layer"
    return "Unknown"

def get_shadow_status():
    """Lấy trạng thái Shadowing"""
    val = reg_query(winreg.HKEY_LOCAL_MACHINE, REG_RDP_TCP, "Shadow")
    if val is None:
        return "Unknown"
    
    shadows = {
        0: "Disabled",
        1: "Enabled with user permission",
        2: "Enabled without permission",
        3: "Full access with user permission"
    }
    return shadows.get(val, f"Unknown ({val})")

# ============================================================
# CHỨC NĂNG 1: DIAGNOSTICS
# ============================================================
def diagnostics():
    """Xem chi tiết trạng thái"""
    print_header("CHỨC NĂNG 1: CHI TIẾT TRẠNG THÁI RDP")
    
    # Kiểm tra Wrapper
    print(f"{Colors.CYAN}--- Thông tin ServiceDll ---{Colors.RESET}")
    service_dll = get_service_dll()
    print(f"  ServiceDll: {service_dll}")
    
    if service_dll:
        if 'rdpwrap.dll' in service_dll.lower():
            wrapper_status = f"{Colors.GREEN}Installed{Colors.RESET}"
        elif 'termsrv.dll' in service_dll.lower():
            wrapper_status = f"{Colors.YELLOW}Not Installed{Colors.RESET}"
        else:
            wrapper_status = f"{Colors.RED}3rd-party{Colors.RESET}"
    else:
        wrapper_status = f"{Colors.RED}Not Found{Colors.RESET}"
    
    print(f"\n{Colors.CYAN}--- Trạng thái Wrapper ---{Colors.RESET}")
    print(f"  Trạng thái: {wrapper_status}")
    
    # Trạng thái TermService
    print(f"\n{Colors.CYAN}--- Trạng thái Terminal Services ---{Colors.RESET}")
    ts_state = get_term_service_state()
    if 'RUNNING' in ts_state:
        print(f"  Trạng thái: {Colors.GREEN}{ts_state}{Colors.RESET}")
    else:
        print(f"  Trạng thái: {Colors.RED}{ts_state}{Colors.RESET}")
    
    # Port RDP
    print(f"\n{Colors.CYAN}--- RDP Listener ---{Colors.RESET}")
    port = get_rdp_port()
    print(f"  Port: {port}")
    
    # RDP enabled
    print(f"\n{Colors.CYAN}--- Cấu hình RDP ---{Colors.RESET}")
    rdp_enabled = get_rdp_enabled()
    if rdp_enabled is True:
        print(f"  RDP: {Colors.GREEN}Enabled{Colors.RESET}")
    elif rdp_enabled is False:
        print(f"  RDP: {Colors.RED}Disabled{Colors.RESET}")
    else:
        print(f"  RDP: {Colors.YELLOW}Unknown{Colors.RESET}")
    
    # Single Session
    single = get_single_session()
    if single is True:
        print(f"  Single Session per User: {Colors.GREEN}Enabled{Colors.RESET} (1 session/user)")
    elif single is False:
        print(f"  Single Session per User: {Colors.RED}Disabled{Colors.RESET} (nhiều session)")
    
    # NLA
    print(f"\n{Colors.CYAN}--- Xác thực (Authentication) ---{Colors.RESET}")
    sec = reg_query(winreg.HKEY_LOCAL_MACHINE, REG_RDP_TCP, "SecurityLayer")
    auth = reg_query(winreg.HKEY_LOCAL_MACHINE, REG_RDP_TCP, "UserAuthentication")
    
    if sec == 2 and auth == 1:
        print(f"  Chế độ xác thực: {Colors.GREEN}Network Level Authentication (NLA){Colors.RESET}")
    elif sec == 1:
        print(f"  Chế độ xác thực: {Colors.YELLOW}TLS{Colors.RESET}")
    elif sec == 0:
        print(f"  Chế độ xác thực: {Colors.YELLOW}RDP Security Layer{Colors.RESET}")
    else:
        print(f"  Chế độ xác thực: {Colors.YELLOW}Unknown{Colors.RESET}")
    
    # Shadowing
    print(f"\n{Colors.CYAN}--- Session Shadowing ---{Colors.RESET}")
    shadow = get_shadow_status()
    if 'Full access' in shadow:
        print(f"  Shadowing: {Colors.GREEN}{shadow}{Colors.RESET}")
    elif 'Enabled' in shadow:
        print(f"  Shadowing: {Colors.YELLOW}{shadow}{Colors.RESET}")
    elif 'Disabled' in shadow:
        print(f"  Shadowing: {Colors.RED}{shadow}{Colors.RESET}")
    else:
        print(f"  Shadowing: {shadow}")
    
    # INI File
    print(f"\n{Colors.CYAN}--- INI File ---{Colors.RESET}")
    service_dll = get_service_dll()
    if service_dll:
        ini_path = os.path.join(os.path.dirname(os.path.expandvars(service_dll)), "rdpwrap.ini")
    else:
        ini_path = os.path.join(INSTALL_PATH, "rdpwrap.ini")
    
    if os.path.exists(ini_path):
        mtime = os.path.getmtime(ini_path)
        print(f"  INI file: {Colors.GREEN}Tồn tại{Colors.RESET}")
        print(f"  Ngày cập nhật: {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(mtime))}")
    else:
        print(f"  INI file: {Colors.RED}Không tồn tại{Colors.RESET}")
    
    # Hide Users
    print(f"\n{Colors.CYAN}--- User Settings ---{Colors.RESET}")
    hide_users = get_hide_users_status()
    if hide_users is True:
        print(f"  Ẩn người dùng cuối: {Colors.GREEN}Enabled{Colors.RESET}")
    elif hide_users is False:
        print(f"  Ẩn người dùng cuối: {Colors.RED}Disabled{Colors.RESET}")
    
    # Honor Legacy Settings
    legacy = get_legacy_settings_status()
    if legacy is True:
        print(f"  Honor Legacy Settings: {Colors.GREEN}Enabled{Colors.RESET}")
    elif legacy is False:
        print(f"  Honor Legacy Settings: {Colors.RED}Disabled{Colors.RESET}")
    
    # H264 Mode
    print(f"\n{Colors.CYAN}--- H264 Mode ---{Colors.RESET}")
    h264 = get_h264_status()
    if h264 is True:
        print(f"  H264 (AVC444): {Colors.GREEN}Enabled{Colors.RESET}")
    elif h264 is False:
        print(f"  H264 (AVC444): {Colors.RED}Disabled{Colors.RESET}")
    else:
        print(f"  H264 (AVC444): {Colors.YELLOW}Not Configured{Colors.RESET}")
    
    # Thông tin phiên bản
    print(f"\n{Colors.CYAN}--- Phiên bản ---{Colors.RESET}")
    wrap_ver = get_wrapper_version()
    if wrap_ver:
        print(f"  RDP Wrapper: {Colors.GREEN}{wrap_ver}{Colors.RESET}")
    else:
        print(f"  RDP Wrapper: {Colors.YELLOW}N/A{Colors.RESET}")
    
    termsrv_ver = get_termsrv_version()
    if termsrv_ver:
        print(f"  Terminal Services: {termsrv_ver}")
        
        # Check support status
        support_level, support_msg = check_support_status()
        if support_level == 2:
            print(f"  Hỗ trợ: {Colors.GREEN}{support_msg}{Colors.RESET}")
        elif support_level == 1:
            print(f"  Hỗ trợ: {Colors.YELLOW}{support_msg}{Colors.RESET}")
        else:
            print(f"  Hỗ trợ: {Colors.RED}{support_msg}{Colors.RESET}")
    else:
        print(f"  Terminal Services: {Colors.YELLOW}N/A{Colors.RESET}")
    
    # Thông tin hệ thống
    print(f"\n{Colors.CYAN}--- Hệ thống ---{Colors.RESET}")
    print(f"  Máy tính: {os.environ.get('COMPUTERNAME', 'Unknown')}")
    print(f"  Người dùng: {os.environ.get('USERNAME', 'Unknown')}")
    print(f"  Kiến trúc: {os.environ.get('PROCESSOR_ARCHITECTURE', 'Unknown')}")
    
    print(f"\n{Colors.CYAN}{'='*64}{Colors.RESET}")
    input(f"\n{Colors.YELLOW}Nhấn Enter để tiếp tục...{Colors.RESET}")

# ============================================================
# CHỨC NĂNG 2: ENABLE/DISABLE RDP
# ============================================================
def toggle_rdp():
    """Bật/Tắt RDP"""
    print_header("CHỨC NĂNG 2: BẬT/TẮT RDP")
    
    rdp_enabled = get_rdp_enabled()
    
    if rdp_enabled:
        print(f"  Trạng thái hiện tại: {Colors.GREEN}Enabled{Colors.RESET}")
        confirm = input("  Bạn muốn TẮT RDP? (Y/N): ").strip().upper()
        if confirm == 'Y':
            reg_set(winreg.HKEY_LOCAL_MACHINE, REG_TERMINAL_SERVER, "fDenyTSConnections", 1)
            print(f"\n{Colors.GREEN}[OK]{Colors.RESET} RDP đã được TẮT")
    else:
        print(f"  Trạng thái hiện tại: {Colors.RED}Disabled{Colors.RESET}")
        confirm = input("  Bạn muốn BẬT RDP? (Y/N): ").strip().upper()
        if confirm == 'Y':
            reg_set(winreg.HKEY_LOCAL_MACHINE, REG_TERMINAL_SERVER, "fDenyTSConnections", 0)
            print(f"\n{Colors.GREEN}[OK]{Colors.RESET} RDP đã được BẬT")
    
    print(f"\n{Colors.YELLOW}[INFO]:{Colors.RESET} Cần khởi động lại Terminal Services để áp dụng thay đổi")
    input(f"\n{Colors.YELLOW}Nhấn Enter để tiếp tục...{Colors.RESET}")

# ============================================================
# CHỨC NĂNG 3: SINGLE SESSION PER USER
# ============================================================
def toggle_single_session():
    """Bật/Tắt Single Session per User"""
    print_header("CHỨC NĂNG 3: BẬT/TẮT SINGLE SESSION PER USER")
    
    single = get_single_session()
    
    if single:
        print(f"  Trạng thái hiện tại: {Colors.GREEN}Enabled{Colors.RESET} (1 session/user)")
        confirm = input("  Bạn muốn TẮT chế độ này? (Y/N): ").strip().upper()
        if confirm == 'Y':
            reg_set(winreg.HKEY_LOCAL_MACHINE, REG_TERMINAL_SERVER, "fSingleSessionPerUser", 0)
            print(f"\n{Colors.GREEN}[OK]{Colors.RESET} Single Session per User đã được TẮT")
    else:
        print(f"  Trạng thái hiện tại: {Colors.RED}Disabled{Colors.RESET} (nhiều session)")
        confirm = input("  Bạn muốn BẬT chế độ 1 session/user? (Y/N): ").strip().upper()
        if confirm == 'Y':
            reg_set(winreg.HKEY_LOCAL_MACHINE, REG_TERMINAL_SERVER, "fSingleSessionPerUser", 1)
            print(f"\n{Colors.GREEN}[OK]{Colors.RESET} Single Session per User đã được BẬT")
    
    print(f"\n{Colors.YELLOW}[INFO]:{Colors.RESET} Cần khởi động lại Terminal Services để áp dụng thay đổi")
    input(f"\n{Colors.YELLOW}Nhấn Enter để tiếp tục...{Colors.RESET}")

# ============================================================
# CHỨC NĂNG 4: SET NLA
# ============================================================
def set_nla():
    """Đặt chế độ NLA"""
    print_header("CHỨC NĂNG 4: ĐẶT CHẾ ĐỘ XÁC THỰC NLA")
    
    sec = reg_query(winreg.HKEY_LOCAL_MACHINE, REG_RDP_TCP, "SecurityLayer")
    auth = reg_query(winreg.HKEY_LOCAL_MACHINE, REG_RDP_TCP, "UserAuthentication")
    
    if sec == 2 and auth == 1:
        print(f"  Chế độ hiện tại: {Colors.GREEN}Network Level Authentication (NLA) - Đang bật{Colors.RESET}")
    else:
        print(f"  Chế độ hiện tại: {Colors.RED}Network Level Authentication (NLA) - Đang tắt{Colors.RESET}")
    
    print("\n  1. Bật NLA (Network Level Authentication)")
    print("  2. Tắt NLA")
    print("  0. Quay lại")
    
    choice = input("\n  Chọn: ").strip()
    
    if choice == '1':
        reg_set(winreg.HKEY_LOCAL_MACHINE, REG_RDP_TCP, "SecurityLayer", 2)
        reg_set(winreg.HKEY_LOCAL_MACHINE, REG_RDP_TCP, "UserAuthentication", 1)
        print(f"\n{Colors.GREEN}[OK]{Colors.RESET} NLA đã được BẬT")
        print(f"{Colors.YELLOW}[INFO]:{Colors.RESET} Cần khởi động lại Terminal Services")
    elif choice == '2':
        reg_set(winreg.HKEY_LOCAL_MACHINE, REG_RDP_TCP, "SecurityLayer", 0)
        reg_set(winreg.HKEY_LOCAL_MACHINE, REG_RDP_TCP, "UserAuthentication", 0)
        print(f"\n{Colors.GREEN}[OK]{Colors.RESET} NLA đã được TẮT")
        print(f"{Colors.YELLOW}[INFO]:{Colors.RESET} Cần khởi động lại Terminal Services")
    
    input(f"\n{Colors.YELLOW}Nhấn Enter để tiếp tục...{Colors.RESET}")

# ============================================================
# CHỨC NĂNG 5: SET SHADOWING
# ============================================================
def set_shadow():
    """Đặt chế độ Shadowing"""
    print_header("CHỨC NĂNG 5: ĐẶT CHẾ ĐỘ SHADOWING")
    
    shadow = reg_query(winreg.HKEY_LOCAL_MACHINE, REG_RDP_TCP, "Shadow")
    
    print("  Chế độ Shadowing hiện tại:")
    shadow_names = {
        0: "Disabled",
        1: "Enable with user permission",
        2: "Enable without permission",
        3: "Full access with user permission"
    }
    
    if shadow is not None:
        for i, name in shadow_names.items():
            if shadow == i:
                print(f"    [{Colors.GREEN}*{Colors.RESET}] {i} - {name}")
            else:
                print(f"    [{Colors.WHITE} {Colors.RESET}] {i} - {name}")
    
    print("\n  Các lựa chọn:")
    print("  1. Disable Shadowing")
    print("  2. Enable with user permission")
    print("  3. Enable without permission")
    print("  4. Full access with user permission (Recommended)")
    print("  0. Quay lại")
    
    choice = input("\n  Chọn: ").strip()
    
    if choice == '1':
        reg_set(winreg.HKEY_LOCAL_MACHINE, REG_RDP_TCP, "Shadow", 0)
        print(f"\n{Colors.GREEN}[OK]{Colors.RESET} Shadowing đã được TẮT")
    elif choice == '2':
        reg_set(winreg.HKEY_LOCAL_MACHINE, REG_RDP_TCP, "Shadow", 1)
        print(f"\n{Colors.GREEN}[OK]{Colors.RESET} Shadowing đã bật (yêu cầu phép người dùng)")
    elif choice == '3':
        reg_set(winreg.HKEY_LOCAL_MACHINE, REG_RDP_TCP, "Shadow", 2)
        print(f"\n{Colors.GREEN}[OK]{Colors.RESET} Shadowing đã bật (không cần phép)")
    elif choice == '4':
        reg_set(winreg.HKEY_LOCAL_MACHINE, REG_RDP_TCP, "Shadow", 3)
        reg_set(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Policies\Microsoft\Windows NT\Terminal Services", "Shadow", 3)
        print(f"\n{Colors.GREEN}[OK]{Colors.RESET} Shadowing đã đặt: Full access with user permission")
    
    print(f"\n{Colors.YELLOW}[INFO]:{Colors.RESET} Cần khởi động lại Terminal Services")
    input(f"\n{Colors.YELLOW}Nhấn Enter để tiếp tục...{Colors.RESET}")

# ============================================================
# CHỨC NĂNG 6: UPDATE INI
# ============================================================
def update_ini():
    """Cập nhật INI file"""
    print_header("CHỨC NĂNG 6: CẬP NHẬT RDP WRAPPER INI")
    
    # Kiểm tra xem có RDP Wrapper không
    service_dll = reg_query(winreg.HKEY_LOCAL_MACHINE, REG_TERM_PARAMETERS, "ServiceDll")
    
    if service_dll is None or 'rdpwrap' not in service_dll.lower():
        print(f"{Colors.RED}[LỖI]:{Colors.RESET} RDP Wrapper chưa được cài đặt!")
        print(f"  Vui lòng cài đặt RDP Wrapper trước!")
    else:
        print(f"{Colors.GREEN}[*]{Colors.RESET} Đang tải INI file mới nhất...")
        print()
        
        # Gọi script Python thay thế
        current_dir = os.path.dirname(os.path.abspath(__file__))
        inst_script = os.path.join(current_dir, "RDPInst.py")
        
        if os.path.exists(inst_script):
            result = subprocess.run(['python', inst_script, '-w'], capture_output=True, text=True)
            print(result.stdout)
            if result.stderr:
                print(result.stderr)
        else:
            # Fallback: tải trực tiếp
            print(f"{Colors.GREEN}[*]{Colors.RESET} Đang tải INI từ GitHub...")
            ini_url = "https://raw.githubusercontent.com/sebaxakerhtc/rdpwrap.ini/master/rdpwrap.ini"
            
            wrapper_dir = os.path.dirname(service_dll)
            dest_ini = os.path.join(wrapper_dir, "rdpwrap.ini")
            
            try:
                ssl_context = ssl.create_default_context()
                ssl_context.check_hostname = False
                ssl_context.verify_mode = ssl.CERT_NONE
                
                req = urllib.request.Request(ini_url, headers={'User-Agent': 'RDP Wrapper Update'})
                with urllib.request.urlopen(req, context=ssl_context, timeout=30) as response:
                    content = response.read().decode('utf-8')
                
                with open(dest_ini, 'w', encoding='utf-8') as f:
                    f.write(content)
                
                print(f"{Colors.GREEN}[OK]{Colors.RESET} Đã tải INI file mới nhất")
            except Exception as e:
                print(f"{Colors.RED}[LỖI]:{Colors.RESET} Không thể tải INI: {e}")
    
    input(f"\n{Colors.YELLOW}Nhấn Enter để tiếp tục...{Colors.RESET}")

# ============================================================
# CHỨC NĂNG 7: RESTART TERMINAL SERVICES
# ============================================================
def restart_ts():
    """Khởi động lại Terminal Services"""
    print_header("CHỨC NĂNG 7: KHỞI ĐỘNG LẠI TERMINAL SERVICES")
    
    print(f"{Colors.YELLOW}[CẢNH BÁO]:{Colors.RESET} Tất cả các kết nối RDP sẽ bị ngắt!")
    confirm = input("Tiếp tục? (Y/N): ").strip().upper()
    
    if confirm == 'Y':
        print(f"\n{Colors.GREEN}[*]{Colors.RESET} Đang dừng Terminal Services...")
        subprocess.run(['net', 'stop', 'TermService', '/y'], capture_output=True)
        
        print(f"{Colors.GREEN}[*]{Colors.RESET} Đang khởi động Terminal Services...")
        subprocess.run(['net', 'start', 'TermService'], capture_output=True)
        
        # Khởi động UmRdpService
        subprocess.run(['net', 'start', 'UmRdpService'], capture_output=True)
        
        print(f"\n{Colors.GREEN}[OK]{Colors.RESET} Terminal Services đã được khởi động lại")
    
    input(f"\n{Colors.YELLOW}Nhấn Enter để tiếp tục...{Colors.RESET}")

# ============================================================
# CHỨC NĂNG 8: TEST RDP
# ============================================================
def test_rdp():
    """Test kết nối RDP"""
    print_header("CHỨC NĂNG 8: TEST KẾT NỐI RDP")
    
    port = get_rdp_port()
    
    print(f"{Colors.GREEN}[*]{Colors.RESET} Port RDP: {port}")
    print()
    
    # Kiểm tra port có đang lắng nghe không
    result = subprocess.run(['netstat', '-an'], capture_output=True, text=True)
    listening = f":{port} " in result.stdout and "LISTENING" in result.stdout
    
    if listening:
        print(f"{Colors.GREEN}[OK]{Colors.RESET} Port {port} đang lắng nghe")
    else:
        print(f"{Colors.YELLOW}[CẢNH BÁO]:{Colors.RESET} Port {port} không lắng nghe - kiểm tra lại RDP")
    
    print()
    print("  Chọn độ phân giải:")
    print("  1. Mặc định (fullscreen)")
    print("  2. 800x600")
    print("  3. 1024x768")
    print("  4. 1366x768")
    print("  5. 1920x1080")
    print("  0. Quay lại")
    
    choice = input("\n  Chọn: ").strip()
    
    resolution = ""
    if choice == '2':
        resolution = " /w:800 /h:600"
    elif choice == '3':
        resolution = " /w:1024 /h:768"
    elif choice == '4':
        resolution = " /w:1366 /h:768"
    elif choice == '5':
        resolution = " /w:1920 /h:1080"
    elif choice == '0':
        return
    
    # Mở mstsc
    cmd = f'mstsc.exe /v:127.0.0.2:{port}{resolution} /f'
    subprocess.Popen(cmd.split())
    
    print(f"\n{Colors.GREEN}[OK]{Colors.RESET} Đã mở Remote Desktop Connection")
    input(f"\n{Colors.YELLOW}Nhấn Enter để tiếp tục...{Colors.RESET}")

# ============================================================
# CHỨC NĂNG 9: SET PORT
# ============================================================
def set_port():
    """Đặt port RDP"""
    print_header("CHỨC NĂNG 9: CẤU HÌNH PORT RDP")
    
    current_port = get_rdp_port()
    print(f"  Port hiện tại: {current_port}")
    print()
    
    try:
        new_port = int(input("  Nhập port mới (1-65535): ").strip())
    except ValueError:
        print(f"\n{Colors.RED}Lỗi: Vui lòng nhập số hợp lệ{Colors.RESET}")
        input(f"\n{Colors.YELLOW}Nhấn Enter để tiếp tục...{Colors.RESET}")
        return
    
    if new_port < 1 or new_port > 65535:
        print(f"\n{Colors.RED}Lỗi: Port phải từ 1 đến 65535{Colors.RESET}")
        input(f"\n{Colors.YELLOW}Nhấn Enter để tiếp tục...{Colors.RESET}")
        return
    
    print(f"\n{Colors.GREEN}[*]{Colors.RESET} Đang đổi port từ {current_port} sang {new_port}...")
    
    # Đổi port trong registry
    reg_set(winreg.HKEY_LOCAL_MACHINE, REG_RDP_TCP, "PortNumber", new_port)
    
    # Cập nhật firewall
    print(f"{Colors.GREEN}[*]{Colors.RESET} Cập nhật firewall rule...")
    subprocess.run(['netsh', 'advfirewall', 'firewall', 'delete', 'rule', 'name=Remote Desktop'], 
                  capture_output=True)
    subprocess.run(['netsh', 'advfirewall', 'firewall', 'add', 'rule', 
                   'name=Remote Desktop', 'dir=in', 'protocol=tcp', 
                   f'localport={new_port}', 'profile=any', 'action=allow'],
                   capture_output=True)
    subprocess.run(['netsh', 'advfirewall', 'firewall', 'add', 'rule', 
                   'name=Remote Desktop', 'dir=in', 'protocol=udp', 
                   f'localport={new_port}', 'profile=any', 'action=allow'],
                   capture_output=True)
    
    print(f"\n{Colors.GREEN}[OK]{Colors.RESET} Port đã đổi thành {new_port}")
    print(f"{Colors.YELLOW}[INFO]:{Colors.RESET} Cần khởi động lại Terminal Services để áp dụng port mới")
    
    input(f"\n{Colors.YELLOW}Nhấn Enter để tiếp tục...{Colors.RESET}")

# ============================================================
# CHỨC NĂNG 10: H264 MODE
# ============================================================
def set_h264():
    """Bật/Tắt chế độ H264"""
    print_header("CHỨC NĂNG 10: BẬT/TẮT H264 MODE (AVC444)")
    
    print(f"{Colors.CYAN}--- Giới thiệu ---{Colors.RESET}")
    print("  H264 Mode (AVC444) cho phép sử dụng codec H264")
    print("  để mã hóa video với chất lượng cao hơn trong phiên RDP.")
    print("  Yêu cầu: Windows 10 1511+ hoặc Windows Server 2016+")
    print()
    
    # Kiểm tra trạng thái hiện tại
    h264_status = get_h264_status()
    
    print(f"{Colors.CYAN}--- Trạng thái hiện tại ---{Colors.RESET}")
    if h264_status is True:
        print(f"  H264 Mode: {Colors.GREEN}Enabled{Colors.RESET}")
    elif h264_status is False:
        print(f"  H264 Mode: {Colors.RED}Disabled{Colors.RESET}")
    else:
        print(f"  H264 Mode: {Colors.YELLOW}Not Configured{Colors.RESET}")
    
    print()
    print("  1. Bật H264 Mode (AVC444)")
    print("  2. Tắt H264 Mode")
    print("  0. Quay lại")
    
    choice = input("\n  Chọn: ").strip()
    
    if choice == '1':
        set_h264_mode(True)
        print(f"\n{Colors.GREEN}[OK]{Colors.RESET} H264 Mode đã được BẬT")
    elif choice == '2':
        set_h264_mode(False)
        print(f"\n{Colors.GREEN}[OK]{Colors.RESET} H264 Mode đã được TẮT")
    
    print(f"\n{Colors.YELLOW}[INFO]:{Colors.RESET} Cần khởi động lại Terminal Services để áp dụng")
    input(f"\n{Colors.YELLOW}Nhấn Enter để tiếp tục...{Colors.RESET}")

# ============================================================
# CHỨC NĂNG 11: HIDE USERS
# ============================================================
def set_hide_users():
    """Bật/Tắt Ẩn người dùng cuối"""
    print_header("CHỨC NĂNG 11: BẬT/TẮT ẨN NGƯỜI DÙNG CUỐI")
    
    print(f"{Colors.CYAN}--- Giới thiệu ---{Colors.RESET}")
    print("  Khi bật, màn hình đăng nhập sẽ không hiển thị")
    print("  tên người dùng cuối cùng.")
    print()
    
    hide_status = get_hide_users_status()
    
    print(f"{Colors.CYAN}--- Trạng thái hiện tại ---{Colors.RESET}")
    if hide_status is True:
        print(f"  Ẩn người dùng cuối: {Colors.GREEN}Enabled{Colors.RESET}")
    elif hide_status is False:
        print(f"  Ẩn người dùng cuối: {Colors.RED}Disabled{Colors.RESET}")
    else:
        print(f"  Ẩn người dùng cuối: {Colors.YELLOW}Not Configured{Colors.RESET}")
    
    print()
    print("  1. Bật Ẩn người dùng cuối")
    print("  2. Tắt Ẩn người dùng cuối")
    print("  0. Quay lại")
    
    choice = input("\n  Chọn: ").strip()
    
    if choice == '1':
        set_hide_users(True)
        print(f"\n{Colors.GREEN}[OK]{Colors.RESET} Đã BẬT Ẩn người dùng cuối")
    elif choice == '2':
        set_hide_users(False)
        print(f"\n{Colors.GREEN}[OK]{Colors.RESET} Đã TẮT Ẩn người dùng cuối")
    
    input(f"\n{Colors.YELLOW}Nhấn Enter để tiếp tục...{Colors.RESET}")

# ============================================================
# CHỨC NĂNG 12: LEGACY SETTINGS
# ============================================================
def set_legacy():
    """Bật/Tắt Honor Legacy Settings"""
    print_header("CHỨC NĂNG 12: BẬT/TẮT HONOR LEGACY SETTINGS")
    
    print(f"{Colors.CYAN}--- Giới thiệu ---{Colors.RESET}")
    print("  Cho phép sử dụng cấu hình RDP cũ (legacy).")
    print()
    
    legacy_status = get_legacy_settings_status()
    
    print(f"{Colors.CYAN}--- Trạng thái hiện tại ---{Colors.RESET}")
    if legacy_status is True:
        print(f"  Honor Legacy Settings: {Colors.GREEN}Enabled{Colors.RESET}")
    elif legacy_status is False:
        print(f"  Honor Legacy Settings: {Colors.RED}Disabled{Colors.RESET}")
    else:
        print(f"  Honor Legacy Settings: {Colors.YELLOW}Not Configured{Colors.RESET}")
    
    print()
    print("  1. Bật Honor Legacy Settings")
    print("  2. Tắt Honor Legacy Settings")
    print("  0. Quay lại")
    
    choice = input("\n  Chọn: ").strip()
    
    if choice == '1':
        set_legacy_settings(True)
        print(f"\n{Colors.GREEN}[OK]{Colors.RESET} Đã BẬT Honor Legacy Settings")
    elif choice == '2':
        set_legacy_settings(False)
        print(f"\n{Colors.GREEN}[OK]{Colors.RESET} Đã TẮT Honor Legacy Settings")
    
    print(f"\n{Colors.YELLOW}[INFO]:{Colors.RESET} Cần khởi động lại Terminal Services để áp dụng")
    input(f"\n{Colors.YELLOW}Nhấn Enter để tiếp tục...{Colors.RESET}")

# ============================================================
# MAIN
# ============================================================
def main():
    """Hàm chính"""
    # Kiểm tra quyền Admin
    if not is_admin():
        run_as_admin()
    
    while True:
        print_menu()
        
        choice = input(f"{Colors.GREEN}Chọn chức năng [0-9, A-D, I-J, R]: {Colors.RESET}").strip()
        
        if choice == '1':
            quick_install()
        elif choice == '2':
            diagnostics()
        elif choice == '3':
            toggle_rdp()
        elif choice == '4':
            toggle_single_session()
        elif choice == '5':
            set_nla()
        elif choice == '6':
            set_shadow()
        elif choice == '7':
            update_ini()
        elif choice == '8':
            restart_ts()
        elif choice == '9':
            test_rdp()
        elif choice.lower() == 'a':
            set_port()
        elif choice.lower() == 'b':
            set_h264()
        elif choice.lower() == 'c':
            set_hide_users()
        elif choice.lower() == 'd':
            set_legacy()
        elif choice.lower() == 'i':
            install_rdp_wrapper()
        elif choice.lower() == 'j':
            uninstall_rdp_wrapper()
        elif choice.lower() == 'r':
            restore_default()
        elif choice == '0':
            print(f"\n{Colors.CYAN}Tạm biệt!{Colors.RESET}\n")
            break
        else:
            print(f"\n{Colors.RED}Lựa chọn không hợp lệ!{Colors.RESET}")
            time.sleep(1)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print(f"\n\n{Colors.YELLOW}Đã thoát{Colors.RESET}\n")
    except Exception as e:
        print(f"\n{Colors.RED}Lỗi: {e}{Colors.RESET}")
        input(f"\n{Colors.YELLOW}Nhấn Enter để thoát...{Colors.RESET}")
