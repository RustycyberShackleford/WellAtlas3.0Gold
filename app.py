
import os, sqlite3, random, datetime, secrets
from flask import Flask, render_template, request, jsonify, abort, redirect, url_for

BASE_DIR = os.path.dirname(__file__)
DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(DATA_DIR, "wellatlas.db")

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY","dev-secret")

def db():
    c = sqlite3.connect(DB_PATH, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c

def ensure_schema():
    c = db(); cur = c.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS customers(id INTEGER PRIMARY KEY, name TEXT UNIQUE, address TEXT, phone TEXT, email TEXT, notes TEXT)")
    cur.execute("CREATE TABLE IF NOT EXISTS sites(id INTEGER PRIMARY KEY, customer_id INTEGER, name TEXT, description TEXT, latitude REAL, longitude REAL)")
    cur.execute("CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY, site_id INTEGER, job_number TEXT, job_category TEXT, description TEXT, depth_ft REAL, casing_diameter_in REAL, pump_hp REAL, flow_rate_gpm REAL, static_level_ft REAL, drawdown_ft REAL, install_date TEXT, status TEXT)")
    cur.execute("CREATE TABLE IF NOT EXISTS job_notes(id INTEGER PRIMARY KEY, job_id INTEGER, body TEXT, created_at TEXT)")
    cur.execute("CREATE TABLE IF NOT EXISTS share_tokens(id INTEGER PRIMARY KEY, token TEXT UNIQUE, scope TEXT, scope_id INTEGER, created_at TEXT)")
    c.commit(); c.close()

def seed_data():
    c = db(); cur = c.cursor()
    cur.execute("SELECT COUNT(*) FROM customers")
    if cur.fetchone()[0] > 0: c.close(); return

    # Baseline seed similar to 2.9 gold (10 customers, mining site names, ~100 jobs)
    rng = random.Random(90)
    customers = ["Washington Farms","Jefferson Ranch","Lincoln Dairy","Roosevelt Orchards","Madison Vineyards",
                 "Adams Cattle Co.","Monroe Farms","Jackson Ranch","Grant Dairy","Trump Ranch"]
    mining_sites = ["Mother Lode","Prospector's Claim","Stamp Mill","Ore Vein","Pay Dirt","Hydraulic Pit","Tailings Pile",
                    "Mine Shaft","Pan Creek","Drift Tunnel","Headframe","Sluice Box","Bedrock Bend","Quartz Ridge","Assay Flats",
                    "Nugget Gulch","Pickaxe Point","Rocker Reach","Gold Pan Flat","Tailrace Trail"]

    def rand_phone(r): return f"(530) {r.randint(200,999)}-{r.randint(1000,9999)}"
    job_no = 25001
    today = datetime.date.today()

    for cust in customers:
        cur.execute("INSERT INTO customers(name,address,phone,email,notes) VALUES(?,?,?,?,?)",
                    (cust, f"{rng.randint(120,899)} County Rd, North State, CA", rand_phone(rng), f"office@{cust.split()[0].lower()}.example", "Ag client; irrigation + domestic; net-30."))
        cid = cur.lastrowid

        for sname in rng.sample(mining_sites, k=10//len(customers)+9): # overall ~100 jobs later
            lat = 39.9 + rng.uniform(-0.35,0.35)
            lon = -122.0 + rng.uniform(-0.35,0.35)
            sdesc = f"{sname} block; farm access; soils alluvium/gravel; power nearby."
            cur.execute("INSERT INTO sites(customer_id,name,description,latitude,longitude) VALUES(?,?,?,?,?)",(cid, sname, sdesc, lat, lon))
            sid = cur.lastrowid

            # 1 job per site (target ~100 jobs)
            cat = rng.choice(['Domestic','Drilling','Ag','Electrical'])
            depth = rng.choice([160,200,240,280,320,360,400])
            casing = rng.choice([4,6,8])
            pump = rng.choice([3,5,7.5,10,15])
            flow = rng.choice([20,30,40,55,70])
            static = rng.choice([25,35,45,55,65])
            draw = rng.choice([6,10,14,18,22])
            status = rng.choice(['Scheduled','In Progress','Complete'])

            jdesc = (f"{cat} scope: ~{depth} ft, {casing} in casing, install {pump} HP pump; expected {flow} GPM. "
                     f"Static {static} ft; drawdown {draw} ft. Deliverables: as-built, GPS, pump curve, bacteriological test.")
            cur.execute("INSERT INTO jobs(site_id,job_number,job_category,description,depth_ft,casing_diameter_in,pump_hp,flow_rate_gpm,static_level_ft,drawdown_ft,install_date,status) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                        (sid, str(job_no), cat, jdesc, depth, casing, pump, flow, static, draw, str(today), status))
            jid = cur.lastrowid

            times = [datetime.datetime.combine(today, datetime.time(7,30)) + datetime.timedelta(hours=i*1.5) for i in range(8)]
            bodies = [
                f"Kickoff; easements & locates confirmed. GPS {lat:.5f},{lon:.5f}.",
                f"Rig set; pilot to {min(depth, rng.randint(90, depth))} ft. Cuttings sandy gravel; minor clay lenses.",
                f"Casing {casing} in; annular seal placed; screens per sieve analysis.",
                "Development: surge + airlift; turbidity down; EC stable.",
                f"Pump {pump} HP installed; drop pipe sch 40; insulation test OK.",
                f"Step test up to {flow} GPM; constant-rate 6h; static {static} ft; drawdown {draw} ft.",
                "Panel & VFD settings recorded; relief checked.",
                "Chlorination & flush; bacteriological sample sent; drafting as-built."
            ]
            for t,b in zip(times,bodies):
                cur.execute("INSERT INTO job_notes(job_id,body,created_at) VALUES(?,?,?)",(jid,b,str(t)))
            job_no += 1

    c.commit(); c.close()

@app.get('/')
def index():
    return render_template('index.html', maptiler_key=os.getenv('MAPTILER_KEY',''))

@app.get('/customers')
def customers_index():
    c=db();cur=c.cursor();cur.execute('SELECT * FROM customers ORDER BY name')
    rows=[dict(r) for r in cur.fetchall()]; c.close()
    return render_template('customers.html', customers=rows)

@app.get('/customer/<int:cid>')
def customer_detail(cid):
    c=db();cur=c.cursor()
    cur.execute('SELECT * FROM customers WHERE id=?',(cid,)); customer=cur.fetchone()
    if not customer: c.close(); abort(404)
    cur.execute('SELECT * FROM sites WHERE customer_id=? ORDER BY name',(cid,))
    sites=[dict(r) for r in cur.fetchall()]; c.close()
    return render_template('customer_detail.html', customer=dict(customer), sites=sites)

@app.get('/site/<int:site_id>')
def site_detail(site_id):
    c=db();cur=c.cursor()
    cur.execute('SELECT sites.*, customers.name as customer FROM sites JOIN customers ON customers.id=sites.customer_id WHERE sites.id=?',(site_id,))
    site=cur.fetchone()
    if not site: c.close(); abort(404)
    cur.execute('SELECT * FROM jobs WHERE site_id=? ORDER BY job_number',(site_id,))
    jobs=[dict(r) for r in cur.fetchall()]; c.close()
    return render_template('site_detail.html', site=dict(site), jobs=jobs)

@app.get('/site/<int:site_id>/job/<int:job_id>')
def job_detail(site_id,job_id):
    c=db();cur=c.cursor()
    cur.execute('SELECT * FROM jobs WHERE id=?',(job_id,)); job=cur.fetchone()
    if not job or job['site_id']!=site_id: c.close(); abort(404)
    cur.execute('SELECT sites.*, customers.name as customer, customers.id as cid FROM sites JOIN customers ON customers.id=sites.customer_id WHERE sites.id=?',(site_id,))
    site=cur.fetchone()
    cur.execute('SELECT * FROM job_notes WHERE job_id=? ORDER BY datetime(created_at) DESC',(job_id,))
    notes=[dict(r) for r in cur.fetchall()]; c.close()
    return render_template('job_detail.html', site=dict(site), job=dict(job), notes=notes)

@app.get('/api/customers')
def api_customers():
    c=db();cur=c.cursor();cur.execute('SELECT id,name FROM customers ORDER BY name')
    rows=[dict(r) for r in cur.fetchall()]; c.close()
    return jsonify(rows)

@app.get('/api/sites_for')
def api_sites_for():
    cid = request.args.get('customer_id')
    if not cid: return jsonify([])
    c=db();cur=c.cursor();cur.execute('SELECT id,name FROM sites WHERE customer_id=? ORDER BY name',(cid,))
    rows=[dict(r) for r in cur.fetchall()]; c.close()
    return jsonify(rows)

@app.get('/api/sites')
def api_sites():
    q = (request.args.get('q') or '').strip()
    customer = (request.args.get('customer') or '').strip()
    category = (request.args.get('category') or '').strip()
    site_id = (request.args.get('site_id') or '').strip()

    c=db();cur=c.cursor()
    sql = (
      'SELECT DISTINCT sites.*, customers.name as customer '
      'FROM sites '
      'JOIN customers ON customers.id = sites.customer_id '
      'LEFT JOIN jobs ON jobs.site_id = sites.id '
    )
    params, wh = [], []
    if site_id:
        wh.append('sites.id = ?'); params.append(site_id)
    if customer:
        wh.append('customers.name = ?'); params.append(customer)
    if category:
        wh.append('jobs.job_category = ?'); params.append(category)
    if q:
        like = f'%{q}%'
        wh.append('(customers.name LIKE ? OR sites.name LIKE ? OR sites.description LIKE ? OR jobs.job_number LIKE ? OR jobs.description LIKE ?)')
        params += [like, like, like, like, like]
    if wh: sql += ' WHERE ' + ' AND '.join(wh)
    sql += ' ORDER BY customers.name, sites.name'
    cur.execute(sql, params)
    rows=[dict(r) for r in cur.fetchall()]; c.close()
    return jsonify(rows)

# Add new site (map click)
@app.post('/api/add_site')
def api_add_site():
    data = request.get_json(force=True)
    cid = data.get('customer_id'); name = data.get('name'); desc = data.get('description','')
    lat = data.get('latitude'); lon = data.get('longitude')
    if not (cid and name and lat is not None and lon is not None):
        abort(400)
    c=db();cur=c.cursor()
    cur.execute('INSERT INTO sites(customer_id,name,description,latitude,longitude) VALUES(?,?,?,?,?)',(cid,name,desc,lat,lon))
    c.commit(); c.close()
    return jsonify({'ok':True})

# Job notes API with order
@app.get('/api/job_notes')
def api_job_notes():
    job_id = request.args.get('job_id'); order = request.args.get('order','desc')
    if not job_id: abort(400)
    order_sql = 'ASC' if order=='asc' else 'DESC'
    c=db();cur=c.cursor()
    cur.execute(f'SELECT * FROM job_notes WHERE job_id=? ORDER BY datetime(created_at) {order_sql}', (job_id,))
    rows=[dict(r) for r in cur.fetchall()]; c.close()
    return jsonify(rows)

# Share links
def gen_token(): return secrets.token_urlsafe(24)

@app.get('/customer/<int:cid>/share')
def create_share_customer(cid):
    c=db();cur=c.cursor()
    cur.execute('SELECT id FROM customers WHERE id=?',(cid,)); row=cur.fetchone()
    if not row: c.close(); abort(404)
    token = gen_token()
    cur.execute('INSERT INTO share_tokens(token, scope, scope_id, created_at) VALUES(?,?,?,?)',(token,'customer',cid,str(datetime.datetime.utcnow())))
    c.commit(); c.close()
    return redirect(url_for('share_customer_view', token=token))

@app.get('/share/customer/<token>')
def share_customer_view(token):
    c=db();cur=c.cursor()
    cur.execute('SELECT * FROM share_tokens WHERE token=? AND scope=?',(token,'customer')); t=cur.fetchone()
    if not t: c.close(); abort(404)
    cid = t['scope_id']
    cur.execute('SELECT * FROM customers WHERE id=?',(cid,)); customer=cur.fetchone()
    cur.execute('SELECT * FROM sites WHERE customer_id=?',(cid,)); sites_rows = cur.fetchall()
    sites=[]
    for s in sites_rows:
        cur.execute('SELECT * FROM jobs WHERE site_id=?',(s['id'],)); jobs_rows = cur.fetchall()
        jobs=[{'id':j['id'],'job_number':j['job_number'],'token':None} for j in jobs_rows]
        for j in jobs:
            # lazy generate job token if needed
            cur.execute('SELECT token FROM share_tokens WHERE scope=? AND scope_id=?', ('job', j['id']))
            tj = cur.fetchone()
            if not tj:
                tok = gen_token()
                cur.execute('INSERT INTO share_tokens(token, scope, scope_id, created_at) VALUES(?,?,?,?)',(tok,'job',j['id'],str(datetime.datetime.utcnow())))
                j['token']=tok
            else:
                j['token']=tj['token']
        sites.append({'id':s['id'],'name':s['name'],'jobs':jobs})
    c.commit(); c.close()
    return render_template('share_customer.html', customer=dict(customer), sites=sites)

@app.get('/job/<int:job_id>/share')
def create_share_job(job_id):
    c=db();cur=c.cursor()
    cur.execute('SELECT id FROM jobs WHERE id=?',(job_id,)); row=cur.fetchone()
    if not row: c.close(); abort(404)
    token = gen_token()
    cur.execute('INSERT INTO share_tokens(token, scope, scope_id, created_at) VALUES(?,?,?,?)',(token,'job',job_id,str(datetime.datetime.utcnow())))
    c.commit(); c.close()
    return redirect(url_for('share_job_view', token=token))

@app.get('/share/job/<token>')
def share_job_view(token):
    c=db();cur=c.cursor()
    cur.execute('SELECT * FROM share_tokens WHERE token=? AND scope=?',(token,'job')); t=cur.fetchone()
    if not t: c.close(); abort(404)
    job_id = t['scope_id']
    cur.execute('SELECT * FROM jobs WHERE id=?',(job_id,)); job=cur.fetchone()
    cur.execute('SELECT sites.*, customers.name as customer_name, customers.id as cid FROM sites JOIN customers ON customers.id=sites.customer_id WHERE sites.id=?',(job['site_id'],))
    site=cur.fetchone()
    cur.execute('SELECT * FROM customers WHERE id=?',(site['cid'],)); customer=cur.fetchone()
    cur.execute('SELECT * FROM job_notes WHERE job_id=? ORDER BY datetime(created_at) DESC',(job_id,)); notes=cur.fetchall()
    c.close()
    return render_template('share_job.html', job=dict(job), site={'name':site['name']}, customer={'name':customer['name']}, notes=[dict(n) for n in notes])

@app.get('/healthz')
def healthz(): return 'ok'

if __name__ == '__main__':
    ensure_schema(); seed_data()
    app.run(host='0.0.0.0', port=int(os.getenv('PORT','5000')))
else:
    ensure_schema(); seed_data()
