import React,{useEffect,useState} from 'react';

export default function Profile({api,profile,cities,onSaved}){
 const[form,setForm]=useState(null),[orders,setOrders]=useState([]),[note,setNote]=useState('');
 useEffect(()=>{if(profile)setForm({diet:profile.base_diet,allergens:profile.allergens.join(', '),city:profile.city,budget:profile.budget,delivery_address:profile.delivery_address||'',clear_location:false})},[profile?.base_diet,profile?.city,profile?.budget,profile?.delivery_address,profile?.has_delivery_coordinates]);
 useEffect(()=>{api('/api/orders').then(r=>setOrders(r.orders)).catch(e=>setNote(e.message))},[]);
 if(!form)return <section className="panel">Loading…</section>;
 const set=(k,v)=>setForm({...form,[k]:v});
 async function save(e){e.preventDefault();try{await api('/api/profile',{method:'PUT',body:JSON.stringify({...form,budget:Number(form.budget),allergens:form.allergens.split(',').map(x=>x.trim()).filter(Boolean)})});await onSaved();setNote('Saved.')}catch(err){setNote(err.message)}}
 return <section className="panel dash"><h2>My profile</h2><form onSubmit={save}>
  <label>Default budget (₹)<input type="number" min="1" required value={form.budget} onChange={e=>set('budget',e.target.value)}/></label>
  <label>Diet<select value={form.diet} onChange={e=>set('diet',e.target.value)}>{['veg','jain','eggetarian','nonveg'].map(x=><option key={x}>{x}</option>)}</select></label>
  <label>Allergens (comma separated)<input value={form.allergens} onChange={e=>set('allergens',e.target.value)}/></label>
  <label>City<select value={form.city} onChange={e=>set('city',e.target.value)}>{cities.map(x=><option key={x}>{x}</option>)}</select></label>
  <label>Delivery address<input value={form.delivery_address} onChange={e=>set('delivery_address',e.target.value)}/></label>
  {profile.has_delivery_coordinates&&<label className="check"><input type="checkbox" checked={form.clear_location} onChange={e=>set('clear_location',e.target.checked)}/> Forget my saved GPS location (use city-centre estimates)</label>}
  <button>Save changes</button> <small>{note}</small></form>
  <h2>Order history</h2>{orders.length?orders.map(o=><div className="cartitem" key={o.order_id}><div>#{o.order_id} · {o.status}<small>{o.items.map(i=>`${i.quantity} × ${i.name}`).join(', ')}</small></div><b>₹{o.total}</b></div>):<p className="muted">No orders yet.</p>}
 </section>}
