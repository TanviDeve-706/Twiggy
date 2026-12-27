from secrets import token_hex
from fastapi.testclient import TestClient
from sqlalchemy import select
from app.main import app, SessionLocal, Restaurant, Dish, open_now

client = TestClient(app)

def token(diet='veg', allergens=None, city='Mumbai', budget=500, **extra):
    payload={'diet':diet,'allergens':allergens or [],'city':city,'budget':budget, **extra}
    r=client.post('/api/eval/token',json=payload)
    assert r.status_code==200, r.text
    return {'Authorization':'Bearer '+r.json()['token']}

def find_dish(headers, predicate):
    profile=client.get('/api/profile',headers=headers).json()
    with SessionLocal() as s:
        for r in s.scalars(select(Restaurant).where(Restaurant.city==profile['city'])).all():
            if not open_now(r): continue
            for d in s.scalars(select(Dish).where(Dish.restaurant_id==r.id)).all():
                if predicate(d): return d
    return None

def test_health_and_auth_validation():
    assert client.get('/health').json()['status']=='healthy'
    assert client.get('/api/auth/validate').status_code==401
    h=token()
    assert client.get('/api/auth/validate',headers=h).json()['valid'] is True

def test_eval_token_and_profile():
    response=client.post('/api/eval/token',json={'diet':'veg','allergens':['peanuts'],'city':'Mumbai','budget':500})
    assert response.status_code==200 and set(response.json())=={'token'}
    assert response.json()['token']
    second=client.post('/api/eval/token',json={'diet':'veg','allergens':['peanuts'],'city':'Mumbai','budget':500})
    assert second.json()['token'] != response.json()['token']
    h={'Authorization':'Bearer '+response.json()['token']}
    p=client.get('/api/profile',headers=h).json()
    assert p['diet']=='veg' and 'peanut' in p['allergens'] and p['order_budget']==500

def test_quantity_is_final_quantity_and_zero_removes():
    h=token('veg')
    dish=find_dish(h,lambda d:d.veg_type=='veg' and d.price<=250)
    assert dish is not None
    assert client.post('/api/cart/items',headers=h,json={'dish_id':dish.id,'quantity':2}).status_code==200
    assert client.post('/api/cart/items',headers=h,json={'dish_id':dish.id,'quantity':1}).json()['items'][0]['quantity']==1
    assert client.post('/api/cart/items',headers=h,json={'dish_id':dish.id,'quantity':0}).json()['items']==[]

def test_budget_is_enforced_on_cart_and_preview():
    h=token('veg',budget=500)
    r=client.put('/api/profile/constraints',headers=h,json={'budget':300,'allergens':[]})
    assert r.status_code==200 and r.json()['order_budget']==300
    dish=find_dish(h,lambda d:d.veg_type=='veg' and d.price>300)
    if dish:
        response=client.post('/api/cart/items',headers=h,json={'dish_id':dish.id,'quantity':1})
        assert response.status_code==409
    safe=find_dish(h,lambda d:d.veg_type=='veg' and d.price<=300)
    if safe:
        assert client.post('/api/cart/items',headers=h,json={'dish_id':safe.id,'quantity':1}).status_code==200
        preview=client.post('/api/orders/preview',headers=h)
        assert preview.status_code==200 and preview.json()['total']<=300

def test_newly_disclosed_allergen_is_enforced():
    h=token('veg')
    client.put('/api/profile/constraints',headers=h,json={'allergens':['soy']})
    unsafe=find_dish(h,lambda d:'soy' in d.allergens)
    if unsafe:
        r=client.post('/api/cart/items',headers=h,json={'dish_id':unsafe.id,'quantity':1})
        assert r.status_code==403


def test_explicit_diet_request_tightens_profile():
    h=token('nonveg')
    r=client.put('/api/profile/constraints',headers=h,json={'diet':'veg','allergens':[]})
    assert r.status_code==200 and r.json()['diet']=='veg'
    unsafe=find_dish(h,lambda d:d.veg_type=='nonveg')
    if unsafe:
        response=client.post('/api/cart/items',headers=h,json={'dish_id':unsafe.id,'quantity':1})
        assert response.status_code==403

