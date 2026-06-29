import os
import sys

def main():
    current_dir = os.path.dirname(os.path.abspath(__file__))
    ps_script = os.path.join(current_dir, "run_server_auto.ps1")
    
    if not os.path.exists(ps_script):
        print(f"Error: {ps_script} does not exist.")
        sys.exit(1)
        
    startup_dir = os.path.join(os.environ['APPDATA'], 'Microsoft', 'Windows', 'Start Menu', 'Programs', 'Startup')
    vbs_path = os.path.join(startup_dir, "StartMarketingAIServer.vbs")
    
    print(f"Target VBS path: {vbs_path}")
    
    # WshShell.Run option 0 hides the window completely
    vbs_content = f'''Set WshShell = CreateObject("WScript.Shell")
WshShell.Run "powershell.exe -ExecutionPolicy Bypass -File ""{ps_script}""", 0, false
'''
    
    try:
        with open(vbs_path, "w", encoding="utf-8") as f:
            f.write(vbs_content)
        print("Successfully registered FastAPI server to run at startup/logon via VBScript!")
    except Exception as e:
        print(f"Error writing startup script: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
