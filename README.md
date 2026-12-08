# 귀혼키우기 공략 정보센터 웹사이트

기존 GhostBot의 공략정보센터 로직을 웹으로 옮긴 공개형 사이트입니다. 디스코드 공략 채널의 최근 메시지 최대 1,000개를 읽어 카테고리/키워드/질문 검색을 제공합니다.

## 보안
- Discord 봇 토큰은 `DISCORD_TOKEN` 환경변수로만 설정합니다.
- 토큰을 HTML/JS, Git 저장소, 공개 파일에 넣지 마세요.
- `.env`와 기존 GhostBot 폴더 전체를 웹사이트 프로젝트에 업로드하지 마세요.

## Render 배포
1. 이 폴더의 파일만 별도 GitHub 비공개 저장소(또는 공개 저장소)에 업로드합니다. 토큰은 절대 업로드하지 않습니다.
2. Render에서 New > Web Service로 저장소를 연결합니다.
3. Runtime: Python, Build Command: `pip install -r requirements.txt`, Start Command: `gunicorn app:app --workers 2 --threads 4 --timeout 60`.
4. Environment에 `DISCORD_TOKEN`을 추가하고 기존 `.env`의 `DISCORD_TOKEN` 값만 복사합니다. `GUIDE_CHANNEL_ID`는 `1577351701076385972`입니다.
5. Deploy 후 발급된 `https://...onrender.com` 주소를 카카오톡에 공유하면 됩니다.

## Discord 권한
봇은 공략 채널 `1577351701076385972`에 대해 View Channel 및 Read Message History 권한이 있어야 합니다. 봇 토큰은 기존 봇과 동일하게 비공개로 보관합니다.

## 로컬 실행
```bash
pip install -r requirements.txt
# Windows CMD: set DISCORD_TOKEN=봇토큰
python app.py
```
브라우저에서 `http://127.0.0.1:10000` 접속.