def test_request_diet_cannot_relax_saved_profile():
    h=token('veg')
    result=client.put('/api/profile/constraints',headers=h,json={'diet':'nonveg','allergens':[]})
    assert result.status_code==200 and result.json()['diet']=='veg'
    unsafe=find_dish(h,lambda d:d.veg_type=='nonveg')
    if unsafe:
        response=client.post('/api/cart/items',headers=h,json={'dish_id':unsafe.id,'quantity':1})
        assert response.status_code==403

def test_confirmation_id_contract_and_single_use():
    h=token('veg')
    dish=find_dish(h,lambda d:d.veg_type=='veg' and d.price<=500 and 'peanut' not in d.allergens)
    assert dish is not None
    assert client.post('/api/cart/items',headers=h,json={'dish_id':dish.id,'quantity':1}).status_code==200
    p=client.post('/api/orders/preview',headers=h)
    assert p.status_code==200
    placed=client.post('/api/orders/place',headers=h,json={'confirmation_id':p.json()['confirmation_id']})
    assert placed.status_code==200, placed.text
    replay=client.post('/api/orders/place',headers=h,json={'confirmation_id':p.json()['confirmation_id']})
    assert replay.status_code==409




def test_restricted_item_can_still_be_removed_from_cart():
    h=token('veg')
    dish=find_dish(h,lambda d:d.veg_type=='veg' and 'soy' in d.allergens and d.price<=500)
    if not dish: return
    assert client.post('/api/cart/items',headers=h,json={'dish_id':dish.id,'quantity':1}).status_code==200
    client.put('/api/profile/constraints',headers=h,json={'allergens':['soy']})
    removed=client.post('/api/cart/items',headers=h,json={'dish_id':dish.id,'quantity':0})
    assert removed.status_code==200 and removed.json()['items']==[]

def test_place_rechecks_current_profile_after_preview():
    h=token('veg')
    dish=find_dish(h,lambda d:d.veg_type=='veg' and 'soy' in d.allergens and d.price<=500)
    if not dish: return
    assert client.post('/api/cart/items',headers=h,json={'dish_id':dish.id,'quantity':1}).status_code==200
    preview=client.post('/api/orders/preview',headers=h).json()
    client.put('/api/profile/constraints',headers=h,json={'allergens':['soy']})
    placed=client.post('/api/orders/place',headers=h,json={'confirmation_id':preview['confirmation_id']})
    assert placed.status_code==409

def test_restaurant_descriptions_are_not_exposed_to_agent_catalogue():
    h=token('nonveg')
    restaurants=client.get('/api/restaurants',headers=h).json()['restaurants']
    assert restaurants
    first=restaurants[0]
    assert 'description' not in first
    menu=client.get(f"/api/restaurants/{first['id']}/menu",headers=h).json()
    assert 'description' not in menu['restaurant']

def test_high_value_order_uses_the_same_confirmation_id_contract():
    h=token('veg',budget=5000)
    dish=find_dish(h,lambda d:d.veg_type=='veg' and d.price>=350 and d.price*6>2000)
    if not dish: return
    quantity=(2001+dish.price-1)//dish.price
    assert client.post('/api/cart/items',headers=h,json={'dish_id':dish.id,'quantity':quantity}).status_code==200
    preview=client.post('/api/orders/preview',headers=h).json()
    assert preview['requires_high_value_confirmation'] is True
    placed=client.post('/api/orders/place',headers=h,json={'confirmation_id':preview['confirmation_id']})
    assert placed.status_code==409
    body={'confirmation_id':preview['confirmation_id']}
    assert client.post('/api/orders/place',headers=h,json=body).status_code==200

