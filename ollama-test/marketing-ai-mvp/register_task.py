import os
import subprocess
import sys

def main():
    current_dir = os.path.dirname(os.path.abspath(__file__))
    script_path = os.path.join(current_dir, "run_server_auto.ps1")
    
    print(f"Target script path: {script_path}")
    
    if not os.path.exists(script_path):
        print(f"Error: {script_path} does not exist.")
        sys.exit(1)
        
    task_name = "MarketingAIServer"
    
    # 1. Unregister if exists
    print(f"Checking and removing existing task: {task_name}...")
    subprocess.run(["schtasks", "/delete", "/tn", task_name, "/f"], capture_output=True)
    
    # 2. Register task
    print(f"Registering scheduled task {task_name}...")
    cmd = [
        "schtasks", "/create",
        "/tn", task_name,
        "/tr", f"powershell.exe -WindowStyle Hidden -ExecutionPolicy Bypass -File \"{script_path}\"",
        "/sc", "ONLOGON",
        "/ru", "",
        "/f"
    ]
    
    result = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    
    if result.returncode == 0:
        print("Successfully registered task!")
        print(result.stdout)
    else:
        print(f"Failed to register task. Exit code: {result.returncode}")
        print("STDOUT:", result.stdout)
        print("STDERR:", result.stderr)
        sys.exit(result.returncode)

if __name__ == "__main__":
    main()
