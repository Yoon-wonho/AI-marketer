import os
import sqlite3
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

# Import metrics
from tracking import get_stats
from cost_tracker import get_recommendation
from product_manager import get_product

load_dotenv()

DB_PATH = Path(__file__).parent / "data" / "marketing.db"
REPORTS_DIR = Path(__file__).parent / "data" / "reports"
WORKSPACE_REPORTS_DIR = Path("c:/안티그래비티 자동 수익화 에이전트/ollama-test/reports")

def compile_marketing_report(product_id: str) -> tuple[str, str, str]:
    """
    특정 제품에 대한 마케팅 성과 보고서를 마크다운 및 HTML 형태로 컴파일합니다.
    Returns:
        (product_name, markdown_content, html_content)
    """
    prod = get_product(product_id)
    product_name = prod["name"] if prod else "미지정 제품"
    category = prod["category"] if prod else "기타"
    price = f"{prod['price']:,.0f}원" if prod else "0원"
    desc = prod["description"] if prod else ""
    
    stats = get_stats(product_id)
    cost_rec = get_recommendation()
    
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    # 1. Markdown Version
    md = f"""# 📊 AI 마케팅 성과 보고서 - {product_name}
    
* **작성 일시**: {timestamp}
* **대상 제품**: {product_name} (카테고리: {category} / 가격: {price})
* **제품 설명**: {desc}

---

## 1. 누적 마케팅 성과 지표 (Cumulative Metrics)
* **총 노출수 (Views)**: {stats['total_views']} 회
* **총 클릭수 (Clicks)**: {stats['total_clicks']} 회
* **총 전환수 (Converts)**: {stats['total_converts']} 회
* **클릭률 (CTR)**: {stats['overall_ctr']}%
* **전환율 (CVR)**: {stats['overall_cvr']}%

---

## 2. 세그먼트별 성과 상세
"""
    if stats['by_segment']:
        for seg, data in stats['by_segment'].items():
            md += f"""
### 👥 세그먼트: {seg}
- **노출수**: {data['views']} 회 | **클릭수**: {data['clicks']} 회 | **전환수**: {data['converts']} 회
- **CTR**: {data['ctr']}% | **CVR**: {data['cvr']}%
"""
    else:
        md += "\n* 성과 기록이 아직 축적되지 않았습니다.\n"

    md += f"""
---

## 3. Ollama AI 비용 효율 추천 및 팁 (Cost Efficiency)
* **가장 효율적인 세그먼트**: `{cost_rec.get('best_segment', 'N/A')}` (CVR: {cost_rec.get('best_cvr', 0.0)}%)
* **추천 분석 내용**: {cost_rec.get('reason', 'N/A')}
"""
    if cost_rec.get('tips'):
        md += "\n**💡 AI 비용 절감 팁**:\n"
        for tip in cost_rec['tips']:
            md += f"- {tip}\n"

    # 2. HTML Version (Styled for Email)
    html = f"""
    <html>
    <head>
        <style>
            body {{ font-family: 'Malgun Gothic', 'Arial', sans-serif; background-color: #f8fafc; color: #1e293b; padding: 20px; }}
            .report-card {{ background: white; border: 1px solid #e2e8f0; border-radius: 12px; padding: 30px; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.1); max-width: 650px; margin: 0 auto; }}
            h1 {{ color: #1e1b4b; border-bottom: 2px solid #3b82f6; padding-bottom: 10px; font-size: 20px; }}
            h2 {{ color: #475569; font-size: 16px; margin-top: 25px; border-bottom: 1px solid #f1f5f9; padding-bottom: 5px; }}
            .metric-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin: 15px 0; }}
            .metric-box {{ background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 12px; text-align: center; }}
            .metric-val {{ font-size: 20px; font-weight: bold; color: #3b82f6; margin-top: 5px; }}
            .tip-box {{ background: #eff6ff; border-left: 4px solid #3b82f6; padding: 15px; border-radius: 4px; margin-top: 15px; font-size: 13px; }}
            .footer {{ text-align: center; font-size: 11px; color: #94a3b8; margin-top: 30px; border-top: 1px solid #e2e8f0; padding-top: 15px; }}
        </style>
    </head>
    <body>
        <div class="report-card">
            <h1>📊 AI 마케팅 성과 보고서 - {product_name}</h1>
            <p style="font-size:12px; color:#64748b; margin-bottom: 20px;">작성 시각: {timestamp}</p>
            
            <h2>📋 제품 요약 정보</h2>
            <p style="font-size:14px; line-height: 1.6;">
                <strong>제품명:</strong> {product_name}<br>
                <strong>카테고리/가격:</strong> {category} / {price}<br>
                <strong>제품 설명:</strong> {desc}
            </p>

            <h2>📈 누적 마케팅 성과</h2>
            <div class="metric-grid">
                <div class="metric-box">
                    <div style="font-size:11px; color:#64748b;">총 노출수</div>
                    <div class="metric-val">{stats['total_views']}</div>
                </div>
                <div class="metric-box">
                    <div style="font-size:11px; color:#64748b;">클릭률 (CTR)</div>
                    <div class="metric-val">{stats['overall_ctr']}%</div>
                </div>
                <div class="metric-box">
                    <div style="font-size:11px; color:#64748b;">전환율 (CVR)</div>
                    <div class="metric-val">{stats['overall_cvr']}%</div>
                </div>
            </div>

            <h2>💡 AI 비용 효율 최적화 추천</h2>
            <p style="font-size: 13px; line-height: 1.5;">
                <strong>최적 효율 세그먼트:</strong> <code style="background:#f1f5f9; padding:2px 6px; border-radius:4px;">{cost_rec.get('best_segment', 'general')}</code> (CVR: {cost_rec.get('best_cvr', 0.0)}%)<br>
                <strong>판단 근거:</strong> {cost_rec.get('reason', 'N/A')}
            </p>
    """
    if cost_rec.get('tips'):
        html += "<div class='tip-box'><strong>💡 AI 비용 절감 권장 사항:</strong><ul style='margin-top:5px; margin-bottom:0; padding-left:20px;'>"
        for tip in cost_rec['tips']:
            html += f"<li>{tip}</li>"
        html += "</ul></div>"

    html += f"""
            <div class="footer">
                본 메일은 Aetheris Neural Core 마케팅 시스템에서 24시간마다 자동 발송되는 성과 보고서입니다.
            </div>
        </div>
    </body>
    </html>
    """
    
    return product_name, md, html

