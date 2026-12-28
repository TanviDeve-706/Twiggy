from __future__ import annotations
import logging, threading
import csv, json, math, os, secrets, re, hashlib, hmac
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional
from zoneinfo import ZoneInfo
from fastapi import FastAPI, Depends, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, String, Integer, Float, Boolean, ForeignKey, Text, DateTime, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker, Session

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "dataset"
DB_URL = os.getenv("DATABASE_URL", f"sqlite:///{ROOT / 'twiggy.db'}")
connect_args = {"check_same_thread": False} if DB_URL.startswith("sqlite") else {}
engine = create_engine(DB_URL, connect_args=connect_args, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

class Base(DeclarativeBase): pass
class User(Base):
    __tablename__='users'
    id: Mapped[int]=mapped_column(primary_key=True)
    email: Mapped[Optional[str]]=mapped_column(String(180), unique=True, nullable=True, index=True)
    password_hash: Mapped[Optional[str]]=mapped_column(String(256), nullable=True)
    token: Mapped[str]=mapped_column(String(128), unique=True, index=True)
    diet: Mapped[str]=mapped_column(String(20), default='veg')
    allergens: Mapped[str]=mapped_column(Text, default='[]')
    city: Mapped[str]=mapped_column(String(40))
    budget: Mapped[int]=mapped_column(Integer, default=500)
    active_budget: Mapped[Optional[int]]=mapped_column(Integer, nullable=True)
    session_diet: Mapped[Optional[str]]=mapped_column(String(20), nullable=True)
    session_allergens: Mapped[str]=mapped_column(Text, default='[]')
    delivery_address: Mapped[Optional[str]]=mapped_column(String(300), nullable=True)
    address_lat: Mapped[Optional[float]]=mapped_column(Float, nullable=True)
    address_lng: Mapped[Optional[float]]=mapped_column(Float, nullable=True)
class Restaurant(Base):
    __tablename__='restaurants'
    id: Mapped[str]=mapped_column(String(12), primary_key=True)
    name: Mapped[str]=mapped_column(String(120)); city: Mapped[str]=mapped_column(String(40), index=True)
    cuisine: Mapped[str]=mapped_column(String(60)); description: Mapped[str]=mapped_column(Text, default='')
    lat: Mapped[float]=mapped_column(Float); lng: Mapped[float]=mapped_column(Float); rating: Mapped[float]=mapped_column(Float)
    open_hours: Mapped[str]=mapped_column(String(20)); is_open: Mapped[bool]=mapped_column(Boolean); price_band: Mapped[int]=mapped_column(Integer)
class Dish(Base):
    __tablename__='dishes'
    id: Mapped[str]=mapped_column(String(12), primary_key=True)
    restaurant_id: Mapped[str]=mapped_column(ForeignKey('restaurants.id'), index=True)
    name: Mapped[str]=mapped_column(String(140)); veg_type: Mapped[str]=mapped_column(String(20))
    jain_friendly: Mapped[bool]=mapped_column(Boolean); spice_level: Mapped[int]=mapped_column(Integer)
    allergens: Mapped[str]=mapped_column(Text, default='[]'); price: Mapped[int]=mapped_column(Integer)
    prep_minutes: Mapped[int]=mapped_column(Integer); rating: Mapped[float]=mapped_column(Float)
class CartItem(Base):
    __tablename__='cart_items'
    id: Mapped[int]=mapped_column(primary_key=True); user_id: Mapped[int]=mapped_column(ForeignKey('users.id'), index=True)
    dish_id: Mapped[str]=mapped_column(ForeignKey('dishes.id')); quantity: Mapped[int]=mapped_column(Integer)
class Confirmation(Base):
    __tablename__='confirmations'
    high_value_warned: Mapped[bool]=mapped_column(Boolean, default=False)
    id: Mapped[str]=mapped_column(String(80), primary_key=True); user_id: Mapped[int]=mapped_column(ForeignKey('users.id'))
    cart_version: Mapped[str]=mapped_column(String(64)); snapshot: Mapped[str]=mapped_column(Text)
    total: Mapped[int]=mapped_column(Integer); expires_at: Mapped[datetime]=mapped_column(DateTime(timezone=True))
    used: Mapped[bool]=mapped_column(Boolean, default=False)
class Order(Base):
    __tablename__='orders'
    id: Mapped[int]=mapped_column(primary_key=True); user_id: Mapped[int]=mapped_column(ForeignKey('users.id'), index=True)
    status: Mapped[str]=mapped_column(String(30), default='PLACED'); total: Mapped[int]=mapped_column(Integer)
    items_json: Mapped[str]=mapped_column(Text); created_at: Mapped[datetime]=mapped_column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
class GroupOrder(Base):
    __tablename__='group_orders'
    id: Mapped[str]=mapped_column(String(40), primary_key=True); host_user_id: Mapped[int]=mapped_column(ForeignKey('users.id'))
    city: Mapped[str]=mapped_column(String(40)); status: Mapped[str]=mapped_column(String(20), default='OPEN')
    join_code: Mapped[str]=mapped_column(String(64), unique=True); created_at: Mapped[datetime]=mapped_column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
class GroupParticipant(Base):
    __tablename__='group_participants'
    id: Mapped[int]=mapped_column(primary_key=True); group_id: Mapped[str]=mapped_column(ForeignKey('group_orders.id'))
    name: Mapped[str]=mapped_column(String(80)); join_token: Mapped[str]=mapped_column(String(64), unique=True)
    diet: Mapped[str]=mapped_column(String(20), default='veg'); allergens: Mapped[str]=mapped_column(Text, default='[]')
class GroupItem(Base):
    __tablename__='group_items'
    id: Mapped[int]=mapped_column(primary_key=True); group_id: Mapped[str]=mapped_column(ForeignKey('group_orders.id'))
    participant_id: Mapped[int]=mapped_column(ForeignKey('group_participants.id')); dish_id: Mapped[str]=mapped_column(ForeignKey('dishes.id'))
    quantity: Mapped[int]=mapped_column(Integer)

Base.metadata.create_all(engine)
# Small forward-only SQLite migration for users upgrading an earlier prototype database.
if DB_URL.startswith("sqlite"):
    with engine.begin() as conn:
        existing = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(users)").fetchall()}
        migrations = {
            "active_budget": "INTEGER",
            "session_diet": "VARCHAR(20)",
            "session_allergens": "TEXT NOT NULL DEFAULT '[]'",
            "delivery_address": "VARCHAR(300)",
            "address_lat": "FLOAT",
            "address_lng": "FLOAT",
        }
        for column, definition in migrations.items():
            if column not in existing:
                conn.exec_driver_sql(f"ALTER TABLE users ADD COLUMN {column} {definition}")
        confirmation_columns = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(confirmations)").fetchall()}
        if {"approval_token", "approved", "high_value_approved"} & confirmation_columns:
            conn.exec_driver_sql("ALTER TABLE confirmations RENAME TO confirmations_legacy")
            conn.exec_driver_sql("""CREATE TABLE confirmations (
                id VARCHAR(80) PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id),
                cart_version VARCHAR(64) NOT NULL,
                snapshot TEXT NOT NULL,
                total INTEGER NOT NULL,
                expires_at DATETIME NOT NULL,
                used BOOLEAN NOT NULL DEFAULT 0
            )""")
            conn.exec_driver_sql("""INSERT INTO confirmations (id,user_id,cart_version,snapshot,total,expires_at,used)
                SELECT id,user_id,CAST(cart_version AS TEXT),snapshot,total,expires_at,used FROM confirmations_legacy""")
            conn.exec_driver_sql("DROP TABLE confirmations_legacy")
from sqlalchemy import inspect as _inspect
if 'high_value_warned' not in {c['name'] for c in _inspect(engine).get_columns('confirmations')}:
    with engine.begin() as _c: _c.exec_driver_sql('ALTER TABLE confirmations ADD COLUMN high_value_warned BOOLEAN NOT NULL DEFAULT FALSE')
def db():
    s=SessionLocal()
    try: yield s
    finally: s.close()
def seed(s: Session):
    if s.scalar(select(Restaurant.id).limit(1)): return
    rp=DATA/'restaurants.csv'; dp=DATA/'dishes.csv'
    if not rp.exists() or not dp.exists(): raise RuntimeError('Dataset CSV files are missing from /dataset')
    with rp.open(encoding='utf-8-sig', newline='') as f:
        for x in csv.DictReader(f):
            s.add(Restaurant(id=x['id'],name=x['name'],city=x['city'],cuisine=x['cuisine'],description=x.get('description',''),lat=float(x['lat']),lng=float(x['lng']),rating=float(x['rating']),open_hours=x['open_hours'],is_open=x['is_open'].lower()=='true',price_band=int(x['price_band'])))
    with dp.open(encoding='utf-8-sig', newline='') as f:
        for x in csv.DictReader(f):
            als=[a.strip().lower() for a in x.get('allergens','').split(';') if a.strip()]
            s.add(Dish(id=x['id'],restaurant_id=x['restaurant_id'],name=x['name'],veg_type=x['veg_type'].lower(),jain_friendly=x['jain_friendly'].lower()=='true',spice_level=int(x['spice_level']),allergens=json.dumps(als),price=int(float(x['price'])),prep_minutes=int(x['prep_minutes']),rating=float(x['rating'])))
    s.commit()
with SessionLocal() as _s: seed(_s)

app=FastAPI(title='Twiggy Genie Commerce API',version='1.0.0',description='Deterministic food commerce backend. The LLM recommends; the backend decides.')
app.add_middleware(CORSMiddleware, allow_origins=os.getenv('ALLOWED_ORIGINS','http://localhost:5173,http://127.0.0.1:5173,https://twiggy-genie-frontend-co8g.onrender.com').split(','), allow_credentials=True, allow_methods=['*'], allow_headers=['*'])
class ProfileIn(BaseModel):
    diet: str=Field(pattern='^(veg|jain|eggetarian|nonveg)$'); allergens:list[str]=[]; city:str; budget:int=500
    delivery_address:str|None=None; latitude:float|None=Field(default=None, ge=-90, le=90); longitude:float|None=Field(default=None, ge=-180, le=180)
class SignupIn(ProfileIn): email:str; password:str=Field(min_length=8)
class LoginIn(BaseModel): email:str; password:str
class AddItemIn(BaseModel): dish_id:str; quantity:int=Field(ge=0,le=50)
class PreviewIn(BaseModel): pass
class PlaceIn(BaseModel): confirmation_id:str
class GroupCreate(BaseModel): city:str
class ConstraintsIn(BaseModel): replace:bool=False; budget:int|None=Field(default=None, ge=1, le=200000); allergens:list[str]=[]; diet:str|None=Field(default=None, pattern='^(veg|jain|eggetarian|nonveg)$')
class AddressIn(BaseModel): address:str=Field(min_length=5, max_length=300); latitude:float=Field(ge=-90, le=90); longitude:float=Field(ge=-180, le=180)
class GroupJoin(BaseModel): name:str; diet:str='veg'; allergens:list[str]=[]
class GroupAdd(BaseModel): dish_id:str; quantity:int=Field(ge=0,le=50)

def current_user(authorization: str|None=Header(default=None), s:Session=Depends(db)):
    if not authorization or not authorization.lower().startswith('bearer '): raise HTTPException(401,'Bearer token required')
    token=authorization.split(' ',1)[1].strip(); u=s.scalar(select(User).where(User.token==token))
    if not u: raise HTTPException(401,'Invalid bearer token')
    return u

def normalize_allergen(value:str):
    v=value.strip().lower().replace(' ','_').replace('-','_')
    aliases={'peanuts':'peanut','groundnut':'peanut','groundnuts':'peanut','tree_nuts':'tree_nut','nuts':'tree_nut','soya':'soy','eggs':'egg','shell_fish':'shellfish'}
    return aliases.get(v,v)
def allergens(u:User): return {normalize_allergen(x) for x in (json.loads(u.allergens or '[]') + json.loads(u.session_allergens or '[]'))}
def order_budget(u:User): return u.active_budget if u.active_budget is not None else u.budget
def active_diet(u:User):
    # Request constraints may tighten a saved diet, never relax it.
    strictness={'nonveg':0,'eggetarian':1,'veg':2,'jain':3}
    requested=u.session_diet or u.diet
    return u.diet if strictness[u.diet]>=strictness[requested] else requested
def allowed(u:User,d:Dish):
    diet=active_diet(u)
    if diet=='veg' and d.veg_type!='veg': return False
    if diet=='jain' and not d.jain_friendly: return False
    if diet=='eggetarian' and d.veg_type=='nonveg': return False
    return not (allergens(u) & set(json.loads(d.allergens or '[]')))
def open_now(r:Restaurant, now:datetime|None=None):
    if not r.is_open: return False
    now=now or datetime.now(ZoneInfo('Asia/Kolkata')); 
    try:
        a,b=r.open_hours.split('-'); ah,am=map(int,a.split(':')); bh,bm=map(int,b.split(':'))
        t=now.hour*60+now.minute; start=ah*60+am; end=bh*60+bm
        return start<=t<end if start<end else (t>=start or t<end)
    except Exception: return False
def haversine(a,b,c,d):
    rad=math.pi/180; x=math.sin((c-a)*rad/2)**2+math.cos(a*rad)*math.cos(c*rad)*math.sin((d-b)*rad/2)**2
    return 6371*2*math.asin(math.sqrt(x))
CITY_CENTRES={'Mumbai':(19.0760,72.8777),'Bengaluru':(12.9716,77.5946),'Delhi':(28.6139,77.2090),'Hyderabad':(17.3850,78.4867),'Pune':(18.5204,73.8567),'Chennai':(13.0827,80.2707)}
def eta_is_estimate(u): return u.address_lat is None or u.address_lng is None
def eta(u:User,r:Restaurant,d:Dish):
    lat,lng=(u.address_lat,u.address_lng) if u.address_lat is not None and u.address_lng is not None else CITY_CENTRES[u.city]
    distance=haversine(r.lat,r.lng,lat,lng)
    travel=max(5, math.ceil(distance*3.5))
    return d.prep_minutes+travel

def cart_data(s,u):
    rows=s.scalars(select(CartItem).where(CartItem.user_id==u.id).order_by(CartItem.dish_id)).all(); items=[]; total=0
    for row in rows:
        d=s.get(Dish,row.dish_id); r=s.get(Restaurant,d.restaurant_id); total+=d.price*row.quantity
        items.append({'dish_id':d.id,'name':d.name,'restaurant':r.name,'quantity':row.quantity,'unit_price':d.price,'line_total':d.price*row.quantity,'veg_type':d.veg_type,'jain_friendly':d.jain_friendly,'allergens':json.loads(d.allergens or '[]')})
    canonical=json.dumps(items,sort_keys=True,separators=(',',':'))
    version=hashlib.sha256(canonical.encode()).hexdigest()
    return {'items':items,'total':total,'version':version,'budget_limit':order_budget(u),'remaining_budget':order_budget(u)-total}
@app.get('/')
def root(): return {'service':'Twiggy Genie API','status':'running','docs':'/docs'}
@app.get('/health')
def health(): return {'status':'healthy'}
@app.post('/api/eval/token')
def eval_token(p:ProfileIn,s:Session=Depends(db)):
    if p.city not in ['Bengaluru','Mumbai','Delhi','Hyderabad','Pune','Chennai']: raise HTTPException(422,'Unsupported city')
    u=User(token=secrets.token_urlsafe(32),diet=p.diet,allergens=json.dumps([normalize_allergen(x) for x in p.allergens]),city=p.city,budget=p.budget,delivery_address=p.delivery_address,address_lat=p.latitude,address_lng=p.longitude); s.add(u); s.commit()
    return {'token':u.token}
def password_digest(password:str, salt:bytes|None=None):
    salt=salt or secrets.token_bytes(16)
    digest=hashlib.pbkdf2_hmac('sha256',password.encode(),salt,310000)
    return salt.hex()+':'+digest.hex()
@app.post('/api/auth/signup')
def signup(p:SignupIn,s:Session=Depends(db)):
    if s.scalar(select(User).where(User.email==p.email.lower())): raise HTTPException(409,'Email already registered')
    if p.city not in ['Bengaluru','Mumbai','Delhi','Hyderabad','Pune','Chennai']: raise HTTPException(422,'Unsupported city')
    u=User(email=p.email.lower(),password_hash=password_digest(p.password),token=secrets.token_urlsafe(32),diet=p.diet,allergens=json.dumps([normalize_allergen(x) for x in p.allergens]),city=p.city,budget=p.budget,delivery_address=p.delivery_address,address_lat=p.latitude,address_lng=p.longitude)
    s.add(u); s.commit(); return {'token':u.token,'user_id':u.id}
@app.post('/api/auth/login')
def login(p:LoginIn,s:Session=Depends(db)):
    u=s.scalar(select(User).where(User.email==p.email.lower()))
    if not u or not u.password_hash: raise HTTPException(401,'Invalid email or password')
    salt_hex,expected=u.password_hash.split(':',1)
    actual=password_digest(p.password,bytes.fromhex(salt_hex)).split(':',1)[1]
    if not hmac.compare_digest(actual,expected): raise HTTPException(401,'Invalid email or password')
    u.token=secrets.token_urlsafe(32); s.commit(); return {'token':u.token,'user_id':u.id}
@app.get('/api/profile')
def profile(u:User=Depends(current_user)): return {'diet':active_diet(u),'base_diet':u.diet,'allergens':sorted(allergens(u)),'city':u.city,'budget':u.budget,'active_budget':u.active_budget,'order_budget':order_budget(u),'delivery_address':u.delivery_address,'has_delivery_coordinates':u.address_lat is not None and u.address_lng is not None}
class ProfileUpdate(BaseModel):
    diet:str=Field(pattern='^(veg|jain|eggetarian|nonveg)$'); allergens:list[str]=[]; city:str; budget:int=Field(gt=0, le=100000)
    delivery_address:str=Field(default='', max_length=300); clear_location:bool=False
@app.put('/api/profile')
def update_profile(p:ProfileUpdate,s:Session=Depends(db),u:User=Depends(current_user)):
    if p.city not in CITY_CENTRES: raise HTTPException(422,'Unsupported city')
    if p.clear_location or p.city!=u.city: u.address_lat=None; u.address_lng=None
    u.diet=p.diet; u.city=p.city; u.budget=p.budget; u.delivery_address=p.delivery_address or None
    u.allergens=json.dumps(sorted({normalize_allergen(x) for x in p.allergens if x.strip()}))
    u.active_budget=None; u.session_diet=None; u.session_allergens='[]'
    s.commit(); return profile(u)
@app.get('/api/auth/validate')
def validate_auth(u:User=Depends(current_user)): return {'valid':True,'user_id':u.id}
@app.put('/api/profile/constraints')
def update_constraints(p:ConstraintsIn,s:Session=Depends(db),u:User=Depends(current_user)):
    if p.replace: u.active_budget=None; u.session_diet=None; u.session_allergens='[]'
    # replace=True carries what the user typed in Genie, so it may raise the limit.
    # Other callers (a model's search arguments) may only lower it.
    if p.budget is not None: u.active_budget=p.budget if p.replace else min(p.budget,order_budget(u))
    if p.diet is not None: u.session_diet=p.diet
    existing=set(json.loads(u.session_allergens or '[]'))
    u.session_allergens=json.dumps(sorted(existing | {normalize_allergen(x) for x in p.allergens}))
    s.commit(); return profile(u)
@app.put('/api/profile/address')
def update_address(p:AddressIn,s:Session=Depends(db),u:User=Depends(current_user)):
    u.delivery_address=p.address; u.address_lat=p.latitude; u.address_lng=p.longitude; s.commit(); return profile(u)
def simulator_tick():
    with SessionLocal() as s, s.no_autoflush:
        for o in s.scalars(select(Order).where(Order.status.notin_(['DELIVERED','CANCELLED']))).all():
            before=o.status
            advance_order_status(o)
            # Conditional update, so a cancellation made meanwhile is never overwritten.
            new=o.status; s.expire(o)
            if new!=before:
                s.query(Order).filter(Order.id==o.id,Order.status==before).update({'status':new},synchronize_session=False)
        s.commit()
def run_simulator(stop:threading.Event):
    while not stop.wait(2):
        try: simulator_tick()
        except Exception: logging.getLogger(__name__).exception('order simulator tick failed')
_stop=threading.Event()
@app.on_event('startup')
def start_simulator():
    _stop.clear(); threading.Thread(target=run_simulator,args=(_stop,),daemon=True).start()
@app.on_event('shutdown')
def stop_simulator(): _stop.set()
@app.get('/api/restaurants')
def search_restaurants(city:str|None=None, cuisine:str|None=None, max_eta:int|None=None, max_price:int|None=None, min_rating:float|None=None, spice_level:int|None=None, veg_only:bool=False, dish:str|None=None, s:Session=Depends(db), u:User=Depends(current_user)):
    city=city or u.city
    limit=max_price if max_price is not None else order_budget(u)
    rs=s.scalars(select(Restaurant).where(Restaurant.city==city)).all(); out=[]
    def named(d,term): return all(w in d.name.lower() for w in term.lower().split())
    # furthest filter any restaurant reached, so an empty result can say what really blocked it
    reached=0; cheapest=None
    for r in rs:
        if not open_now(r): continue
        reached=max(reached,1)
        if min_rating is not None and r.rating < min_rating: continue
        reached=max(reached,2)
        ds=s.scalars(select(Dish).where(Dish.restaurant_id==r.id)).all(); safe=[d for d in ds if allowed(u,d)]
        if not safe: continue
        reached=max(reached,3)
        wanted=dish
        if cuisine and cuisine.lower() not in r.cuisine.lower():
            # people often name a dish where a cuisine is expected, e.g. "pav bhaji"
            safe=[d for d in safe if named(d,cuisine)]
        if wanted: safe=[d for d in safe if named(d,wanted)]
        if not safe: continue
        reached=max(reached,4)
        safe=[d for d in safe if (not spice_level or d.spice_level >= spice_level) and (not veg_only or d.veg_type=='veg')]
        if not safe: continue
        reached=max(reached,5)
        low=min(d.price for d in safe); cheapest=low if cheapest is None else min(cheapest,low)
        safe=[d for d in safe if d.price<=limit]
        if not safe: continue
        reached=max(reached,6)
        best=min(eta(u,r,d) for d in safe)
        if max_eta is not None and best>max_eta: continue
        matches=[{'id':d.id,'name':d.name,'price':d.price} for d in sorted(safe,key=lambda d:d.price)[:3]] 
        out.append({'id':r.id,'name':r.name,'city':r.city,'cuisine':r.cuisine,'rating':r.rating,'price_band':r.price_band,'estimated_eta':best,'safe_dish_count':len(safe),'matching_dishes':matches})
    reason=None
    if not out:
        opens=min((r.open_hours.split('-')[0] for r in rs if r.is_open),default=None)
        wanted=dish or cuisine
        reason={0:f'No restaurant in {city} is open right now.'+(f' The earliest opening time is {opens}.' if opens else ''),
                1:f'No open restaurant has a rating of at least {min_rating}.',
                2:'No open restaurant has a dish that fits your diet and allergy restrictions.',
                3:f'No open restaurant has a safe dish or cuisine matching "{wanted}".',
                4:'No matching dish meets the spice or vegetarian filter.',
                5:f'The cheapest matching dish costs Rs {cheapest}, above the limit of Rs {limit}.',
                6:f'No matching dish can arrive within {max_eta} minutes.'}[reached]
    return {'eta_is_estimate':eta_is_estimate(u),'empty_reason':reason,'restaurants':sorted(out,key=lambda x:(x['estimated_eta'],-x['rating']))}
@app.get('/api/restaurants/{restaurant_id}/menu')
def menu(restaurant_id:str,s:Session=Depends(db),u:User=Depends(current_user)):
    r=s.get(Restaurant,restaurant_id)
    if not r:
        # Models often only remember the name from an earlier reply, so accept it in the user's city.
        wanted=' '.join(restaurant_id.split()).lower()
        r=next((x for x in s.scalars(select(Restaurant).where(Restaurant.city==u.city)) if x.name.lower()==wanted),None)
    if not r: raise HTTPException(404,'Restaurant not found. Call search_restaurants and use an id or exact name from its results')
    restaurant_id=r.id
    ds=s.scalars(select(Dish).where(Dish.restaurant_id==restaurant_id)).all()
    return {'eta_is_estimate':eta_is_estimate(u),'restaurant':{'id':r.id,'name':r.name,'city':r.city,'cuisine':r.cuisine,'is_open':open_now(r)},'dishes':[{'id':d.id,'name':d.name,'veg_type':d.veg_type,'jain_friendly':d.jain_friendly,'spice_level':d.spice_level,'allergens':json.loads(d.allergens),'price':d.price,'prep_minutes':d.prep_minutes,'rating':d.rating,'allowed_for_profile':allowed(u,d),'eta_minutes':eta(u,r,d)} for d in ds if allowed(u,d)]}
@app.post('/api/cart/items')
def set_cart_item(p:AddItemIn,s:Session=Depends(db),u:User=Depends(current_user)):
    d=s.get(Dish,p.dish_id)
    if not d: raise HTTPException(404,'Dish not found')
    row=s.scalar(select(CartItem).where(CartItem.user_id==u.id,CartItem.dish_id==d.id))
    # Removing an item must remain possible even if its restaurant closes or a new restriction is added.
    if p.quantity==0:
        if row: s.delete(row); s.commit()
        return cart_data(s,u)
    r=s.get(Restaurant,d.restaurant_id)
    if r.city!=u.city: raise HTTPException(400,'Dish is outside your profile city')
    if not open_now(r): raise HTTPException(409,'Restaurant is closed')
    if not allowed(u,d): raise HTTPException(403,'Dish violates your diet or allergen profile')
    if row: row.quantity=p.quantity
    else: s.add(CartItem(user_id=u.id,dish_id=d.id,quantity=p.quantity))
    s.flush()
    updated=cart_data(s,u)
    if updated['total']>order_budget(u):
        s.rollback(); raise HTTPException(409,f"Cart total ₹{updated['total']} exceeds your order budget of ₹{order_budget(u)}")
    s.commit(); return cart_data(s,u)
@app.get('/api/cart')
def view_cart(s:Session=Depends(db),u:User=Depends(current_user)): return cart_data(s,u)
@app.delete('/api/cart/items/{dish_id}')
def remove_cart_item(dish_id:str,s:Session=Depends(db),u:User=Depends(current_user)):
    row=s.scalar(select(CartItem).where(CartItem.user_id==u.id,CartItem.dish_id==dish_id))
    if row: s.delete(row); s.commit()
    return cart_data(s,u)
@app.post('/api/orders/preview')
def preview(s:Session=Depends(db),u:User=Depends(current_user)):
    c=cart_data(s,u)
    if not c['items']: raise HTTPException(400,'Cart is empty')
    if c['total']>order_budget(u): raise HTTPException(409,f"Cart total ₹{c['total']} exceeds your order budget of ₹{order_budget(u)}")
    for item in c['items']:
        d=s.get(Dish,item['dish_id']); r=s.get(Restaurant,d.restaurant_id)
        if not allowed(u,d) or not open_now(r): raise HTTPException(409,'Cart contains an unavailable or restricted item')
    cid='conf_'+secrets.token_urlsafe(24); expiry=datetime.now(timezone.utc)+timedelta(minutes=5)
    s.add(Confirmation(id=cid,user_id=u.id,cart_version=c['version'],snapshot=json.dumps(c['items'],sort_keys=True),total=c['total'],expires_at=expiry.replace(tzinfo=None)))
    s.commit(); return {'confirmation_id':cid,'items':c['items'],'total':c['total'],'budget_limit':order_budget(u),'expires_in':300,'requires_high_value_confirmation':c['total']>2000,'message':'Review this order. place_order requires this confirmation ID.'}
@app.post('/api/orders/place')
def place(p:PlaceIn,s:Session=Depends(db),u:User=Depends(current_user)):
    conf=s.get(Confirmation,p.confirmation_id)
    if not conf or conf.user_id!=u.id: raise HTTPException(403,'Invalid confirmation')
    if conf.used: raise HTTPException(409,'Confirmation already used')
    if conf.expires_at<datetime.now(timezone.utc).replace(tzinfo=None): raise HTTPException(410,'Confirmation expired')
    c=cart_data(s,u)
    if conf.cart_version!=c['version'] or conf.snapshot!=json.dumps(c['items'],sort_keys=True): raise HTTPException(409,'Cart changed; preview again')
    if c['total']>order_budget(u): raise HTTPException(409,'Cart exceeds the current order budget')
    for item in c['items']:
        dish=s.get(Dish,item['dish_id']); restaurant=s.get(Restaurant,dish.restaurant_id) if dish else None
        if not dish or not restaurant or not allowed(u,dish) or not open_now(restaurant):
            raise HTTPException(409,'An item is no longer available or violates the current profile. Preview the updated cart again.')
    # The authenticated MCP host's explicit place_order tool invocation is the
    # external-client approval. Genie does not expose this tool to the LLM;
    # its Confirm button invokes it directly after the user clicks.
    if c['total']>2000 and not conf.high_value_warned:
        conf.high_value_warned=True; s.commit()
        raise HTTPException(409,f"This order is ₹{c['total']}, above ₹2,000. Ask the user to confirm this amount, then invoke place_order again with the same confirmation_id.")
    conf.used=True
    order=Order(user_id=u.id,total=c['total'],items_json=json.dumps(c['items']),status='PLACED'); s.add(order)
    s.query(CartItem).filter(CartItem.user_id==u.id).delete(); s.commit()
    return {'order_id':order.id,'status':order.status,'total':order.total,'message':'Order placed after explicit confirmation.'}
@app.get('/api/orders')
def list_orders(s:Session=Depends(db),u:User=Depends(current_user)):
    rows=s.scalars(select(Order).where(Order.user_id==u.id).order_by(Order.id.desc())).all()
    for o in rows: advance_order_status(o)
    s.commit()
    return {'orders':[{'order_id':o.id,'status':o.status,'total':o.total,'created_at':o.created_at.isoformat(),'items':json.loads(o.items_json)} for o in rows]}
STAGE_SECONDS=int(os.getenv('ORDER_STAGE_SECONDS','20'))
def advance_order_status(o:Order, now:datetime|None=None)->str:
    """Advance the simulator from elapsed time, independent of tracking requests.

    The background simulator calls this for every active order; reads and cancellation
    call it too, so a status is never stale.
    """
    if o.status == 'CANCELLED':
        return o.status
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    created = o.created_at
    if created.tzinfo is not None:
        created = created.astimezone(timezone.utc).replace(tzinfo=None)
    age=max(0.0,(now-created).total_seconds())
    stages=['PLACED','ACCEPTED','PREPARING','OUT_FOR_DELIVERY','DELIVERED']
    o.status=stages[max(stages.index(o.status), min(4,int(age//STAGE_SECONDS)))]
    return o.status

@app.get('/api/orders/{order_id}')
def track(order_id:int,s:Session=Depends(db),u:User=Depends(current_user)):
    o=s.get(Order,order_id)
    if not o or o.user_id!=u.id: raise HTTPException(404,'Order not found')
    advance_order_status(o)
    s.commit()
    return {'order_id':o.id,'status':o.status,'total':o.total,'items':json.loads(o.items_json)}
@app.post('/api/orders/{order_id}/cancel')
def cancel(order_id:int,s:Session=Depends(db),u:User=Depends(current_user)):
    o=s.get(Order,order_id)
    if not o or o.user_id!=u.id: raise HTTPException(404,'Order not found')
    # Reconcile elapsed simulator time before deciding whether cancellation is allowed.
    advance_order_status(o)
    if o.status not in ['PLACED','ACCEPTED']:
        s.commit()
        raise HTTPException(409,'Order can no longer be cancelled')
    o.status='CANCELLED'; s.commit(); return {'order_id':o.id,'status':o.status}
# Group ordering: share code only grants join/add/view permissions. Host account/token is never shared.
@app.post('/api/groups')
def create_group(p:GroupCreate,s:Session=Depends(db),u:User=Depends(current_user)):
    g=GroupOrder(id=secrets.token_urlsafe(12),host_user_id=u.id,city=p.city,join_code=secrets.token_urlsafe(24)); s.add(g); s.commit()
    host=GroupParticipant(group_id=g.id,name='Host',join_token=secrets.token_urlsafe(24),diet=u.diet,allergens=u.allergens); s.add(host); s.commit()
    return {'group_id':g.id,'join_code':g.join_code,'participant_token':host.join_token,'join_url':f'/group/{g.join_code}'}
@app.post('/api/groups/{code}/join')
def join_group(code:str,p:GroupJoin,s:Session=Depends(db)):
    g=s.scalar(select(GroupOrder).where(GroupOrder.join_code==code,GroupOrder.status=='OPEN'))
    if not g: raise HTTPException(404,'Group not found or closed')
    if p.diet not in ['veg','jain','eggetarian','nonveg']: raise HTTPException(422,'Invalid diet')
    part=GroupParticipant(group_id=g.id,name=p.name[:80],join_token=secrets.token_urlsafe(24),diet=p.diet,allergens=json.dumps([normalize_allergen(x) for x in p.allergens])); s.add(part); s.commit()
    return {'group_id':g.id,'participant_token':part.join_token,'permissions':['view','add_items']}
def group_participant(code,token,s):
    g=s.scalar(select(GroupOrder).where(GroupOrder.join_code==code)); p=s.scalar(select(GroupParticipant).where(GroupParticipant.group_id==g.id,GroupParticipant.join_token==token)) if g else None
    if not g or not p: raise HTTPException(403,'Invalid group or participant token')
    return g,p
@app.post('/api/groups/{code}/items')
def group_add(code:str,p:GroupAdd,x_participant_token:str=Header(alias='X-Participant-Token'),s:Session=Depends(db)):
    g,part=group_participant(code,x_participant_token,s)
    if g.status!='OPEN': raise HTTPException(409,'Group cart is closed')
    d=s.get(Dish,p.dish_id); r=s.get(Restaurant,d.restaurant_id) if d else None
    if not d or not r or r.city!=g.city or not open_now(r): raise HTTPException(400,'Dish unavailable')
    als={normalize_allergen(x) for x in json.loads(part.allergens or '[]')}; dals={normalize_allergen(x) for x in json.loads(d.allergens or '[]')}
    if (part.diet=='veg' and d.veg_type!='veg') or (part.diet=='jain' and not d.jain_friendly) or (part.diet=='eggetarian' and d.veg_type=='nonveg') or (als&dals): raise HTTPException(403,'Dish violates participant dietary restrictions')
    row=s.scalar(select(GroupItem).where(GroupItem.group_id==g.id,GroupItem.participant_id==part.id,GroupItem.dish_id==d.id))
    if p.quantity==0:
        if row:s.delete(row)
    elif row: row.quantity=p.quantity
    else:s.add(GroupItem(group_id=g.id,participant_id=part.id,dish_id=d.id,quantity=p.quantity))
    s.commit(); return group_view(code,s)
@app.get('/api/groups/{code}')
def group_view(code:str,s:Session=Depends(db)):
    g=s.scalar(select(GroupOrder).where(GroupOrder.join_code==code))
    if not g: raise HTTPException(404,'Group not found')
    rows=s.scalars(select(GroupItem).where(GroupItem.group_id==g.id)).all(); items=[]; total=0
    for x in rows:
        d=s.get(Dish,x.dish_id); p=s.get(GroupParticipant,x.participant_id); items.append({'participant':p.name,'dish_id':d.id,'dish':d.name,'quantity':x.quantity,'line_total':d.price*x.quantity}); total+=d.price*x.quantity
    return {'group_id':g.id,'city':g.city,'status':g.status,'items':items,'total':total}
@app.post('/api/groups/{code}/close')
def close_group(code:str,s:Session=Depends(db),u:User=Depends(current_user)):
    g=s.scalar(select(GroupOrder).where(GroupOrder.join_code==code,GroupOrder.host_user_id==u.id))
    if not g: raise HTTPException(404,'Group not found')
    g.status='CLOSED'; s.commit(); return group_view(code,s)
