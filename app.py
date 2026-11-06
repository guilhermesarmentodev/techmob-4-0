from flask import Flask, request, redirect, url_for, session, flash, render_template_string, Response
from pathlib import Path
from datetime import datetime, date
import sqlite3, hashlib, hmac, os, csv, io, functools, secrets, re, shutil

HERE=Path(__file__).resolve().parent
# Render free uses an ephemeral filesystem. Keep the demo DB in /tmp and
# restore the committed seed database whenever the instance starts fresh.
ON_RENDER=bool(os.environ.get('RENDER') or os.environ.get('RENDER_SERVICE_ID'))
DEFAULT_DB=Path('/tmp/techmob.db') if ON_RENDER else HERE/'techmob.db'
DB=Path(os.environ.get('TECHMOB_DB_PATH', DEFAULT_DB))
DB.parent.mkdir(parents=True, exist_ok=True)
if ON_RENDER and not DB.exists() and (HERE/'techmob.db').exists():
    shutil.copy2(HERE/'techmob.db', DB)
app=Flask(__name__)
app.secret_key=os.environ.get('TECHMOB_SECRET_KEY','techmob-local-demo-change-this-key')
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax')
CAUSES=['Falha mecânica','Falha elétrica','Ajuste de máquina','Troca de ferramenta','Falta de material','Manutenção preventiva','Outros']
STATUSES=['Operando','Parada','Manutenção','Desativada']
OCC_STATUSES=['Aberta','Em análise','Em andamento','Resolvida']
ROLES=['Administrador','Supervisor','Operador']

def db():
    c=sqlite3.connect(DB, timeout=20); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON'); return c

def hashpw(password):
    salt=secrets.token_bytes(16)
    digest=hashlib.pbkdf2_hmac('sha256',password.encode(),salt,260000).hex()
    return salt.hex()+'$'+digest

def checkpw(password, stored):
    try:
        salt_hex, digest=stored.split('$',1); salt=bytes.fromhex(salt_hex)
        test=hashlib.pbkdf2_hmac('sha256',password.encode(),salt,260000).hex()
        return hmac.compare_digest(test,digest)
    except Exception: return False

def query(sql, params=()):
    c=db(); rows=c.execute(sql,params).fetchall(); c.close(); return rows

def execute(sql, params=()):
    c=db()
    try:
        cur=c.execute(sql,params); c.commit(); return cur.lastrowid
    except Exception:
        c.rollback(); raise
    finally:
        c.close()

def login_required(fn):
    @functools.wraps(fn)
    def wrapper(*a,**kw):
        if not session.get('user'): return redirect(url_for('login'))
        return fn(*a,**kw)
    return wrapper

def roles_required(*roles):
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(*a,**kw):
            if not session.get('user'): return redirect(url_for('login'))
            if session['user']['role'] not in roles: flash('Você não tem permissão para acessar esta área.','error'); return redirect(url_for('dashboard'))
            return fn(*a,**kw)
        return wrapper
    return deco

