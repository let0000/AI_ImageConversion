import streamlit as st
import google.generativeai as genai
from PIL import Image
import re
import os
from pathlib import Path
from datetime import datetime

# 1. 페이지 기본 설정 및 제목 (어르신들을 위해 넓은 화면 사용)
st.set_page_config(page_title="AI 이미지 변환기", layout="wide")
st.title("📄 AI 이미지 변환기")
st.write("이미지를 올리고 버튼을 누르세요. 생성된 표의 칸을 클릭하면 복사됩니다.")

# 2. Gemini API 키 설정
# .streamlit/secrets.toml 파일에 대문자로 GEMINI_API_KEY = "내키" 형태로 저장되어 있어야 합니다.
GOOGLE_API_KEY = st.secrets.get("GEMINI_API_KEY")

if not GOOGLE_API_KEY:
    st.error("⚠️ `.streamlit/secrets.toml` 파일에서 'GEMINI_API_KEY'를 읽어오지 못했습니다. 설정을 확인해 주세요.")
    st.stop()
else:
    genai.configure(api_key=GOOGLE_API_KEY)

# 세션 상태 초기화 (페이지별 추출된 HTML 데이터를 메모리에 보관)
if "page_html_dict" not in st.session_state:
    st.session_state.page_html_dict = {}
if "analyzed_files_hash" not in st.session_state:
    st.session_state.analyzed_files_hash = None

# 3. 파일 업로더 컴포넌트
uploaded_files = st.file_uploader(
    "납품내역서 이미지 파일들을 다중 선택하세요 (PNG, JPG, JPEG)", 
    type=["png", "jpg", "jpeg"], 
    accept_multiple_files=True
)