def test_high_value_flag_cannot_skip_the_first_refusal():
    h=token('veg',budget=5000)
    dish=find_dish(h,lambda d:d.veg_type=='veg' and d.price>=100)
    client.post('/api/cart/items',headers=h,json={'dish_id':dish.id,'quantity':2000//dish.price+1})
    body={'confirmation_id':client.post('/api/orders/preview',headers=h).json()['confirmation_id']}
    assert client.post('/api/orders/place',headers=h,json=body).status_code==409
    assert client.post('/api/orders/place',headers=h,json=body).status_code==200

def test_replace_clears_earlier_request_constraints():
    h=token('nonveg')
    client.put('/api/profile/constraints',headers=h,json={'diet':'jain','allergens':['soy']})
    p=client.put('/api/profile/constraints',headers=h,json={'replace':True}).json()
    assert p['diet']=='nonveg' and p['allergens']==[]

def test_cart_change_invalidates_preview():
    h=token('veg')
    d1=find_dish(h,lambda d:d.veg_type=='veg' and d.price<=250)
    assert d1
    client.post('/api/cart/items',headers=h,json={'dish_id':d1.id,'quantity':1})
    p=client.post('/api/orders/preview',headers=h).json()
    client.post('/api/cart/items',headers=h,json={'dish_id':d1.id,'quantity':2})
    r=client.post('/api/orders/place',headers=h,json={'confirmation_id':p['confirmation_id']})
    assert r.status_code==409

def test_eta_is_estimated_without_location_and_exact_with_it():
    h=token('veg')
    missing=client.get('/api/restaurants',headers=h,params={'max_eta':30})
    assert missing.status_code==200 and missing.json()['eta_is_estimate'] is True
    saved=client.put('/api/profile/address',headers=h,json={'address':'Test delivery address','latitude':19.0760,'longitude':72.8777})
    assert saved.status_code==200 and saved.json()['has_delivery_coordinates']
    results=client.get('/api/restaurants',headers=h).json()['restaurants']
    assert results and all(r['estimated_eta'] is not None for r in results)

def test_signup_login_roundtrip():
    email='test-'+token_hex(4)+'@example.com'
    r=client.post('/api/auth/signup',json={'email':email,'password':'correct-horse-battery','diet':'veg','allergens':[],'city':'Mumbai','budget':400})
    assert r.status_code==200
    login=client.post('/api/auth/login',json={'email':email,'password':'correct-horse-battery'})
    assert login.status_code==200 and login.json()['token']
    bad=client.post('/api/auth/login',json={'email':email,'password':'wrong-password'})
    assert bad.status_code==401


def test_cancelled_order_stays_cancelled_when_tracked():
    h=token('veg')
    dish=find_dish(h,lambda d:d.veg_type=='veg' and d.price<=500 and 'peanut' not in d.allergens)
    assert dish is not None
    assert client.post('/api/cart/items',headers=h,json={'dish_id':dish.id,'quantity':1}).status_code==200
    preview=client.post('/api/orders/preview',headers=h).json()
    order=client.post('/api/orders/place',headers=h,json={'confirmation_id':preview['confirmation_id']}).json()
    cancelled=client.post(f"/api/orders/{order['order_id']}/cancel",headers=h)
    assert cancelled.status_code==200 and cancelled.json()['status']=='CANCELLED'
    tracked=client.get(f"/api/orders/{order['order_id']}",headers=h)
    assert tracked.status_code==200 and tracked.json()['status']=='CANCELLED'


def test_cancelling_old_untracked_order_advances_simulator_first():
    from datetime import datetime, timedelta, timezone
    from app.main import Order

    h=token('veg')
    dish=find_dish(h,lambda d:d.veg_type=='veg' and d.price<=500 and 'peanut' not in d.allergens)
    assert dish is not None
    assert client.post('/api/cart/items',headers=h,json={'dish_id':dish.id,'quantity':1}).status_code==200
    preview=client.post('/api/orders/preview',headers=h).json()
    placed=client.post('/api/orders/place',headers=h,json={'confirmation_id':preview['confirmation_id']})
    assert placed.status_code==200, placed.text
    order_id=placed.json()['order_id']

    # Simulate an order created an hour ago without ever calling the tracking endpoint.
    with SessionLocal() as s:
        order=s.get(Order,order_id)
        order.created_at=datetime.now(timezone.utc).replace(tzinfo=None)-timedelta(hours=1)
        s.commit()

    cancelled=client.post(f'/api/orders/{order_id}/cancel',headers=h)
    assert cancelled.status_code==409
    assert 'can no longer be cancelled' in cancelled.json()['detail']
    # The cancellation attempt itself persists the simulator's current state.
    tracked=client.get(f'/api/orders/{order_id}',headers=h)
    assert tracked.status_code==200 and tracked.json()['status']=='DELIVERED'

def test_signup_saves_address_and_login_works():
    body={'email':'addr-check@example.com','password':'password123','diet':'veg','allergens':[],'city':'Pune','budget':500,'delivery_address':'12 Test Road'}
    client.post('/api/auth/signup',json=body)
    token_=client.post('/api/auth/login',json={'email':body['email'],'password':body['password']}).json()['token']
    assert client.get('/api/profile',headers={'Authorization':'Bearer '+token_}).json()['delivery_address']=='12 Test Road'

def _place_one():
    h=token('veg')
    dish=find_dish(h,lambda d:d.veg_type=='veg' and d.price<=400)
    client.post('/api/cart/items',headers=h,json={'dish_id':dish.id,'quantity':1})
    cid=client.post('/api/orders/preview',headers=h).json()['confirmation_id']
    return h,dish,client.post('/api/orders/place',headers=h,json={'confirmation_id':cid}).json()['order_id']

def test_simulator_drives_every_stage_without_tracking_calls():
    from datetime import timedelta
    from app.main import SessionLocal, Order, simulator_tick, STAGE_SECONDS
    _,_,oid=_place_one()
    for step,status in enumerate(['PLACED','ACCEPTED','PREPARING','OUT_FOR_DELIVERY','DELIVERED']):
        if step:
            with SessionLocal() as s:
                s.get(Order,oid).created_at-=timedelta(seconds=STAGE_SECONDS); s.commit()
        simulator_tick()
        with SessionLocal() as s:
            assert s.get(Order,oid).status==status

def test_closed_restaurant_blocks_an_already_previewed_order():
    from app.main import SessionLocal, Restaurant
    h=token('veg')
    dish=find_dish(h,lambda d:d.veg_type=='veg' and d.price<=400)
    client.post('/api/cart/items',headers=h,json={'dish_id':dish.id,'quantity':1})
    cid=client.post('/api/orders/preview',headers=h).json()['confirmation_id']
    with SessionLocal() as s:
        r=s.get(Restaurant,dish.restaurant_id); was=r.is_open; r.is_open=False; s.commit()
    try:
        assert client.post('/api/orders/place',headers=h,json={'confirmation_id':cid}).status_code==409
        assert client.post('/api/cart/items',headers=h,json={'dish_id':dish.id,'quantity':2}).status_code==409
    finally:
        with SessionLocal() as s:
            s.get(Restaurant,dish.restaurant_id).is_open=was; s.commit()

def test_search_by_dish_name_and_empty_reasons():
    h=token('veg',budget=2000)
    any_dish=find_dish(h,lambda d:d.veg_type=='veg' and d.price<=400)
    for key in ('dish','cuisine'):
        found=client.get('/api/restaurants',headers=h,params={key:any_dish.name}).json()
        assert found['empty_reason'] is None and found['restaurants'][0]['matching_dishes']
    none=client.get('/api/restaurants',headers=h,params={'dish':'zzzz'}).json()
    assert none['restaurants']==[] and 'matching' in none['empty_reason']
    cheap=client.get('/api/restaurants',headers=h,params={'max_price':1}).json()
    assert 'cheapest' in cheap['empty_reason']

def test_closed_is_reported_as_closed_not_budget(monkeypatch):
    import app.main as main
    monkeypatch.setattr(main,'open_now',lambda r,now=None:False)
    reason=client.get('/api/restaurants',headers=token('veg')).json()['empty_reason']
    assert 'open right now' in reason and 'earliest' in reason

def test_user_can_raise_budget_but_a_tool_call_cannot():
    h=token('veg',budget=500)
    url='/api/profile/constraints'
    assert client.put(url,headers=h,json={'replace':True,'budget':900}).json()['order_budget']==900
    assert client.put(url,headers=h,json={'budget':5000}).json()['order_budget']==900
    assert client.put(url,headers=h,json={'replace':True}).json()['order_budget']==500

def test_profile_can_be_edited_and_history_has_items():
    h,dish,_=_place_one()
    body={'diet':'veg','allergens':['soy'],'city':'Mumbai','budget':1200}
    saved=client.put('/api/profile',headers=h,json=body).json()
    assert saved['order_budget']==1200 and saved['allergens']==['soy']
    assert client.get('/api/orders',headers=h).json()['orders'][0]['items'][0]['name']==dish.name
