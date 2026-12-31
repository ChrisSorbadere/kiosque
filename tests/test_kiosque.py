"""Contrôles de Kiosque sur des flux simulés (aucun accès à Internet).
Usage : python3 tests/test_kiosque.py      Voir tests/README.md.
Captures d'écran et axe-core : dossier tests/_tmp (ignoré par git)."""
import shutil,sys,asyncio,random,string,json,time,re,os,threading,http.server,urllib.parse
from email.utils import formatdate
from playwright.async_api import async_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); TMP=os.path.join(ROOT,'tests','_tmp'); os.makedirs(TMP,exist_ok=True); os.chdir(ROOT)
CACHE=re.search(r"CACHE = '([^']+)'",open('sw.js').read())[1]
CHROME=next((c for c in map(shutil.which,('google-chrome','chromium','chromium-browser')) if c),None)
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(s,*a):pass
threading.Thread(target=http.server.ThreadingHTTPServer(('127.0.0.1',8124),H).serve_forever,daemon=True).start()
def mots(*g):   # titre unique et stable : trois mots inventés
    x=random.Random('-'.join(map(str,g))); return ' '.join(''.join(x.choices('bcdfglmnprstv',k=1)[0]+x.choices('aeiou',k=1)[0] for _ in range(4)) for _ in range(3))
rnd=lambda n:''.join(random.choices(string.ascii_letters,k=n)); now=time.time(); h=3600
R=[]
def ok(n,c,x=''): R.append(bool(c)); print('OK ' if c else 'KO ',n,x)
def item(t,src,age,li=True):
    d=''.join(f'<li><a href="https://news.google.com/rss/articles/{rnd(340)}">Voisin {j} {t}</a><font>J{j}</font></li>' for j in range(5)) if li else f'<a href="x">{t}</a><font>{src}</font><a>Ver más titulares</a>'
    d=d.replace('&','&amp;').replace('<','&lt;')
    return f'<item><title>{t} - {src}</title><link>https://news.google.com/rss/articles/{rnd(340)}</link><pubDate>{formatdate(now-age*h)}</pubDate><description>{d}</description><source url="https://www.t.fr">{src}</source></item>'
rss=lambda x:f'<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/"><channel><title>x</title>{x}</channel></rss>'
def gfeed(n):
    cc,th=n.split('-')
    if cc=='ES': return rss(item('Titular solo','elDiario.es',7,False)+''.join(item(mots('v',i),'Infobae',48+i) for i in range(30)))
    if th=='une': return rss(item('Grand sujet','Le Monde.fr',9)+item('Alerte cathédrale','Les Dernières Nouvelles d&apos;Alsace et de Lorraine réunies',1)+''.join(item(mots(cc,i),'Media',2+i*.3) for i in range(30))+item('Tempête Zoé : 40 départements en vigilance rouge','BFM',2)+item('Resultado ONCE: comprobar número premiado hoy','Telecinco',1))
    return rss(''.join(item(mots(cc,th,i),'Media',1+i) for i in range(40)))
def dfeed(n,k=15,first=None):
    s=''.join(f'<item><title>{t}</title><link>https://{n}.fr/z</link><description>R</description><pubDate>{formatdate(now-h)}</pubDate><media:content url="https://img.fr/z.jpg" type="image/jpeg"/></item>' for t in ([ 'La tempête Zoé place 40 départements en vigilance rouge'] if n=='liberation' else ['Vigilance rouge pour 40 départements avant la tempête Zoé'] if n in('franceinfo','francetvinfo') else ['Lista de premios de Lotería Nacional'] if n=='abc' else []))
    for i in range(k):
        t=first if (first and i==1) else f'{n} '+mots(n,i)
        s+=f'<item><title>{t}</title><link>https://{n}.fr/a{i}</link><description>Résumé</description><pubDate>{formatdate(now-(i+1)*h)}</pubDate><media:content url="https://img.fr/{i}.jpg" type="image/jpeg"/></item>'
    return rss(s)