BASE=r'''<!doctype html><html lang="pt-br"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{{ title }} · TechMob 4.0</title><link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@500;600;700;800&display=swap" rel="stylesheet"><style>
:root{--navy:#142b35;--navy2:#1d3b46;--green:#477d68;--green2:#e8f0eb;--ink:#24343a;--muted:#748187;--line:#e3e9e6;--bg:#f4f6f4;--white:#fff;--red:#b94d4d;--amber:#a8752e}*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font-family:'DM Sans',sans-serif;font-size:14px}.shell{display:flex;min-height:100vh}.side{width:246px;background:var(--navy);color:#dce7e3;padding:26px 16px;display:flex;flex-direction:column;flex-shrink:0}.brand{padding:0 12px 28px;border-bottom:1px solid #ffffff20}.brand-mark{display:flex;align-items:center;gap:10px;font:800 19px Manrope}.gear{background:#477d68;color:white;width:34px;height:34px;display:grid;place-items:center;border-radius:8px;font-size:19px}.brand small{display:block;color:#91aaa2;margin:8px 0 0 44px;font-size:10px;letter-spacing:1.4px;text-transform:uppercase}.nav-label{font-size:10px;color:#78918a;letter-spacing:1.4px;text-transform:uppercase;padding:25px 12px 9px}.nav a{display:flex;gap:12px;align-items:center;text-decoration:none;color:#b7c8c2;padding:11px 12px;border-radius:5px;margin:2px 0;font-weight:500}.nav a:hover,.nav a.active{background:#ffffff12;color:white}.nav .ico{width:18px;text-align:center;font-size:16px}.side-foot{margin-top:auto;border-top:1px solid #ffffff20;padding:17px 12px 0;color:#9bb0a9;font-size:12px}.userline{color:#fff;font-weight:600;margin-bottom:4px}.main{flex:1;min-width:0}.top{height:68px;background:white;border-bottom:1px solid var(--line);display:flex;align-items:center;justify-content:space-between;padding:0 34px}.crumb{color:var(--muted);font-size:12px}.topright{display:flex;align-items:center;gap:13px;color:var(--muted);font-size:12px}.avatar{width:31px;height:31px;background:var(--green2);color:var(--green);display:grid;place-items:center;border-radius:50%;font-weight:700}.content{padding:32px 36px;max-width:1500px;margin:auto}.pagehead{display:flex;align-items:flex-end;justify-content:space-between;margin-bottom:25px;gap:16px}.eyebrow{font-size:10px;letter-spacing:1.5px;text-transform:uppercase;color:var(--green);font-weight:700;margin-bottom:8px}h1{font:800 26px Manrope;margin:0;color:var(--navy)}.sub{color:var(--muted);margin-top:6px}.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;padding:10px 15px;border:1px solid var(--line);background:white;color:var(--ink);text-decoration:none;border-radius:4px;font:600 12px 'DM Sans';cursor:pointer}.btn.primary{background:var(--green);color:white;border-color:var(--green)}.btn.dark{background:var(--navy);color:white;border-color:var(--navy)}.btn:hover{filter:brightness(.96)}.grid{display:grid;gap:16px}.stats{grid-template-columns:repeat(4,minmax(0,1fr));margin-bottom:20px}.panel,.stat{background:white;border:1px solid var(--line);border-radius:5px}.stat{padding:19px 20px}.stat-top{display:flex;justify-content:space-between;color:var(--muted);font-size:12px}.stat-icon{color:var(--green);font-size:17px}.stat-value{font:800 27px Manrope;color:var(--navy);margin:13px 0 4px}.stat-note{color:#8b9698;font-size:11px}.cols{grid-template-columns:1.4fr 1fr}.panel{padding:20px;margin-bottom:18px}.panel-head{display:flex;justify-content:space-between;align-items:center;margin-bottom:17px}.panel h3{font:700 14px Manrope;color:var(--navy);margin:0}.panel-head a{font-size:11px;color:var(--green);text-decoration:none;font-weight:700}.tablewrap{overflow:auto}table{width:100%;border-collapse:collapse;white-space:nowrap}th{text-align:left;color:#87938f;font-size:10px;text-transform:uppercase;letter-spacing:.8px;font-weight:700;padding:11px 12px;border-bottom:1px solid var(--line)}td{padding:13px 12px;border-bottom:1px solid #eef1ef;font-size:12px}tr:last-child td{border-bottom:0}.code{font-weight:700;color:var(--navy);font-family:monospace}.muted{color:var(--muted)}.pill{display:inline-block;padding:5px 8px;border-radius:3px;font-size:10px;font-weight:700;background:#edf1ef;color:#64746d}.pill.green{background:#e7f1eb;color:#397456}.pill.red{background:#f8eaea;color:#a94b4b}.pill.amber{background:#f7f0e4;color:#9a6b2b}.pill.blue{background:#eaf0f4;color:#526f80}.barrow{display:grid;grid-template-columns:130px 1fr 35px;align-items:center;gap:10px;margin:14px 0;font-size:11px}.bar{height:8px;background:#edf1ef;border-radius:2px;overflow:hidden}.bar i{display:block;height:100%;background:var(--green)}.formgrid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:15px}.field{display:flex;flex-direction:column;gap:6px}.field.full{grid-column:1/-1}label{font-size:11px;color:#5e6d70;font-weight:700}input,select,textarea{font:13px 'DM Sans';padding:11px 12px;border:1px solid #dce4df;border-radius:4px;background:#fff;color:var(--ink);width:100%;outline:none}input:focus,select:focus,textarea:focus{border-color:var(--green);box-shadow:0 0 0 2px #477d6815}textarea{min-height:90px;resize:vertical}.actions{display:flex;gap:8px;margin-top:18px}.filters{display:flex;gap:10px;align-items:end;flex-wrap:wrap}.filters .field{min-width:150px;flex:1}.flash{padding:11px 14px;margin-bottom:16px;border-radius:4px;background:#e8f0eb;color:#376d54;font-size:12px}.flash.error{background:#f8eaea;color:#a94b4b}.empty{padding:30px;text-align:center;color:var(--muted)}.loginpage{min-height:100vh;display:grid;grid-template-columns:1.1fr .9fr;background:#f4f6f4}.loginvisual{background:var(--navy);color:white;padding:8vw;display:flex;flex-direction:column;justify-content:center;position:relative;overflow:hidden}.loginvisual:after{content:'TM';position:absolute;right:-30px;bottom:-100px;font:800 340px Manrope;color:#ffffff08}.loginvisual h1{font-size:42px;color:white;max-width:490px;line-height:1.15}.loginvisual p{color:#a8bcb4;max-width:390px;line-height:1.7}.loginform{display:flex;align-items:center;justify-content:center;padding:30px}.loginbox{width:100%;max-width:370px}.loginbox h2{font:800 24px Manrope;color:var(--navy);margin:0 0 7px}.loginbox .field{margin-top:17px}.loginbox .btn{width:100%;margin-top:22px;padding:13px}.loginbrand{font:800 17px Manrope;color:var(--navy);margin-bottom:45px}.mobilebrand{display:none}
@media(max-width:900px){.side{width:205px}.content{padding:25px 20px}.top{padding:0 20px}.stats{grid-template-columns:repeat(2,1fr)}.cols{grid-template-columns:1fr}}@media(max-width:620px){.shell{display:block}.side{width:100%;padding:12px 14px}.brand{padding:0 5px 10px;border:0}.brand small,.nav-label,.side-foot{display:none}.nav{display:flex;overflow:auto;gap:3px}.nav a{white-space:nowrap;padding:9px;font-size:11px}.nav .ico{display:none}.top{height:52px}.content{padding:20px 13px}.pagehead{align-items:flex-start;flex-direction:column}.stats{gap:9px}.stat{padding:14px}.stat-value{font-size:22px}.formgrid{grid-template-columns:1fr}.field.full{grid-column:auto}.loginpage{display:block}.loginvisual{display:none}.loginform{min-height:100vh}.loginbrand{margin-bottom:35px}}
</style></head><body>{% if user %}<div class="shell"><aside class="side"><div class="brand"><div class="brand-mark"><span class="gear">⚙</span> TechMob 4.0</div><small>gestão operacional</small></div><div class="nav-label">Workspace</div><nav class="nav"><a class="{{'active' if active=='dashboard' else ''}}" href="{{url_for('dashboard')}}"><span class="ico">▦</span> Visão geral</a><a class="{{'active' if active=='machines' else ''}}" href="{{url_for('machines')}}"><span class="ico">▤</span> Máquinas</a><a class="{{'active' if active=='stops' else ''}}" href="{{url_for('stops')}}"><span class="ico">◷</span> Paradas</a><a class="{{'active' if active=='occurrences' else ''}}" href="{{url_for('occurrences')}}"><span class="ico">⚑</span> Ocorrências</a><a class="{{'active' if active=='reports' else ''}}" href="{{url_for('reports')}}"><span class="ico">▥</span> Relatórios</a>{% if user.role=='Administrador' %}<a class="{{'active' if active=='users' else ''}}" href="{{url_for('users')}}"><span class="ico">♙</span> Usuários</a>{% endif %}</nav><div class="side-foot"><div class="userline">{{user.name}}</div>{{user.role}}<div style="margin-top:15px"><a href="{{url_for('logout')}}" style="color:#a9bcb5;text-decoration:none">↪ Sair do sistema</a></div></div></aside><main class="main"><header class="top"><div class="crumb">TechMob <span style="color:#bdc7c2">/</span> {{title}}</div><div class="topright"><span>{{now}}</span><span class="avatar">{{user.name[:1]|upper}}</span></div></header><section class="content">{% with messages=get_flashed_messages(with_categories=true) %}{% for category,message in messages %}<div class="flash {{'error' if category=='error' else ''}}">{{message}}</div>{% endfor %}{% endwith %}{{body|safe}}</section></main></div>{% else %}{{body|safe}}{% endif %}<script>document.querySelectorAll('[data-confirm]').forEach(x=>x.addEventListener('click',e=>{if(!confirm(x.dataset.confirm))e.preventDefault()}));</script></body></html>'''

