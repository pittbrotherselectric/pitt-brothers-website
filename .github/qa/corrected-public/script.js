'use strict';
const menuButton = document.querySelector('.menu-toggle');
const nav = document.querySelector('.primary-nav');
if (menuButton && nav) {
  const closeMenu = () => {
    nav.classList.remove('is-open');
    menuButton.setAttribute('aria-expanded', 'false');
    menuButton.setAttribute('aria-label', 'Open navigation');
  };
  menuButton.addEventListener('click', () => {
    const open = nav.classList.toggle('is-open');
    menuButton.setAttribute('aria-expanded', String(open));
    menuButton.setAttribute('aria-label', open ? 'Close navigation' : 'Open navigation');
  });
  nav.querySelectorAll('a').forEach(link => link.addEventListener('click', closeMenu));
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && nav.classList.contains('is-open')) {
      const returnFocus = nav.contains(document.activeElement);
      closeMenu();
      if (returnFocus) menuButton.focus();
    }
  });
}
// Guide links and service cards prefill a single free-text project description.
function pittPrefillProject(value) {
  const textarea=document.getElementById('project-description');
  if (!textarea || !value) return;
  const text=String(value).trim().slice(0,240);
  if (!text) return;
  const sentence=`I'm interested in help with ${text}. `;
  if (!textarea.value.trim()) textarea.value=sentence;
  else if (!textarea.value.toLowerCase().includes(text.toLowerCase())) textarea.value=`${sentence}${textarea.value}`;
}
document.querySelectorAll('.service-link[data-service]').forEach(button => button.addEventListener('click',()=>{
  pittPrefillProject(button.dataset.service);
  document.getElementById('request')?.scrollIntoView({behavior:window.matchMedia('(prefers-reduced-motion:reduce)').matches?'auto':'smooth'});
}));
// Support the service topic links coming from all the detailed service articles.
const pittServiceTopic=new URLSearchParams(window.location.search).get('service');
if (pittServiceTopic) pittPrefillProject(pittServiceTopic);
const requestForm=document.getElementById('service-request-form');
if(requestForm){
 requestForm.addEventListener('submit',async event=>{
  event.preventDefault();
  const feedback=document.getElementById('form-feedback');
  const button=requestForm.querySelector('.submit-btn');
  feedback.textContent='';feedback.classList.remove('error','is-success');
  if (!window.PITT_ADDRESS || !window.PITT_ADDRESS.check()) {
   feedback.classList.add('error');
   feedback.textContent='Please choose an address suggestion or enter your full address manually.';
   return;
  }
  if (!requestForm.checkValidity()) {
   feedback.classList.add('error');
   feedback.textContent='Please enter your contact details and describe the project.';
   requestForm.reportValidity();
   return;
  }
  const f=requestForm.elements;
  const first=f.firstName.value.trim();
  const last=f.lastName.value.trim();
  const email=f.email.value.trim();
  const phone=f.phone.value.trim();
  const address=f.serviceAddress.value.trim();
  const addressSource=f.addressSource.value.trim();
  const description=f.projectDescription.value.trim();
  // Block double-clicks and keep users on the current page.
  if(button.disabled)return;
  button.disabled=true;
  const original=button.innerHTML;
  button.textContent='Sending request…';
  feedback.textContent='Sending your request…';
  const useCrm=window.PITT_SITE_CONFIG?.crmLeadIntakeEnabled===true;
  const crmEndpoint=window.PITT_SITE_CONFIG?.crmLeadIntakeUrl;
  if(!useCrm||!crmEndpoint){
   feedback.classList.add('error');
   feedback.textContent='Our request form is temporarily unavailable. Please call (865) 254-3880 or email contact@pittbrotherselectric.com.';
   button.disabled=false;button.innerHTML=original;return;
  }
  let sendTimeout;
  try{
  const details={
   firstName:first,lastName:last,email,phone,serviceAddress:address,addressSource,
   projectDescription:description,smsConsent:false,
   website:f._honey?.value||''
  };
  let photoUpload;
  try{if(window.PITT_PHOTOS)photoUpload=await window.PITT_PHOTOS.prepare();}
  catch{feedback.classList.add('error');feedback.textContent='A photo could not be prepared. Remove the selected photos to send your request, or choose a different image.';return;}
  if(photoUpload)details.photoUpload=photoUpload;
  // Retry the same request with the same ID. Edited details represent a new request.
  const signature=JSON.stringify(details);
  if(!window.pittSubmissionId||window.pittSubmissionDetails!==signature){
   window.pittSubmissionId=typeof crypto.randomUUID==='function'?crypto.randomUUID():Array.from(crypto.getRandomValues(new Uint8Array(16)),byte=>byte.toString(16).padStart(2,'0')).join('');
   window.pittSubmissionDetails=signature;
  }
  const payload={submissionId:window.pittSubmissionId,...details};
  const sendController=new AbortController();
  sendTimeout=setTimeout(()=>sendController.abort(),15000);
   const response=await fetch(crmEndpoint,{
    method:'POST',
    headers:{'Content-Type':'application/json','Accept':'application/json'},
    body:JSON.stringify(payload),signal:sendController.signal
   });
   const result=await response.json().catch(()=>({}));
   const successful=response.ok && result.ok===true;
   if(!successful){
    feedback.classList.add('error');
    feedback.textContent=result.error||'We couldn’t confirm your request. Your details are still here. Please try again or call (865) 254-3880.';
    return;
   }
   feedback.classList.add('is-success');
   feedback.textContent='Thank you! We’ve received your request. Our team will follow up to discuss your project and availability.';
   clearTimeout(sendTimeout);
   // The CRM returns a reference only for a saved request. The client ID is opaque.
   if(typeof result.reference==='string'&&result.reference.trim()){
    try{window.dispatchEvent(new CustomEvent('pitt:booking-accepted',{detail:payload.submissionId}));}
    catch{/* Optional tracking must never interrupt a saved request. */}
   }
   try{await window.PITT_PHOTOS?.afterReceipt(window.pittSubmissionId,result.photos?.available===true);}
   catch{feedback.textContent+=' Your request is saved, but the photos were not confirmed. Please email them to our team.';}
   window.pittSubmissionId=null;window.pittSubmissionDetails=null;
   requestForm.reset();
   if(window.PITT_ADDRESS && typeof window.PITT_ADDRESS.reset==='function')window.PITT_ADDRESS.reset();
  }catch(error){
   feedback.classList.add('error');
   feedback.textContent=error.name==='AbortError'?'We couldn’t confirm receipt yet. Your details are still here. Please try again or call (865) 254-3880.':'We couldn’t confirm your request. Your details are still here. Please try again or call (865) 254-3880.';
  }finally{
   clearTimeout(sendTimeout);
   button.disabled=false;
   button.innerHTML=original;
  }
 });
}
const year = document.getElementById('year');
if (year) year.textContent = String(new Date().getFullYear());