if uploaded_files and len(uploaded_files) > 0:
    # 업로드된 파일의 해시값 생성 (파일이 바뀌었는지 감지)
    current_files_hash = "+".join(sorted([f.name for f in uploaded_files]))
    
    if st.session_state.analyzed_files_hash != current_files_hash:
        st.session_state.page_html_dict = {}
        st.session_state.analyzed_files_hash = current_files_hash

    st.markdown("---")
    
    # 4. 분석 시작 버튼 (어르신들도 잘 보이게 크고 주황색으로)
    if st.button("🚀 모든 이미지 분석 및 표 생성 시작", type="primary"):
        with st.spinner(f"AI가 {len(uploaded_files)}장의 이미지를 정밀 분석하여 표를 만들고 있습니다... "):
            try:
                model = genai.GenerativeModel('gemini-2.5-flash')
                
                # 각 페이지별로 루프를 돌며 독립적으로 표 추출 진행
                for idx, f in enumerate(uploaded_files):
                    img = Image.open(f)
                    
                    # AI에게 줄 고도화된 프롬프트 (클릭 복사 기능 및 깨짐 방지 인라인 CSS 포함)
                    prompt = f"""
                    제공된 이미지는 순서대로 이어지는 이미지 중 [{idx + 1}번째 페이지] 이미지야.
                    이 서류의 내용을 웹 화면에서 깨짐 없이 볼 수 있도록 HTML `<table>` 코드로 작성해줘.
                    
                    ★핵심 지시사항 (클릭 복사 기능 구현):
                    - 표 안의 데이터를 담는 모든 <td> 태그에 onclick="copyText(this)" 속성을 넣고, 마우스를 올리면 손가락 모양이 되도록 cursor: pointer;를 추가해줘.
                    - 글자가 아래로 쪼개져서 깨지지 않도록 모든 <td>와 <th>에 `white-space: nowrap;` 인라인 스타일을 적용해줘.
                    - 제목 열(th)은 복사 대상에서 제외해도 괜찮아.

                    일반 주의사항:
                    1. 절대로 이미지별로 표를 쪼개지 말고, 하나의 거대한 <table>로 만들어줘.
                    2. 첫 이미지 양식을 기준으로 데이터를 누적해줘.
                    3. 마크다운 기호(```html)를 포함해서 오직 HTML 코드만 출력해줘. 다른 설명은 일절 금지야.
                    """
                    
                    response = model.generate_content([prompt, img])
                    response_text = response.text
                    
                    # 💡 [버그 해결 핵심] AI 응답 텍스트에서 <table>...</table> 내용만 정확히 도려내기
                    table_match = re.search(r'(<table[\s\S]*?<\/table>)', response_text)
                    if table_match:
                        html_code = table_match.group(1)
                    else:
                        # 정규식 실패 시 예외 처리: 불순물(```html, 백틱) 강제 세척
                        html_code = response_text.replace("```html", "").replace("```", "").strip()
                    
                    # 딕셔너리에 페이지 번호 키값으로 저장
                    st.session_state.page_html_dict[idx] = html_code
                    
                st.success("✨ 모든 페이지의 표 생성이 완료되었습니다! 아래에서 확인하세요.")
                
            except Exception as e:
                st.error(f"🚨 분석 중 오류가 발생했습니다: {str(e)}")

    # 5. [레이아웃 개편] 탭 기반의 위(이미지) - 아래(표) 대형 배구성
    if st.session_state.page_html_dict:
        st.markdown("---")
        st.subheader("📊 페이지별 검수 양식 (탭을 눌러 이동)")
        
        # 업로드된 파일 개수만큼 탭 생성
        tab_titles = [f"📄 {i+1}번 이미지" for i in range(len(uploaded_files))]
        tabs = st.tabs(tab_titles)
        
        # 🎨 [시인성 강화 CSS] 어르신들도 잘 보이게 글씨 크기 키우고 테두리 선명하게
        common_style_and_script = """
        <style>
            table { width: 100%; border-collapse: collapse; font-family: 'Malgun Gothic', dotum, sans-serif; margin: 15px 0; }
            th, td { border: 2px solid #555; padding: 14px 18px; text-align: center; white-space: nowrap; font-size: 18px !important; } /* 글씨 크기 18px로 대폭 확대 */
            th { background-color: #e9ecef; font-weight: bold; color: #111; border-color: #333; }
            td { background-color: #fff; color: #000; }
            td:hover { background-color: #f1f3f5; } /* 칸에 마우스 올리면 표시 */
            
            #toast-container {
                visibility: hidden; min-width: 200px; background-color: #333; color: #fff;
                text-align: center; border-radius: 6px; padding: 12px; position: fixed;
                z-index: 9999; left: 50%; bottom: 30px; transform: translateX(-50%); font-size: 16px;
            }
            #toast-container.show { visibility: visible; animation: fadein 0.5s, fadeout 0.5s 1.5s; }
            @keyframes fadein { from { bottom: 0; opacity: 0; } to { bottom: 30px; opacity: 1; } }
            @keyframes fadeout { from { bottom: 30px; opacity: 1; } to { bottom: 0; opacity: 0; }}
        </style>
        <div id="toast-container">📋 복사되었습니다!</div>
        <script>
            function copyText(element) {
                const text = element.innerText || element.textContent;
                
                // 클립보드 복사 API 실행
                navigator.clipboard.writeText(text.trim()).then(() => {
                    // 성공 시 토스트 알림창 띄우기
                    const toast = document.getElementById("toast-container");
                    toast.className = "show";
                    setTimeout(function() { toast.className = toast.className.replace("show", ""); }, 2000);
                }).catch(err => {
                    console.error('복사 실패:', err);
                });
            }
        </script>
        """
        
        for idx, tab in enumerate(tabs):
            with tab:
                # 📸 [레이아웃 개편] 원본 서류 사진을 상단에 큼직하게 배치
                st.markdown("**📸 원본 서류 사진** (크게 보려면 마우스를 올리거나 터치하세요)")
                col_img_spacer, col_img_center, col_img_spacer2 = st.columns([1, 15, 1]) # 이미지 크기 극대화
                with col_img_center:
                    st.image(Image.open(uploaded_files[idx]), use_container_width=True)
                
                # 📊 [레이아웃 개편] 추출된 표를 그 바로 아래 배치
                st.markdown("**📊 추출된 표 (칸을 클릭하면 복사됩니다 🖱️)**")
                page_table_html = st.session_state.page_html_dict.get(idx, "")
                
                # 렌더링용 HTML 조립 (공통 스크립트 + 개별 표 데이터)
                render_html = f"""
                <div style="width: 100%; overflow-x: auto; background-color: white; padding: 15px; border-radius: 8px; box-shadow: 0 4px 6px rgba(0,0,0,0.1);">
                    {common_style_and_script}
                    {page_table_html}
                </div>
                """
                
                # 💡 [보안 해결 핵심] unsafe_allow_html=True 옵션을 주입하여 HTML 태그가 정상 렌더링되도록 실행
                st.markdown(render_html, unsafe_allow_html=True)
                    
        # 6. 하단 저장 통합 관리 섹션
        st.markdown("---")
        st.subheader("💾 하나의 HTML 파일로 통합 저장")
        
        default_filename = f"통합_납품내역서_{datetime.now().strftime('%H%M%S')}"
        file_title = st.text_input("📝 저장할 파일 제목을 입력하세요 (확장자 제외)", value=default_filename)
        
        if st.button("💾 입력한 제목으로 바탕화면에 통합 HTML 파일 저장하기", type="secondary"):
            try:
                final_title = file_title.strip() if file_title.strip() else default_filename
                
                # 바탕화면 디렉토리 경로 빌드 (~/Desktop/이미지변환/현재날짜)
                desktop_path = Path(os.path.expanduser("~")) / "Desktop"
                today_str = datetime.now().strftime("%Y-%m-%d")
                target_dir = desktop_path / "이미지변환" / today_str
                
                # 폴더가 없으면 자동 생성
                target_dir.mkdir(parents=True, exist_ok=True)
                
                # 💡 [핵심 로직] 각 페이지의 표 내용 사이에 자연스러운 간격(br)을 두고 문자열 하나로 전면 병합
                combined_tables_body = ""
                for i in range(len(uploaded_files)):
                    if i in st.session_state.page_html_dict:
                        combined_tables_body += f"""
                        <h3 style="font-family: 'Malgun Gothic'; color: #444; margin-top: 30px;">■ 내역서 Page {i+1}</h3>
                        {st.session_state.page_html_dict[i]}
                        <br><hr style="border: 0; height: 1px; background: #eee;"><br>
                        """
                
                # 로컬에 최종 파일 포맷으로 빌드 및 쓰기 작업
                final_html_document = f"""
                <!DOCTYPE html>
                <html lang="ko">
                <head>
                    <meta charset="UTF-8">
                    <title>{final_title}</title>
                    {common_style_and_script}
                </head>
                <body style="background-color: #f8f9fa; padding: 20px;">
                    <div style="max-width: 1200px; margin: 0 auto; background: white; padding: 30px; border-radius: 10px; box-shadow: 0 4px 10px rgba(0,0,0,0.05);">
                        <h1 style="font-family: 'Malgun Gothic'; text-align: center; color: #333; margin-bottom: 20px;">📄 {final_title}</h1>
                        {combined_tables_body}
                    </div>
                </body>
                </html>
                """
                
                html_file_name = f"{final_title}.html"
                with open(target_dir / html_file_name, "w", encoding="utf-8") as f:
                    f.write(final_html_document)
                
                st.success(f"📂 병합된 통합 HTML 파일이 지정된 로컬 경로에 기록되었습니다!")
                st.info(f"**저장된 경로:** `{target_dir}`\n* **생성된 파일:** `{html_file_name}`")
                
            except Exception as e:
                st.error(f"🚨 로컬 컴퓨터 저장 중 에러가 발생했습니다: {str(e)}")