def page(title, active, body, **ctx):
    user=session.get('user'); return render_template_string(BASE,title=title,active=active,user=user,now=datetime.now().strftime('%d/%m/%Y %H:%M'),body=render_template_string(body,user=user,**ctx))

@app.route('/login',methods=['GET','POST'])
def login():
    if session.get('user'): return redirect(url_for('dashboard'))
    if request.method=='POST':
        username=request.form.get('username','').strip(); password=request.form.get('password','')
        rows=query('SELECT * FROM users WHERE username=? AND active=1',(username,))
        if rows and checkpw(password,rows[0]['password_hash']):
            r=rows[0]; session.clear(); session['user']={'id':r['id'],'username':r['username'],'name':r['full_name'],'role':r['role']}; return redirect(url_for('dashboard'))
        flash('Usuário ou senha inválidos.','error')
    body='''<div class="loginpage"><div class="loginvisual"><div class="brand-mark" style="margin-bottom:55px"><span class="gear">⚙</span> TechMob 4.0</div><div class="eyebrow" style="color:#8db5a0">INTELIGÊNCIA OPERACIONAL</div><h1>Controle de produção com clareza e precisão.</h1><p>Centralize paradas, acompanhe ocorrências e transforme registros operacionais em informação para decidir melhor.</p></div><div class="loginform"><div class="loginbox"><div class="loginbrand">TECHMOB <span style="color:#477d68">4.0</span></div><h2>Acessar plataforma</h2><p class="sub">Entre com suas credenciais de acesso.</p><form method="post"><div class="field"><label>USUÁRIO</label><input name="username" required placeholder="Seu usuário" autofocus></div><div class="field"><label>SENHA</label><input name="password" type="password" required placeholder="Sua senha"></div><button class="btn primary" type="submit">Entrar no sistema →</button></form><p class="muted" style="font-size:11px;margin-top:25px">Ambiente demonstrativo · TechMob 4.0</p></div></div></div>'''
    return page('Acesso','',body)

@app.route('/logout')
def logout(): session.clear(); return redirect(url_for('login'))