def send_gmail_report(recipient_email: str, product_id: str) -> dict:
    """
    성과 리포트를 컴파일하여 설정된 Gmail 주소로 SMTP를 통해 전송합니다.
    설정되지 않았거나 전송 실패 시 로컬 파일에 마크다운 리포트로 저장합니다.
    """
    sender_email = os.getenv("SMTP_SENDER_EMAIL", "")
    sender_pw = os.getenv("SMTP_SENDER_PASSWORD", "")
    
    product_name, md_content, html_content = compile_marketing_report(product_id)
    
    timestamp_slug = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # 1. Save locally as fallback/audit log
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    local_path = REPORTS_DIR / f"report_{product_id}_{timestamp_slug}.md"
    with open(local_path, "w", encoding="utf-8") as f:
        f.write(md_content)
        
    # Also save to workspace reports folder for user visibility
    try:
        WORKSPACE_REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        workspace_path = WORKSPACE_REPORTS_DIR / f"report_{product_id}_{timestamp_slug}.md"
        with open(workspace_path, "w", encoding="utf-8") as f:
            f.write(md_content)
        workspace_saved = True
        print(f"[ReportScheduler] 로컬 워크스페이스 보고서 저장 완료: {workspace_path}")
    except Exception as workspace_err:
        workspace_saved = False
        print(f"[ReportScheduler] 워크스페이스 저장 실패: {workspace_err}")

    # 2. Check if SMTP configuration is set
    smtp_enabled = sender_email and sender_pw and "@gmail.com" in sender_email and "your-" not in sender_email
    
    if not smtp_enabled:
        msg = f"[Gmail 발송 중단] SMTP 로그인 설정정보(.env)가 없거나 올바르지 않습니다. 보고서를 로컬 파일에 저장함: {local_path}"
        print(msg)
        return {
            "success": False,
            "saved_locally": True,
            "local_path": str(local_path),
            "reason": "SMTP credentials not configured"
        }
        
    # 3. Attempt SMTP Send via Gmail
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = f"[Aetheris AI] 마케팅 성과 보고서 - {product_name}"
        msg["From"] = sender_email
        msg["To"] = recipient_email
        
        # Attach both plain text and HTML versions
        msg.attach(MIMEText(md_content, "plain", "utf-8"))
        msg.attach(MIMEText(html_content, "html", "utf-8"))
        
        # Connect to Gmail SMTP
        print(f"[ReportScheduler] SMTP 연결 진행 중 (smtp.gmail.com:587)...")
        with smtplib.SMTP("smtp.gmail.com", 587) as server:
            server.starttls()
            server.login(sender_email, sender_pw)
            server.sendmail(sender_email, recipient_email, msg.as_string())
            
        print(f"[ReportScheduler] 성과 보고서 메일 발송 성공! -> {recipient_email}")
        return {
            "success": True,
            "recipient": recipient_email,
            "saved_locally": True,
            "local_path": str(local_path)
        }
    except Exception as smtp_err:
        err_msg = f"[Gmail 발송 에러] SMTP 전송 오류 발생: {smtp_err}. 로컬 파일에 안전하게 저장 완료."
        print(err_msg)
        return {
            "success": False,
            "saved_locally": True,
            "local_path": str(local_path),
            "reason": str(smtp_err)
        }