// Accessible expanding service panels. One opens at a time, without changing routes.
(function(){
const cards=[...document.querySelectorAll('.expand-service')];
function openCard(card){
 if(!card)return;
 cards.forEach(item=>{
  const active=item===card; item.classList.toggle('is-active',active);
  const trigger=item.querySelector('.expand-trigger');const panel=item.querySelector('.expand-body');
  if(trigger){trigger.setAttribute('aria-expanded',String(active));const plus=trigger.querySelector('.expand-plus');if(plus)plus.textContent=active?'−':'+';}
  if(panel)panel.hidden=!active;
 });
}
cards.forEach(card=>card.querySelector('.expand-trigger')?.addEventListener('click',()=>openCard(card)));
// Request buttons prefill the real email submission form.
document.querySelectorAll('.expand-cta[data-service]').forEach(button=>button.addEventListener('click',()=>{
 pittPrefillProject(button.dataset.service);
 const request=document.getElementById('request');if(request) request.scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'});
}));
})();

// Local, inspectable help-library search, not a remote LLM or live agent.
(function(){
const data=window.PITT_HELP_LIBRARY||[];
const form=document.getElementById('smart-help-form'),question=document.getElementById('smart-question'),answer=document.getElementById('smart-answer');
if(!form||!question||!answer)return;
const stop=new Set(['what','the','and','why','does','do','how','can','you','for','this','that','with','are','have','has','from','your','our','will','into','some','about','would','should','need','make','work','help','when','one','my','me','an','a','i','is','it','to','of','in','on','or']);
function normalize(s){return (s||'').toLowerCase().replace(/[^a-z0-9 ]/g,' ').replace(/\s+/g,' ').trim()}
const stem=s=>s.replace(/(ing|ers|ed|es|s)$/,'');
function search(text){const q=normalize(text);const terms=[...new Set(q.split(' ').filter(w=>w.length>2&&!stop.has(w)).map(stem))];
return data.map(item=>{const blob=normalize([item.title,item.category,...item.keywords].join(' '));let score=0;for(const token of terms){if(blob.includes(token))score+=3;}for(const phrase of item.keywords){if(phrase.length>4&&q.includes(normalize(phrase)))score+=8;}if(q.includes(normalize(item.title)))score+=12;return {...item,score};}).sort((a,b)=>b.score-a.score).filter(d=>d.score>0);}
function elt(name,className,text){const el=document.createElement(name);if(className)el.className=className;if(text!==undefined)el.textContent=text;return el;}
function link(href,label,secondary){const a=elt('a',secondary?'secondary':'',label);a.href=href;return a;}
function show(text){const q=normalize(text);answer.replaceChildren();answer.hidden=false;
 const eyebrow=elt('div','smart-answer-eyebrow','HERE’S A STARTING POINT');answer.appendChild(eyebrow);
 const redFlags=/(spark|smok|flame|burning smell|smell.*burn|fire|shock|electrocut|hot outlet|hot plug|buzzing panel|exposed wire|fallen power line|downed line)/;
 if(redFlags.test(q)){
  answer.append(elt('h3','', 'Please treat this as a safety concern.'),elt('p','', 'Stay clear of the equipment or affected area. Do not touch exposed wires or try to investigate yourself. If there is fire, smoke, a fallen power line, or immediate danger, call 911; for a downed power line, contact the utility as well. For other suspected electrical hazards, contact a qualified electrician promptly.'));
  const links=elt('div','smart-result-links');links.append(link('#request','Describe the issue'),link('help-center.html','Browse guides',true));answer.append(links);return;
 }
 const results=search(text);if(!results.length){answer.append(elt('h3','', 'We can help you find the right starting point.'),elt('p','', 'We don’t have a matching article for that exact question yet. Tell us what you’re noticing or browse our guides. We won’t guess about a problem we can’t see.'));const links=elt('div','smart-result-links');links.append(link('#request','Ask our team'),link('help-center.html','Browse the Help Center',true));answer.append(links);return;}
 const best=results[0];answer.append(elt('h3','',best.title),elt('p','',best.answer));const links=elt('div','smart-result-links');links.append(link(best.url,'Read the full guide'),link('#request','Request service',true));answer.append(links);
 if(results.length>1&&results[1].score>=Math.max(3,results[0].score*.5)){const other=elt('p','', 'Related: ');const next=link(results[1].url,results[1].title,true);other.append(next);other.className='smart-related';answer.append(other);}
}
form.addEventListener('submit',e=>{e.preventDefault();const value=question.value.trim();if(value)show(value);else {question.focus();}});
document.querySelectorAll('[data-question]').forEach(b=>b.addEventListener('click',()=>{question.value=b.dataset.question;show(question.value);}));
const params=new URLSearchParams(window.location.search);const asked=params.get('q');if(asked){question.value=asked;show(asked);}
})();

// Optional service prefill from individual guide pages (no data submitted automatically).
(function(){
 const wanted=new URLSearchParams(window.location.search).get('service');
 if(!wanted)return;
 const form=document.getElementById('service-request-form');
 if(!form)return;
 const field=form.querySelector('[name="service"]');
 const details=form.querySelector('[name="details"]');
 if(field){ const exact=[...field.options].find(o=>o.value===wanted||o.textContent===wanted);if(exact){field.value=exact.value;}else{field.value='Other residential electrical issue';if(details&&!details.value){details.value='I would like to ask about: '+wanted+'\n';}} }
})();