@app.route('/')
@login_required
def dashboard():
    stats=query("SELECT (SELECT COUNT(*) FROM machines WHERE active=1) machines,(SELECT COUNT(*) FROM machines WHERE active=1 AND status='Parada') stopped,(SELECT COUNT(*) FROM stops WHERE status='Em andamento') active_stops,(SELECT COUNT(*) FROM occurrences WHERE status!='Resolvida') open_occ,(SELECT COALESCE(SUM(duration_minutes),0) FROM stops WHERE start_at>=date('now','-30 day')) downtime") [0]
    recent=query('''SELECT s.*,m.code,m.name machine FROM stops s JOIN machines m ON m.id=s.machine_id ORDER BY s.start_at DESC LIMIT 7''')
    causes=query('''SELECT cause,COUNT(*) total FROM stops GROUP BY cause ORDER BY total DESC LIMIT 5''')
    maxc=max([x['total'] for x in causes],default=1)
    body='''<div class="pagehead"><div><div class="eyebrow">PAINEL OPERACIONAL</div><h1>Visão geral</h1><div class="sub">Acompanhe o desempenho e a situação da operação.</div></div><a class="btn primary" href="{{url_for('new_stop')}}">＋ Registrar parada</a></div><div class="grid stats"><div class="stat"><div class="stat-top">Máquinas ativas <span class="stat-icon">▤</span></div><div class="stat-value">{{s.machines}}</div><div class="stat-note">Equipamentos cadastrados</div></div><div class="stat"><div class="stat-top">Máquinas paradas <span class="stat-icon">◷</span></div><div class="stat-value">{{s.stopped}}</div><div class="stat-note">Com status de parada</div></div><div class="stat"><div class="stat-top">Paradas em aberto <span class="stat-icon">⌁</span></div><div class="stat-value">{{s.active_stops}}</div><div class="stat-note">Aguardando encerramento</div></div><div class="stat"><div class="stat-top">Ocorrências pendentes <span class="stat-icon">⚑</span></div><div class="stat-value">{{s.open_occ}}</div><div class="stat-note">Não resolvidas</div></div></div><div class="grid cols"><div class="panel"><div class="panel-head"><h3>Últimas paradas registradas</h3><a href="{{url_for('stops')}}">Ver todas →</a></div><div class="tablewrap"><table><thead><tr><th>Equipamento</th><th>Motivo</th><th>Início</th><th>Status</th></tr></thead><tbody>{% for r in recent %}<tr><td><span class="code">{{r.code}}</span><br><span class="muted">{{r.machine}}</span></td><td>{{r.cause}}</td><td>{{r.start_at[8:10]}}/{{r.start_at[5:7]}}/{{r.start_at[:4]}} {{r.start_at[11:16]}}</td><td><span class="pill {{'red' if r.status=='Em andamento' else 'green'}}">{{r.status}}</span></td></tr>{% else %}<tr><td colspan="4" class="empty">Nenhuma parada registrada.</td></tr>{% endfor %}</tbody></table></div></div><div class="panel"><div class="panel-head"><h3>Principais causas registradas</h3><a href="{{url_for('reports')}}">Analisar →</a></div>{% for c in causes %}<div class="barrow"><span>{{c.cause}}</span><div class="bar"><i style="width:{{(c.total/maxc*100)|round}}%"></i></div><b>{{c.total}}</b></div>{% else %}<div class="empty">Sem dados para exibir.</div>{% endfor %}<div style="border-top:1px solid var(--line);margin-top:22px;padding-top:17px"><div class="muted" style="font-size:11px">TEMPO TOTAL DE PARADA · ÚLTIMOS 30 DIAS</div><div class="stat-value" style="font-size:23px">{{(s.downtime/60)|round(1)}} h</div></div></div></div>'''
    return page('Visão geral','dashboard',body,s=stats,recent=recent,causes=causes,maxc=maxc)

@app.route('/machines',methods=['GET','POST'])
@login_required
def machines():
    if request.method=='POST':
        if session['user']['role'] not in ('Administrador','Supervisor'): flash('Sem permissão.','error')
        else:
            f=request.form; execute('INSERT INTO machines(code,name,machine_type,sector,manufacturer,model,status,notes) VALUES(?,?,?,?,?,?,?,?)',(f['code'].strip().upper(),f['name'].strip(),f['machine_type'],f['sector'].strip(),f.get('manufacturer',''),f.get('model',''),f['status'],f.get('notes',''))); flash('Máquina cadastrada com sucesso.')
        return redirect(url_for('machines'))
    search=request.args.get('q','').strip(); status=request.args.get('status','')
    sql='SELECT * FROM machines WHERE active=1'; args=[]
    if search: sql+=' AND (code LIKE ? OR name LIKE ? OR sector LIKE ?)'; args += [f'%{search}%']*3
    if status: sql+=' AND status=?'; args.append(status)
    rows=query(sql+' ORDER BY code',args)
    body='''<div class="pagehead"><div><div class="eyebrow">ATIVOS INDUSTRIAIS</div><h1>Máquinas</h1><div class="sub">Cadastro e acompanhamento dos equipamentos.</div></div>{% if can_edit %}<a href="#novo" class="btn primary">＋ Nova máquina</a>{% endif %}</div><div class="panel"><form class="filters"><div class="field"><label>BUSCAR EQUIPAMENTO</label><input name="q" value="{{search}}" placeholder="Código, nome ou setor"></div><div class="field"><label>STATUS</label><select name="status"><option value="">Todos</option>{% for x in statuses %}<option {{'selected' if status==x else ''}}>{{x}}</option>{% endfor %}</select></div><button class="btn dark">Filtrar</button><a class="btn" href="{{url_for('machines')}}">Limpar</a></form></div><div class="panel"><div class="panel-head"><h3>Equipamentos cadastrados</h3><span class="muted">{{rows|length}} resultado(s)</span></div><div class="tablewrap"><table><thead><tr><th>Código</th><th>Equipamento</th><th>Tipo</th><th>Setor</th><th>Fabricante / Modelo</th><th>Status</th>{% if can_edit %}<th>Ação</th>{% endif %}</tr></thead><tbody>{% for m in rows %}<tr><td class="code">{{m.code}}</td><td>{{m.name}}</td><td>{{m.machine_type}}</td><td>{{m.sector}}</td><td>{{m.manufacturer or '—'}} {{m.model or ''}}</td><td><span class="pill {{'green' if m.status=='Operando' else 'red' if m.status=='Parada' else 'amber' if m.status=='Manutenção' else ''}}">{{m.status}}</span></td>{% if can_edit %}<td><form method="post" action="{{url_for('machine_status',mid=m.id)}}"><select name="status" onchange="this.form.submit()" style="width:130px;padding:6px">{% for x in statuses %}<option {{'selected' if m.status==x else ''}}>{{x}}</option>{% endfor %}</select></form></td>{% endif %}</tr>{% else %}<tr><td colspan="7" class="empty">Nenhuma máquina encontrada.</td></tr>{% endfor %}</tbody></table></div></div>{% if can_edit %}<div class="panel" id="novo"><div class="panel-head"><h3>Cadastrar equipamento</h3></div><form method="post"><div class="formgrid"><div class="field"><label>CÓDIGO</label><input name="code" placeholder="USI-081" required></div><div class="field"><label>NOME</label><input name="name" required placeholder="Torno CNC 01"></div><div class="field"><label>TIPO</label><select name="machine_type">{% for x in types %}<option>{{x}}</option>{% endfor %}</select></div><div class="field"><label>SETOR</label><input name="sector" required placeholder="Usinagem A"></div><div class="field"><label>FABRICANTE</label><input name="manufacturer"></div><div class="field"><label>MODELO</label><input name="model"></div><div class="field"><label>STATUS</label><select name="status">{% for x in statuses %}<option>{{x}}</option>{% endfor %}</select></div><div class="field"><label>OBSERVAÇÕES</label><input name="notes"></div></div><div class="actions"><button class="btn primary">Salvar máquina</button></div></form></div>{% endif %}'''
    return page('Máquinas','machines',body,rows=rows,search=search,status=status,statuses=STATUSES,types=['Torno CNC','Fresadora CNC','Centro de usinagem','Retificadora','Furadeira de coluna','Serra industrial','Prensa hidráulica','Torno convencional'],can_edit=session['user']['role'] in ('Administrador','Supervisor'))

