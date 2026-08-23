import subprocess

def get_windows_uuid():
    try:
        cmd = 'powershell -Command "(Get-CimInstance -Class Win32_ComputerSystemProduct).UUID"'
        output = subprocess.check_output(cmd, shell=True).decode().strip()
        if output:
            return output
    except Exception:
        pass
    try:
        output = subprocess.check_output('wmic csproduct get uuid', shell=True).decode()
        lines = output.strip().split('\n')
        uuid = lines[1].strip() if len(lines) > 1 else None
        return uuid
    except Exception as e:
        print("Error fetching UUID:", e)
        return "1E5E-C97B-550E-46BE"

if __name__ == "__main__":
    print("Windows UUID:", get_windows_uuid())

