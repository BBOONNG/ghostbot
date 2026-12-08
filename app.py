import os, re, time, requests
from datetime import datetime, timezone, timedelta
from flask import Flask, jsonify, request, send_from_directory

app = Flask(__name__, static_folder='public')
TOKEN = os.getenv('DISCORD_TOKEN', '').strip()
CHANNEL_ID = os.getenv('GUIDE_CHANNEL_ID', '1577351701076385972').strip()
API = 'https://discord.com/api/v10'
KST = timezone(timedelta(hours=9))
CACHE_SECONDS = 60
_cache = {'at': 0, 'messages': []}
CATEGORIES = {
    '장비': ('장비','강화','무기','방어구'), '무공': ('무공','스킬'), '영물': ('영물',),
    '완호': ('완호','펫'), '던전': ('던전','보스'), '성장': ('성장','레벨','육성','사냥'),
    '과금': ('과금','패키지','현질'), '재화': ('재화','홍수정','금전','쿠폰'),
    '직업': ('직업','정파','사파','장도사','조자객','무사','자객','도사','역사','궁사','동료')
}
QUESTION_GROUPS = {
    '과금': ('무과금','무소과금','소과금','과금','현질','패키지','가성비','결제'),
    '직업': ('직업','직업추천','캐릭터추천','정파','사파','장도사','조자객','무사','자객','도사','역사','궁사'),
    '무공': ('무공','스킬','스킬트리','스킬세팅','빌드'), '장비': ('장비','무기','방어구','강화','슬롯'),
    '영물': ('영물','영기'), '완호': ('완호','펫'), '던전': ('던전','보스','수련던전'),
    '성장': ('성장','레벨','육성','사냥','초보','뉴비'), '재화': ('재화','홍수정','금전','쿠폰'),
    '동료': ('동료','동료세팅','동료소환'), '스탯': ('스탯','능력치','옵션')
}
URL_RE = re.compile(r'https?://[^\s<>\]\)]+', re.I)
GUIDE_POST_URL = re.compile(r'https://game\.naver\.com/lounge/GhostSoulAFK/board/detail/\d+/?')
STOP = {'어떤','뭐가','뭐','어떻게','좋아요','좋은','추천','해주세요','알려주세요','있나요','할까요','하는','해야','하나요','인데','저는','지금','관련','공략','정보','좀','제일','가장','싶어요'}

class UpstreamError(Exception): pass

def discord_headers():
    if not TOKEN: raise UpstreamError('서버 설정에 Discord 봇 토큰이 없습니다.')
    return {'Authorization': f'Bot {TOKEN}', 'User-Agent': 'GhostBot-Guide-Web/1.0'}

def fetch_messages():
    now = time.time()
    if now - _cache['at'] < CACHE_SECONDS and _cache['messages']:
        return _cache['messages']
    messages, before = [], None
    for _ in range(10):
        params = {'limit': 100}
        if before: params['before'] = before
        r = requests.get(f'{API}/channels/{CHANNEL_ID}/messages', headers=discord_headers(), params=params, timeout=20)
        if r.status_code == 401: raise UpstreamError('Discord 인증에 실패했습니다. 봇 토큰을 확인해 주세요.')
        if r.status_code == 403: raise UpstreamError('공략 채널을 읽을 권한이 없습니다. 봇 권한을 확인해 주세요.')
        if r.status_code != 200: raise UpstreamError(f'Discord API 응답 오류 ({r.status_code})')
        batch = r.json()
        if not batch: break
        messages.extend(batch)
        before = batch[-1]['id']
        if len(batch) < 100: break
    _cache.update(at=now, messages=messages[:1000])
    return _cache['messages']

def guide_card(m):
    if m.get('webhook_id') or not m.get('author', {}).get('bot'):
        return None
    return next(
        (embed for embed in m.get('embeds', [])
         if (embed.get('title') or '').strip()
         and embed.get('description') == '네이버 라운지 · 공략 & 팁'
         and GUIDE_POST_URL.fullmatch(embed.get('url') or '')),
        None,
    )