@app.post('/machines/<int:mid>/status')
@roles_required('Administrador','Supervisor')
def machine_status(mid):
    status=request.form.get('status');
    if status in STATUSES: execute('UPDATE machines SET status=? WHERE id=?',(status,mid)); flash('Status da máquina atualizado.')
    return redirect(url_for('machines'))

@app.route('/stops')
@login_required
def stops():
    status=request.args.get('status',''); rows=query('''SELECT s.*,m.code,m.name machine,u.full_name reporter FROM stops s JOIN machines m ON m.id=s.machine_id LEFT JOIN users u ON u.id=s.reported_by WHERE (?='' OR s.status=?) ORDER BY s.start_at DESC LIMIT 250''',(status,status))
    body='''<div class="pagehead"><div><div class="eyebrow">REGISTRO OPERACIONAL</div><h1>Paradas de máquina</h1><div class="sub">Registre interrupções e acompanhe o tempo improdutivo.</div></div><a class="btn primary" href="{{url_for('new_stop')}}">＋ Registrar parada</a></div><div class="panel"><form class="filters"><div class="field"><label>SITUAÇÃO</label><select name="status"><option value="">Todas</option><option {{'selected' if status=='Em andamento' else ''}}>Em andamento</option><option {{'selected' if status=='Encerrada' else ''}}>Encerrada</option></select></div><button class="btn dark">Filtrar</button><a class="btn" href="{{url_for('stops')}}">Limpar</a></form></div><div class="panel"><div class="tablewrap"><table><thead><tr><th>Equipamento</th><th>Início</th><th>Fim</th><th>Causa</th><th>Duração</th><th>Status / ação</th></tr></thead><tbody>{% for r in rows %}<tr><td><span class="code">{{r.code}}</span><br>{{r.machine}}</td><td>{{r.start_at[8:10]}}/{{r.start_at[5:7]}}/{{r.start_at[:4]}} {{r.start_at[11:16]}}</td><td>{% if r.end_at %}{{r.end_at[8:10]}}/{{r.end_at[5:7]}}/{{r.end_at[:4]}} {{r.end_at[11:16]}}{% else %}—{% endif %}</td><td>{{r.cause}}</td><td>{{'%.0f min'|format(r.duration_minutes) if r.duration_minutes is not none else 'Em curso'}}</td><td>{% if r.status=='Em andamento' %}<form method="post" action="{{url_for('close_stop',sid=r.id)}}"><button class="btn primary" style="padding:7px 9px">Encerrar</button></form>{% else %}<span class="pill green">Encerrada</span>{% endif %}</td></tr>{% else %}<tr><td colspan="6" class="empty">Nenhuma parada encontrada.</td></tr>{% endfor %}</tbody></table></div></div>'''
    return page('Paradas','stops',body,rows=rows,status=status)

@app.route('/stops/new',methods=['GET','POST'])
@login_required
def new_stop():
    machines_list=query("SELECT id,code,name FROM machines WHERE active=1 ORDER BY code")
    if request.method=='POST':
        f=request.form; start=f['start_at'].replace('T',' '); execute('INSERT INTO stops(machine_id,start_at,cause,description,reported_by,status) VALUES(?,?,?,?,?,?)',(int(f['machine_id']),start,f['cause'],f['description'].strip(),session['user']['id'],'Em andamento')); execute("UPDATE machines SET status='Parada' WHERE id=?",(int(f['machine_id']),)); flash('Parada registrada.'); return redirect(url_for('stops'))
    body='''<div class="pagehead"><div><div class="eyebrow">NOVO REGISTRO</div><h1>Registrar parada</h1><div class="sub">Informe os dados da interrupção operacional.</div></div><a class="btn" href="{{url_for('stops')}}">← Voltar</a></div><div class="panel"><form method="post"><div class="formgrid"><div class="field"><label>MÁQUINA</label><select name="machine_id" required>{% for m in machines %}<option value="{{m.id}}">{{m.code}} · {{m.name}}</option>{% endfor %}</select></div><div class="field"><label>DATA E HORA DE INÍCIO</label><input type="datetime-local" name="start_at" value="{{now}}" required></div><div class="field"><label>CAUSA DA PARADA</label><select name="cause">{% for x in causes %}<option>{{x}}</option>{% endfor %}</select></div><div class="field full"><label>DESCRIÇÃO / OBSERVAÇÕES</label><textarea name="description" required placeholder="Descreva o que aconteceu..."></textarea></div></div><div class="actions"><button class="btn primary">Salvar registro</button><a class="btn" href="{{url_for('stops')}}">Cancelar</a></div></form></div>'''
    return page('Registrar parada','stops',body,machines=machines_list,causes=CAUSES,now=datetime.now().strftime('%Y-%m-%dT%H:%M'))