BAD=rss('<item><title>PIEGE</title><link>javascript:alert(1)</link></item><item><title>SAIN</title><link>https://sain.fr/1</link></item>')
PNG=open('icons/icon-192.png','rb').read()
hits={}; lent=[0]
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(executable_path=CHROME,args=['--no-sandbox'])
    async def new(w,st,scheme='light',sw='block'):
      c=await b.new_context(viewport={'width':w,'height':780},color_scheme=scheme,service_workers=sw); pg=await c.new_page(); pg.errs=[]; pg.on('pageerror',lambda e:pg.errs.append(str(e)))
      async def data(r):
        u=r.request.url
        await r.fulfill(body=json.dumps({'updated':int(now*1000)}) if 'status' in u else gfeed(u.split('/')[-1][:-4]),content_type='text/xml')
      async def ext(r):
        u=r.request.url
        if 'workers.dev' not in u: return (await r.fulfill(body=PNG,content_type='image/png') if 'img.fr' in u else await r.abort())
        t=urllib.parse.unquote(u.split('url=',1)[1]); hits[t]=hits.get(t,0)+1
        cors={'Access-Control-Allow-Origin':'*'}
        if lent[0]: await asyncio.sleep(lent[0])
        if 'piege' in t: body=BAD
        elif 'bing' in t:
          if hits[t]==1: return await r.fulfill(status=503,body='x',headers=cors)
          body=dfeed('bing',6)
        elif 'lefigaro' in t: return await r.fulfill(status=403,body='x',headers=cors)
        elif 'france24' in t: await asyncio.sleep(5); body=dfeed('lent')
        elif 'lemonde' in t: body=dfeed('lemonde',15,'Grand sujet')
        else: body=dfeed(urllib.parse.urlparse(t).hostname.split('.')[-2])
        try: await r.fulfill(body=body,content_type='text/xml',headers=cors)
        except Exception: pass
      await pg.route('**/data/*',data); await pg.route(re.compile('^https:'),ext)
      await pg.goto('http://127.0.0.1:8124/index.html')
      if st: await pg.evaluate("s=>localStorage.setItem('kiosque.v1',JSON.stringify(s))",st); await pg.reload()
      return c,pg
    base={'countries':['FR','ES'],'themes':['une','WORLD','NATION'],'journals':[],'regInit':True,'regionals':[],'prio':{'le monde.fr':'p','infobae':'h'},'prioNames':{'le monde.fr':'Le Monde.fr'}}
    c,pg=await new(375,base); t0=time.time(); await pg.wait_for_selector('.card',timeout=15000); dt=time.time()-t0
    ok('premier affichage sans attendre le flux lent',dt<3,round(dt,1)); await pg.wait_for_timeout(6500)
    its=await pg.evaluate("Object.values(_items).map(a=>({t:a.title,s:a.source,l:a.link,c:a.country,d:a.date,rel:(a.related||[]).length,img:!!a.img}))")
    z=await pg.evaluate("Object.values(_items).filter(a=>/Zoé/.test(a.title)).map(a=>[a.source,(a.group||[]).map(b=>b.source).sort()])")
    ok('sujet regroupé, tête avec lien direct et photo',len(z)==1 and len(z[0][1])==2 and z[0][0]!='BFM',z)
    ok('loteries écartées',not [x for x in its if 'premi' in x['t']]); await pg.click('.grp'); ok('liste du sujet dépliée',await pg.locator('.glist:not([hidden]) .item').count()>=1); await pg.click('.grp')
    ok('ABC recule',await pg.evaluate("(()=>{const s=[...document.querySelectorAll('.card .nm')].map(e=>e.textContent);return s.indexOf('ABC')>s.indexOf('El Mundo')&&s.indexOf('ABC')>5})()"))
    g=[x for x in its if x['t']=='Grand sujet']
    ok('doublon Google/direct fusionné, lien direct + voisins',len(g)==1 and g[0]['l'].startswith('https://lemonde.fr') and g[0]['rel']>0 and g[0]['img'],g)
    ok('ES : articles directs frais, aucun > 36 h',not [x for x in its if now*1000-x['d']>36*h*1000] and len([x for x in its if x['c']=='ES'])>30,len([x for x in its if x['c']=='ES']))
    ok('priorité « le monde.fr » reprise pour Le Monde',await pg.evaluate("prioOf('Le Monde')==='p' && prioOf('Le Monde.fr')==='p'"))
    ok('erreur Figaro signalée',"Le Figaro" in await pg.inner_text('#feed .status >> nth=1'))
    sr=await pg.evaluate("[...document.querySelectorAll('.card')].filter(c=>c.innerText.includes('Titular solo')).map(c=>!!c.querySelector('.desc'))[0]")
    ok('résumé dupliqué ES supprimé',sr is False,sr)
    await pg.screenshot(path=f'{TMP}/n375.png')
    pin=await pg.evaluate("(()=>{const c=[...document.querySelectorAll('.card')].find(c=>c.innerText.includes('Alerte'));const p=c.querySelector('.pin').getBoundingClientRect(),s=c.querySelector('.src').getBoundingClientRect();c.scrollIntoView({block:'center'});return p.width>10&&p.right<=s.right+1&&p.right<375})()")
    ok('étoile visible avec nom long',pin); await pg.wait_for_timeout(100); await pg.screenshot(path=f'{TMP}/nstar.png')
    await pg.evaluate("setTab('NATION')"); await pg.wait_for_timeout(2500)
    es=await pg.evaluate("Object.values(_items).filter(a=>a.country==='ES').map(a=>[a.source,a.link,a.date])")
    ok('National ES : flux directs, sans ABC, rien de vieux',len(es)>20 and {x[0] for x in es}=={'El País','La Vanguardia','El Mundo','elDiario.es'} and min(x[2] for x in es)>now*1000-36*h*1000,len(es))
    sr=await pg.evaluate("[...new Set(Object.values(_items).filter(a=>a.country==='FR'&&a.journal).map(a=>a.source))].sort()"); ok('National FR : flux directs',sr==['Le Monde','franceinfo'],sr)
    for tb,n in(('WORLD',4),('BUSINESS',4)):
      await pg.evaluate("t=>{if(!S.themes.includes(t))S.themes.push(t);setTab(t)}",tb); await pg.wait_for_timeout(900)
      sr=await pg.evaluate("[...new Set(Object.values(_items).filter(a=>a.country==='ES'&&a.journal).map(a=>a.source))]"); ok(tb+' ES : 4 journaux',len(sr)==n,sr)
    await pg.evaluate("S.prio={};S.themes.push('TECHNOLOGY');setTab('TECHNOLOGY')"); await pg.wait_for_timeout(600)
    ok('complément à 8',await pg.evaluate("Object.values(_items).filter(a=>a.country==='ES').length")==8)
    # affichage immédiat puis pastille
    lent[0]=3; await pg.evaluate("setTab('une')"); await pg.wait_for_timeout(300); await pg.reload(); await pg.wait_for_timeout(700)
    ok('articles connus affichés tout de suite',await pg.locator('.card').count()>10 and 'Mise à jour' in await pg.inner_text('#feedStatus'))
    await pg.evaluate("cacheSet('gn.FR.une',{t:0,items:[]});for(const k in mem)mem[k]={t:0,cut:true,items:mem[k].items?.slice(0,3)};void renderFeed()"); await pg.wait_for_timeout(300); await pg.evaluate("scrollTo(0,600)"); await pg.wait_for_selector('#newPill:not([hidden])',timeout=15000)
    ok('lecture non dérangée, pastille proposée',await pg.evaluate("scrollY>400")); await pg.screenshot(path=f'{TMP}/pastille.png'); await pg.click('#newPill'); await pg.wait_for_timeout(200)
    ok('pastille : nouveautés affichées',await pg.evaluate("scrollY===0&&document.querySelector('#newPill').hidden&&document.querySelectorAll('.card').length>20")); lent[0]=0
    await pg.evaluate("S.themes.push('TECHNOLOGY');setTab('TECHNOLOGY')"); await pg.wait_for_timeout(700)
    # comparer
    await pg.click('.card [data-act=compare]'); await pg.wait_for_selector('.col .item',timeout=9000); await pg.wait_for_timeout(1500)
    ok('Bing : 2e essai après échec',await pg.evaluate("[...document.querySelectorAll('.col')].every(c=>c.querySelector('.item'))"))
    await pg.go_back(); await pg.wait_for_timeout(200)
    ok('recherches non stockées',not await pg.evaluate("Object.keys(localStorage).some(k=>/^kq\\.c\\.[so]\\./.test(k))"))
    # réglages
    await pg.click('#settingsBtn'); await pg.go_back(); await pg.wait_for_timeout(200)
    ok('réglages sans changement : fermeture directe',await pg.evaluate("!document.querySelector('#settings.open')"))
    await pg.click('#settingsBtn'); await pg.click('[data-sec=onglets]') if await pg.evaluate("document.querySelector('[data-sec=onglets]').getAttribute('aria-expanded')")=='false' else None; await pg.click('[data-pt=SPORTS]'); await pg.click('#settingsClose'); await pg.wait_for_timeout(300)
    ok('changements : avertissement',await pg.is_visible('#leaveBar')); await pg.screenshot(path=f'{TMP}/nleave.png')
    await pg.click('#leaveStay'); ok('continuer',await pg.evaluate("!!document.querySelector('#settings.open')"))
    await pg.go_back(); await pg.wait_for_timeout(200); await pg.click('#leaveDrop'); await pg.wait_for_timeout(300)
    ok('quitter sans enregistrer',await pg.evaluate("!document.querySelector('#settings.open') && !S.themes.includes('SPORTS')"))
    await pg.click('#settingsBtn'); await pg.click('[data-sec=onglets]') if await pg.evaluate("document.querySelector('[data-sec=onglets]').getAttribute('aria-expanded')")=='false' else None; await pg.click('[data-pt=SPORTS]'); await pg.click('#settingsClose'); await pg.wait_for_timeout(200); await pg.click('#leaveSave'); await pg.wait_for_timeout(300)
    ok('enregistrer',await pg.evaluate("!document.querySelector('#settings.open') && S.themes.includes('SPORTS')"))
    await pg.click('#settingsBtn'); await pg.evaluate("for(let i=0;i<3;i++)document.querySelector('[data-pt=HEALTH]').click()")
    n=await pg.evaluate("""()=>{let n=0;const o=FileReader.prototype.readAsText;FileReader.prototype.readAsText=function(){n++};const f=document.querySelector('#bkFile'),d=new DataTransfer();d.items.add(new File(['{}'],'a.json'));f.files=d.files;f.dispatchEvent(new Event('change',{bubbles:true}));FileReader.prototype.readAsText=o;return n}"""); ok('import lu une seule fois',n==1,n)
    await pg.click('#settingsClose'); await pg.wait_for_timeout(200); await pg.click('#leaveDrop'); await pg.wait_for_timeout(200)
    # regroupement sur de vrais titres : même sujet réuni, sujets voisins séparés
    T=['Cyberattaque : le site France Titres suspendu à la suite d’un vol de données','France Titres : la plateforme suspendue à la suite d’un nouveau piratage, une fuite de données','Cyberattaque du site de l’Assemblée nationale : des données de visiteurs compromises','Le fisc ferme le site des impôts jusqu’au 4 janvier par crainte d’une cyberattaque','Selon plusieurs médias, Donald Trump envisage de nouvelles frappes sur l’Iran','À Cuba, la crainte de nouvelles frappes américaines','Guerre en Ukraine : un enfant tué dans des frappes de drones russes à Kharkiv','Guerre en Ukraine : un enfant mort à Kharkiv après des frappes de drones']
    gr=await pg.evaluate("t=>groupTopics(t.map((title,i)=>({title,country:'FR',i}))).map(g=>g.map(a=>a.i))",T); ok('regroupement juste',gr==[[0,1],[2],[3],[4],[5],[6,7]],gr)
    # sécurité
    await pg.evaluate("S.journals=[{id:'p',name:'P',url:'https://piege.fr/rss',country:'FR',theme:'journaux'}];S.saved=[{id:'v',title:'vieux',link:'javascript:alert(1)',country:'FR',source:'x'}];setTab('journaux')"); await pg.wait_for_timeout(600)
    hr=await pg.evaluate("[...document.querySelectorAll('.card a.title')].map(a=>a.getAttribute('href'))"); ok('lien javascript: écarté',hr==['https://sain.fr/1'],hr)
    await pg.evaluate("setTab('saved')"); hr=await pg.evaluate("[...document.querySelectorAll('.card a.title')].map(a=>a.getAttribute('href'))"); ok('favori piégé neutralisé',hr==[''],hr)
    for q in [('Présidentielle 2027 : Marine Le Pen n’a toujours pas décroché d’emprunt bancaire','fr'),('Trump et l’UE : accord sur le Mercosur','fr'),('El PP y el PSOE pactan la reforma de la ley','es'),('Feijóo lors du cycle de consultations avec S.M. le Roi Felipe VI 29/12/26','fr'),('Supreme Court Rejects Trump Tariff Plan in Major Ruling','en'),('Fin du mandat d’Antonio Guterres à l’ONU','fr'),('Tempête Eric : 56 départements en vigilance orange','fr')]: print('   ',await pg.evaluate("a=>keywords(...a)",list(q)))
    # style A
    AXE=open(os.path.join(TMP,'node_modules/axe-core/axe.min.js')).read()
    async def axe(n):
      await pg.wait_for_timeout(250); await pg.evaluate(AXE); x=await pg.evaluate("axe.run({exclude:[['#toast']]},{runOnly:['wcag2a','wcag2aa']}).then(r=>r.violations.map(v=>v.id+' '+v.nodes.length+' '+v.nodes[0].html.slice(0,110)+' '+(v.nodes[0].any[0]?.message||'').slice(0,120)))"); ok('accessibilité '+n,not x,x)
      sm=await pg.evaluate("[...document.querySelectorAll('button,select,input')].filter(b=>{const r=b.getBoundingClientRect();return r.width&&(r.height<44||r.width<38)&&!b.matches('.trmini')}).map(b=>b.className+b.id+Math.round(b.offsetWidth)+'x'+Math.round(b.offsetHeight)).slice(0,4)"); ok('boutons ≥ 44 px '+n,not sm,sm)
      ov=await pg.evaluate("document.documentElement.scrollWidth>innerWidth"); ok('sans débordement '+n,not ov)
      await pg.screenshot(path=f'{TMP}/s-{n}.png')
    await pg.evaluate("S.saved=[];S.journals=[];S.prio={'le monde':'p'};setTab('une')"); await pg.wait_for_timeout(7000)
    ok('grande image en tête',await pg.evaluate("!!document.querySelector('.card .hero')")); ok('police chargée',await pg.evaluate("document.fonts.ready.then(()=>document.fonts.check('600 18px \"Source Serif\"'))"))
    await axe('une-clair'); await pg.click('#themeBtn'); ok('bouton sombre',await pg.evaluate("document.documentElement.dataset.theme==='dark'&&JSON.parse(localStorage.getItem('kiosque.v1')).theme==='dark'")); await axe('une-sombre')
    await pg.click('.card .save'); ok('marque-page',await pg.evaluate("S.saved.length===1&&document.querySelector('.card .save').getAttribute('aria-pressed')==='true'"))
    await pg.click('.card [data-act=srcmenu]'); await pg.click('.card >> nth=1 >> [data-act=others]'); await pg.wait_for_timeout(2500); await axe('menus-sombre')
    await pg.click('.card [data-act=compare]'); await pg.wait_for_timeout(2500); await axe('comparer-sombre'); await pg.click('#followBtn'); await pg.click('#compareClose'); await pg.evaluate("setTab('compare')"); await axe('suivis-sombre')
    await pg.click('#themeBtn'); await pg.click('#settingsBtn'); await pg.wait_for_timeout(100)
    for k in ['pays','onglets','journaux','region','prio','look','data']:
      if await pg.get_attribute(f'[data-sec={k}]','aria-expanded')=='false': await pg.click(f'[data-sec={k}]')
      await axe('reg-'+k)
    await pg.fill('#proxy','https://x.test'); await pg.click('[data-sec=look]'); ok('saisie gardée en changeant de section',await pg.input_value('#proxy')=='https://x.test')
    await pg.click('[data-th=dark]'); await pg.evaluate("document.querySelector('#proxy').value=''"); await pg.click('#saveBtn'); ok('thème sombre par les réglages',await pg.evaluate("document.documentElement.dataset.theme==='dark'"))
    await pg.reload(); await pg.wait_for_timeout(300); ok('thème gardé au rechargement',await pg.evaluate("document.documentElement.dataset.theme==='dark'"))
    ok('aucune erreur JS',not pg.errs,pg.errs); await c.close()
    # stockage : 3 pays x 9 thèmes + saturation
    th=['une','WORLD','NATION','BUSINESS','TECHNOLOGY','SCIENCE','HEALTH','SPORTS','ENTERTAINMENT']
    c,pg=await new(768,{**base,'countries':['FR','ES','GB'],'themes':th},'dark'); await pg.wait_for_selector('.card',timeout=15000); await pg.screenshot(path=f'{TMP}/n768.png')
    for t in th[1:]: await pg.evaluate("t=>setTab(t)",t); await pg.wait_for_timeout(300)
    n=await pg.evaluate("Object.entries(localStorage).reduce((n,[k,v])=>n+k.length+v.length,0)"); ok('stockage < 0,65 M car. (avant : 2,65 M)',n<650000,n)
    f=await pg.evaluate("""()=>{for(let s=200000;s>=1;s=s>>1)for(let i=0;i<99;i++){try{localStorage.setItem('autre'+s+'_'+i,'z'.repeat(s))}catch(e){break}}
      S.saved=[{id:'z',title:'f'.repeat(900),link:'https://a.fr'}];save();return [JSON.parse(localStorage.getItem('kiosque.v1')).saved.length,Object.keys(localStorage).filter(k=>k.startsWith('autre')).length>5]}""")
    ok('stockage saturé : favori conservé, autres applis intactes',f==[1,True],f); ok('pas de débordement 768',await pg.evaluate("document.documentElement.scrollWidth<=innerWidth")); ok('erreurs JS 768',not pg.errs,pg.errs); await c.close()
    # premier lancement + hors ligne
    c,pg=await new(375,None,sw='allow'); ok('bienvenue',await pg.is_visible('#next')); await pg.click('[data-pc=FR]'); await pg.click('#next'); await pg.click('#done'); await pg.wait_for_selector('.card',timeout=15000)
    await pg.evaluate("navigator.serviceWorker.ready"); await pg.wait_for_timeout(800); ok('cache '+CACHE,await pg.evaluate('c=>caches.keys().then(k=>k.includes(c))',CACHE))
    await pg.unroute_all(behavior='ignoreErrors'); await c.set_offline(True); await pg.reload(); await pg.wait_for_selector('.card',timeout=20000); ok('hors ligne : fil affiché',True); await c.close()
    await b.close()
  print(sum(R),'/',len(R))
asyncio.run(main())
sys.exit(0 if all(R) else 1)