def content_of(m):
    card = guide_card(m)
    if card:
        title = ' '.join(card['title'].split())
        return title, title
    content = m.get('content') or ''
    desc = ' '.join(URL_RE.sub('', content).split()).strip(' -|:')
    files = [a.get('filename','') for a in m.get('attachments',[])]
    return desc, ' '.join([desc, *files]).strip()

def eligible(m):
    if m.get('webhook_id'): return False
    if m.get('author', {}).get('bot') and not guide_card(m): return False
    if m.get('type',0) not in (0,19): return False
    desc, text = content_of(m)
    if ('채팅 금지' in desc or '잡담 금지' in desc) and ('공유' in desc or '작성' in desc): return False
    if not m.get('attachments') and desc.casefold() in ('','라운지링크','라운지 링크','공식 라운지','공식 라운지 링크'): return False
    return bool(text)

def matches(m, category=None, query=None):
    _, text = content_of(m); text = text.casefold()
    if query: return all(w in text for w in query.casefold().split())
    if category == '기타 팁': return not any(k in text for vals in CATEGORIES.values() for k in vals)
    return not category or (category in CATEGORIES and any(k in text for k in CATEGORIES[category]))

def question_score(question, text):
    q = re.sub(r'\s+','',question.casefold()); t = re.sub(r'\s+','',text.casefold())
    score = sum(6 for vals in QUESTION_GROUPS.values() if any(w in q for w in vals) and any(w in t for w in vals))
    for word in set(re.findall(r'[가-힣a-z0-9]+', question.casefold())):
        word = re.sub(r'(이라면|에서는|으로는|에게|에서|으로|인데|이랑|하고|부터|까지|은|는|이|가|을|를|의|도|에|랑)$','',word)
        if len(word)>=2 and word not in STOP and word in t: score += 2
    return score

def serialize(m):
    desc, _ = content_of(m)
    tags = [c for c in CATEGORIES if matches(m,c)] or ['기타 팁']
    direct = next((u for u in URL_RE.findall(m.get('content') or '') if '/board/detail/' in u and len(u)<=300 and not any(c in u for c in '[]()')), None)
    card = guide_card(m)
    if card:
        direct = card['url']
    created = m.get('timestamp') or ''
    try: created = datetime.fromisoformat(created.replace('Z','+00:00')).astimezone(KST).strftime('%Y-%m-%d %H:%M')
    except Exception: pass
    attachments = [{'name':a.get('filename','첨부파일'), 'url':a.get('url')} for a in m.get('attachments',[]) if a.get('url')]
    return {'id':m.get('id'), 'title':(desc or '첨부 자료')[:180], 'excerpt':desc[:500], 'categories':tags,
            'date':created, 'discord_url':f"https://discord.com/channels/{m.get('guild_id')}/{CHANNEL_ID}/{m.get('id')}",
            'lounge_url':direct, 'attachments':attachments}

@app.get('/')
def index(): return send_from_directory('public','index.html')

@app.get('/api/search')
def search():
    category = request.args.get('category','').strip() or None
    query = request.args.get('q','').strip() or None
    question = request.args.get('question','').strip() or None
    if query and len(query)>80 or question and len(question)>200: return jsonify(error='검색어가 너무 깁니다.'),400
    try: messages = fetch_messages()
    except (UpstreamError, requests.RequestException) as e: return jsonify(error=str(e)),503
    eligible_msgs = [m for m in messages if eligible(m)]
    if question:
        ranked=[]
        for m in eligible_msgs:
            _, txt=content_of(m); score=question_score(question,txt)
            if score>0: ranked.append((score,m))
        ranked.sort(key=lambda x:x[0],reverse=True)
        results=[serialize(m) for _,m in ranked[:5]]
        mode='question'
    else:
        results=[]
        for m in eligible_msgs:
            if matches(m,category,query):
                results.append(serialize(m))
                if len(results)>=10: break
        mode='search'
    return jsonify(results=results, mode=mode, scanned=min(len(messages),1000), total=len(results), cached=time.time()-_cache['at']<CACHE_SECONDS)

@app.get('/health')
def health(): return jsonify(ok=True)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.getenv('PORT','10000')))