@app.post('/stops/<int:sid>/close')
@login_required
def close_stop(sid):
    rows=query('SELECT * FROM stops WHERE id=? AND status=?',(sid,'Em andamento'))
    if rows:
        start=datetime.fromisoformat(rows[0]['start_at']); end=datetime.now(); mins=round((end-start).total_seconds()/60,1)
        execute("UPDATE stops SET end_at=?,duration_minutes=?,status='Encerrada' WHERE id=?",(end.isoformat(timespec='minutes'),mins,sid))
        execute("UPDATE machines SET status='Operando' WHERE id=?",(rows[0]['machine_id'],)); flash('Parada encerrada e duração calculada automaticamente.')
    return redirect(url_for('stops'))

@app.route('/occurrences',methods=['GET','POST'])
@login_required
def occurrences():
    if request.method=='POST':
        f=request.form; now=datetime.now().isoformat(timespec='minutes'); execute('INSERT INTO occurrences(machine_id,title,description,priority,status,opened_at,updated_at,assigned_to,created_by) VALUES(?,?,?,?,?,?,?,?,?)',(int(f['machine_id']) if f.get('machine_id') else None,f['title'].strip(),f.get('description','').strip(),f['priority'],'Aberta',now,now,f.get('assigned_to','').strip(),session['user']['id'])); flash('Ocorrência registrada.'); return redirect(url_for('occurrences'))
    status=request.args.get('status',''); rows=query('''SELECT o.*,m.code FROM occurrences o LEFT JOIN machines m ON m.id=o.machine_id WHERE (?='' OR o.status=?) ORDER BY CASE o.priority WHEN 'Crítica' THEN 1 WHEN 'Alta' THEN 2 WHEN 'Média' THEN 3 ELSE 4 END,o.opened_at DESC''',(status,status)); machines_list=query('SELECT id,code,name FROM machines WHERE active=1 ORDER BY code')
    body='''<div class="pagehead"><div><div class="eyebrow">ACOMPANHAMENTO</div><h1>Ocorrências</h1><div class="sub">Acompanhe problemas e ações até a resolução.</div></div><a href="#nova" class="btn primary">＋ Nova ocorrência</a></div><div class="panel"><form class="filters"><div class="field"><label>STATUS</label><select name="status"><option value="">Todos</option>{% for x in statuses %}<option {{'selected' if status==x else ''}}>{{x}}</option>{% endfor %}</select></div><button class="btn dark">Filtrar</button><a class="btn" href="{{url_for('occurrences')}}">Limpar</a></form></div><div class="panel"><div class="tablewrap"><table><thead><tr><th>Ocorrência</th><th>Máquina</th><th>Prioridade</th><th>Abertura</th><th>Status</th><th>Atualizar</th></tr></thead><tbody>{% for o in rows %}<tr><td><b>{{o.title}}</b><br><span class="muted">{{o.description or ''}}</span></td><td>{{o.code or 'Geral'}}</td><td><span class="pill {{'red' if o.priority in ('Alta','Crítica') else 'amber' if o.priority=='Média' else ''}}">{{o.priority}}</span></td><td>{{o.opened_at[8:10]}}/{{o.opened_at[5:7]}}/{{o.opened_at[:4]}}</td><td><span class="pill {{'green' if o.status=='Resolvida' else 'blue'}}">{{o.status}}</span></td><td><form method="post" action="{{url_for('update_occurrence',oid=o.id)}}" style="display:flex;gap:5px"><select name="status" style="width:125px;padding:6px">{% for x in statuses %}<option {{'selected' if o.status==x else ''}}>{{x}}</option>{% endfor %}</select><button class="btn" style="padding:6px">OK</button></form></td></tr>{% else %}<tr><td colspan="6" class="empty">Nenhuma ocorrência encontrada.</td></tr>{% endfor %}</tbody></table></div></div><div class="panel" id="nova"><div class="panel-head"><h3>Registrar ocorrência</h3></div><form method="post"><div class="formgrid"><div class="field"><label>TÍTULO</label><input name="title" required placeholder="Ex.: Vibração anormal no eixo"></div><div class="field"><label>MÁQUINA</label><select name="machine_id"><option value="">Ocorrência geral</option>{% for m in machines %}<option value="{{m.id}}">{{m.code}} · {{m.name}}</option>{% endfor %}</select></div><div class="field"><label>PRIORIDADE</label><select name="priority"><option>Baixa</option><option selected>Média</option><option>Alta</option><option>Crítica</option></select></div><div class="field"><label>RESPONSÁVEL</label><input name="assigned_to" placeholder="Equipe de manutenção"></div><div class="field full"><label>DESCRIÇÃO</label><textarea name="description"></textarea></div></div><div class="actions"><button class="btn primary">Salvar ocorrência</button></div></form></div>'''
    return page('Ocorrências','occurrences',body,rows=rows,status=status,statuses=OCC_STATUSES,machines=machines_list)

