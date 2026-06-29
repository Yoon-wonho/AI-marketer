import os
import json
import urllib.request
import urllib.error

# Config
OLLAMA_URL = "http://localhost:11434/v1/chat/completions"
MODEL_NAME = "gemma4:e2b"
OUTPUT_FILE = "content.json"

# Backup default content in case Ollama is offline or fails
BACKUP_CONTENT = {
    "brandName": "AETHERIS NEURAL",
    "tagline": "인류의 한계를 넘어, 은하계 수준의 기술을 설계합니다",
    "heroDescription": "에테리스 뉴럴은 양자 연산, 인공 중력 제어, 그리고 초공간 신경망 링크 기술을 융합하여 인류가 은하계 문명으로 도약할 수 있도록 이끕니다. 지금 바로 신경 연결을 활성화하고 미래를 설계하십시오.",
    "features": [
        {
            "title": "양자 의식 합성기",
            "description": "다차원 양자 컴퓨터를 이용해 인간의 신경망을 인공 신경 매트릭스와 실시간으로 연결하고 사고의 대역폭을 극대화합니다.",
            "icon": "cpu"
        },
        {
            "title": "항중력 보존장 실드",
            "description": "물리적 시공간 왜곡을 제어하여 임의의 반중력 영역을 설계하고, 외부 충격과 중력파로부터 우주선 및 기지를 완벽히 보호합니다.",
            "icon": "shield"
        },
        {
            "title": "초공간 분산 데이터 노드",
            "description": "웜홀 데이터 빔을 활용하여 빛의 속도를 넘어서는 실시간 은하 전역 통신망 및 탈중앙화 정보 보존 인프라를 구축합니다.",
            "icon": "database"
        }
    ],
    "terminalWelcome": "[SYS_LOAD] Aetheris Core v8.9.2-ALPHA ... 연결 성공. 중력 제어 장치 대기 중. 신경 링크 상태 안정."
}

def query_ollama():
    prompt = {
        "model": MODEL_NAME,
        "messages": [
            {
                "role": "system",
                "content": "You are a futuristic UI content generator. You must output ONLY a valid JSON object matching the requested schema. Do not output any thinking process, explanations, preamble, or markdown code blocks. The response must be raw JSON."
            },
            {
                "role": "user",
                "content": (
                    "Generate content for a futuristic technology corporation website. "
                    "Provide a JSON object with the following keys:\n"
                    "- brandName: A cool, sci-fi corporation name.\n"
                    "- tagline: A high-tech, inspiring tagline.\n"
                    "- heroDescription: An exciting description of their services (quantum computing, neural interfaces, anti-gravity travel).\n"
                    "- features: An array of exactly 3 objects. Each object must have keys 'title', 'description', and 'icon' (choose from: 'cpu', 'activity', 'globe', 'shield', 'zap', 'database').\n"
                    "- terminalWelcome: A sci-fi welcome/loading log message for a terminal console.\n\n"
                    "All text must be written in Korean, keeping the sci-fi tone high-tech, cool, and highly professional."
                )
            }
        ],
        "response_format": { "type": "json_object" },
        "temperature": 0.3
    }
    
    headers = {
        "Content-Type": "application/json"
    }
    
    data = json.dumps(prompt).encode('utf-8')
    req = urllib.request.Request(OLLAMA_URL, data=data, headers=headers, method='POST')
    
    print(f"Querying local Ollama model '{MODEL_NAME}' at {OLLAMA_URL}...")
    
    try:
        # Increase timeout because local model generation can take time
        with urllib.request.urlopen(req, timeout=45) as response:
            res_body = response.read().decode('utf-8')
            res_json = json.loads(res_body)
            content_str = res_json['choices'][0]['message']['content'].strip()
            
            # Ollama sometimes wraps output in markdown code blocks even with json_object format
            if content_str.startswith("```"):
                # strip out markdown blocks
                lines = content_str.split("\n")
                if lines[0].startswith("```"):
                    lines = lines[1:]
                if lines[-1].startswith("```"):
                    lines = lines[:-1]
                content_str = "\n".join(lines).strip()
                
            generated_content = json.loads(content_str)
            print("Successfully received generated content from Ollama.")
            return generated_content
    except Exception as e:
        print(f"Error querying Ollama: {e}")
        print("Falling back to pre-defined futuristic content.")
        return BACKUP_CONTENT

def main():
    content = query_ollama()
    
    # Validate structure to make sure keys exist
    for key in ["brandName", "tagline", "heroDescription", "features", "terminalWelcome"]:
        if key not in content:
            print(f"Missing key '{key}' in generated content. Using backup version.")
            content = BACKUP_CONTENT
            break
            
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(content, f, ensure_ascii=False, indent=2)
        
    print(f"Saved content to {OUTPUT_FILE}")

if __name__ == "__main__":
    main()