@app.post('/occurrences/<int:oid>/status')
@login_required
def update_occurrence(oid):
    status=request.form.get('status')
    if status in OCC_STATUSES: execute('UPDATE occurrences SET status=?,updated_at=? WHERE id=?',(status,datetime.now().isoformat(timespec='minutes'),oid)); flash('Status da ocorrência atualizado.')
    return redirect(url_for('occurrences'))

@app.route('/reports')
@login_required
def reports():
    start=request.args.get('start',''); end=request.args.get('end',''); cause=request.args.get('cause',''); status=request.args.get('status','')
    sql='''SELECT s.*,m.code,m.name machine FROM stops s JOIN machines m ON m.id=s.machine_id WHERE 1=1'''; args=[]
    if start: sql+=' AND date(s.start_at)>=date(?)'; args.append(start)
    if end: sql+=' AND date(s.start_at)<=date(?)'; args.append(end)
    if cause: sql+=' AND s.cause=?'; args.append(cause)
    if status: sql+=' AND s.status=?'; args.append(status)
    sql+=' ORDER BY s.start_at DESC'; rows=query(sql,args); total=sum((r['duration_minutes'] or 0) for r in rows)
    body='''<div class="pagehead"><div><div class="eyebrow">ANÁLISE DE DESEMPENHO</div><h1>Relatórios</h1><div class="sub">Filtre os registros e exporte os dados para análise.</div></div><a class="btn primary" href="{{url_for('export_report',start=start,end=end,cause=cause,status=status)}}">↓ Exportar CSV</a></div><div class="panel"><form class="filters"><div class="field"><label>DATA INICIAL</label><input type="date" name="start" value="{{start}}"></div><div class="field"><label>DATA FINAL</label><input type="date" name="end" value="{{end}}"></div><div class="field"><label>CAUSA</label><select name="cause"><option value="">Todas</option>{% for x in causes %}<option {{'selected' if cause==x else ''}}>{{x}}</option>{% endfor %}</select></div><div class="field"><label>STATUS</label><select name="status"><option value="">Todos</option><option {{'selected' if status=='Em andamento' else ''}}>Em andamento</option><option {{'selected' if status=='Encerrada' else ''}}>Encerrada</option></select></div><button class="btn dark">Aplicar filtros</button><a class="btn" href="{{url_for('reports')}}">Limpar</a></form></div><div class="grid stats"><div class="stat"><div class="stat-top">Registros encontrados</div><div class="stat-value">{{rows|length}}</div><div class="stat-note">Paradas no período</div></div><div class="stat"><div class="stat-top">Tempo acumulado</div><div class="stat-value">{{(total/60)|round(1)}} h</div><div class="stat-note">Somente paradas encerradas</div></div><div class="stat"><div class="stat-top">Tempo médio</div><div class="stat-value">{{(total/rows|length)|round(1) if rows|length else 0}} min</div><div class="stat-note">Por registro listado</div></div><div class="stat"><div class="stat-top">Paradas em aberto</div><div class="stat-value">{{rows|selectattr('status','equalto','Em andamento')|list|length}}</div><div class="stat-note">Aguardando encerramento</div></div></div><div class="panel"><div class="panel-head"><h3>Detalhamento das paradas</h3><span class="muted">{{rows|length}} registro(s)</span></div><div class="tablewrap"><table><thead><tr><th>Data</th><th>Máquina</th><th>Causa</th><th>Duração</th><th>Status</th></tr></thead><tbody>{% for r in rows %}<tr><td>{{r.start_at[8:10]}}/{{r.start_at[5:7]}}/{{r.start_at[:4]}}</td><td><span class="code">{{r.code}}</span> · {{r.machine}}</td><td>{{r.cause}}</td><td>{{'%.1f min'|format(r.duration_minutes) if r.duration_minutes is not none else 'Em curso'}}</td><td><span class="pill {{'red' if r.status=='Em andamento' else 'green'}}">{{r.status}}</span></td></tr>{% else %}<tr><td colspan="5" class="empty">Nenhum registro para os filtros selecionados.</td></tr>{% endfor %}</tbody></table></div></div>'''
    return page('Relatórios','reports',body,rows=rows,total=total,start=start,end=end,cause=cause,status=status,causes=CAUSES)

@app.route('/reports/export')
@login_required
def export_report():
    params={k:request.args.get(k,'') for k in ('start','end','cause','status')}; sql='''SELECT s.id,m.code,m.name,s.start_at,s.end_at,s.cause,s.description,s.duration_minutes,s.status FROM stops s JOIN machines m ON m.id=s.machine_id WHERE 1=1'''; args=[]
    for key,expr in [('start','date(s.start_at)>=date(?)'),('end','date(s.start_at)<=date(?)'),('cause','s.cause=?'),('status','s.status=?')]:
        if params[key]: sql+=' AND '+expr; args.append(params[key])
    rows=query(sql+' ORDER BY s.start_at DESC',args); out=io.StringIO(); w=csv.writer(out,delimiter=';'); w.writerow(['ID','Código','Máquina','Início','Fim','Causa','Descrição','Duração (min)','Status'])
    for r in rows: w.writerow(list(r))
    return Response('\ufeff'+out.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename=techmob_relatorio.csv'})

@app.route('/users',methods=['GET'])
@roles_required('Administrador')
def users():
    rows=query('SELECT id,username,full_name,role,active,created_at FROM users ORDER BY role,username')
    body='''<div class="pagehead"><div><div class="eyebrow">CONTROLE DE ACESSO</div><h1>Usuários</h1><div class="sub">Cadastre, consulte e remova contas de acesso.</div></div></div>
    <div class="panel"><div class="panel-head"><h3>Cadastrar novo usuário</h3></div><form method="post" action="{{url_for('create_user')}}"><div class="formgrid"><div class="field"><label>NOME COMPLETO</label><input name="full_name" required maxlength="100" placeholder="Nome do colaborador"></div><div class="field"><label>NOME DE USUÁRIO</label><input name="username" required minlength="3" maxlength="40" pattern="[A-Za-z0-9_.-]+" placeholder="ex.: joao.silva"></div><div class="field"><label>SENHA INICIAL</label><input name="password" type="password" required minlength="8" placeholder="Mínimo de 8 caracteres"></div><div class="field"><label>PERFIL DE ACESSO</label><select name="role" required>{% for role in roles %}<option>{{role}}</option>{% endfor %}</select></div></div><div class="actions"><button class="btn primary" type="submit">＋ Cadastrar usuário</button></div></form></div>
    <div class="panel"><div class="panel-head"><h3>Usuários do sistema</h3><span class="muted">{{rows|length}} contas</span></div><div class="tablewrap"><table><thead><tr><th>Usuário</th><th>Nome</th><th>Perfil</th><th>Situação</th><th>Ação</th></tr></thead><tbody>{% for u in rows %}<tr><td class="code">{{u.username}}</td><td>{{u.full_name}}</td><td>{{u.role}}</td><td><span class="pill {{'green' if u.active else 'red'}}">{{'Ativo' if u.active else 'Inativo'}}</span></td><td>{% if u.id != user.id %}<form method="post" action="{{url_for('delete_user',uid=u.id)}}" onsubmit="return confirm('Excluir definitivamente o usuário {{u.username}}?')"><button class="btn" type="submit" style="padding:7px 10px;color:#a94b4b">Excluir</button></form>{% else %}<span class="muted">Conta atual</span>{% endif %}</td></tr>{% else %}<tr><td colspan="5" class="empty">Nenhum usuário cadastrado.</td></tr>{% endfor %}</tbody></table></div><p class="muted" style="font-size:11px;margin-top:15px">Ao excluir uma conta, os registros históricos permanecem no sistema; o vínculo de autoria fica sem usuário associado.</p></div>'''
    return page('Usuários','users',body,rows=rows,roles=ROLES)

@app.post('/users/create')
@roles_required('Administrador')
def create_user():
    full_name=request.form.get('full_name','').strip()
    username=request.form.get('username','').strip().lower()
    password=request.form.get('password','')
    role=request.form.get('role','')
    if len(full_name)<2 or not re.fullmatch(r'[a-zA-Z0-9_.-]{3,40}',username) or len(password)<8 or role not in ROLES:
        flash('Confira os dados: usuário com 3–40 caracteres, senha com ao menos 8 e perfil válido.','error')
        return redirect(url_for('users'))
    try:
        execute('INSERT INTO users(username,full_name,role,password_hash,active) VALUES(?,?,?,?,1)',(username,full_name,role,hashpw(password)))
        flash(f'Usuário {username} cadastrado com sucesso.')
    except sqlite3.IntegrityError:
        flash('Esse nome de usuário já está cadastrado. Escolha outro.','error')
    return redirect(url_for('users'))

@app.post('/users/<int:uid>/delete')
@roles_required('Administrador')
def delete_user(uid):
    if uid==session['user']['id']:
        flash('Você não pode excluir a própria conta enquanto estiver conectado.','error')
        return redirect(url_for('users'))
    target=query('SELECT id,username,role FROM users WHERE id=?',(uid,))
    if not target:
        flash('Usuário não encontrado.','error')
        return redirect(url_for('users'))
    if target[0]['role']=='Administrador' and query("SELECT COUNT(*) total FROM users WHERE role='Administrador' AND active=1")[0]['total']<=1:
        flash('Não é possível excluir o último administrador ativo.','error')
        return redirect(url_for('users'))
    c=db()
    try:
        c.execute('UPDATE stops SET reported_by=NULL WHERE reported_by=?',(uid,))
        c.execute('UPDATE occurrences SET created_by=NULL WHERE created_by=?',(uid,))
        c.execute('DELETE FROM users WHERE id=?',(uid,))
        c.commit()
        flash(f'Usuário {target[0]["username"]} excluído. Os registros históricos foram preservados.')
    except sqlite3.Error:
        c.rollback()
        flash('Não foi possível excluir o usuário. Verifique os vínculos no banco de dados.','error')
    finally:
        c.close()
    return redirect(url_for('users'))

@app.errorhandler(404)
def not_found(e): return page('Página não encontrada','', '<div class="panel"><h3>Página não encontrada</h3><p class="sub">O endereço acessado não existe.</p><a class="btn primary" href="/">Voltar ao painel</a></div>'),404

if __name__=='__main__':
    if not DB.exists(): raise SystemExit(f'Banco de dados não encontrado: {DB}. Coloque techmob.db na pasta do projeto.')
    app.run(host='0.0.0.0',port=int(os.environ.get('PORT',5000)),debug=False)
